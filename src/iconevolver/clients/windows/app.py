"""Tk advisor: worker-only network operations, main-thread-only widget updates."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timezone
import json
import os
import sys
from pathlib import Path

from iconevolver.compatibility import environment
import queue
from uuid import UUID
from iconevolver.clients.windows.activity import Activity
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from iconevolver.resources import resource_root
from iconevolver.journeys import HELP_JOURNEYS, journey_pdf
from iconevolver.clients.windows.export_options import choose_destination, choose_formats, show_saved
import webbrowser

from PIL import Image, ImageTk

from iconevolver.domain.verification import Preferences
from iconevolver.domain.intent import ReasoningConfig
from iconevolver.services.thumbnails import PreviewError, PreviewTimeout
from iconevolver.services.advisor import AdvisorError, AdvisorService, AdvisorSession, display
from iconevolver.services.community import CommunitySettings
from iconevolver.services.search_plan import plan_search, variants
from iconevolver.services import license_review
from iconevolver.policy.federal import STATUTE, verified_agency
from iconevolver.services.intent import IntentError, IntentService, MissingIntentKey
from iconevolver.clients.windows.provider_setup import TEXT_MODELS
from iconevolver.services.editing import EditingError, EditingService
from iconevolver.version import DISPLAY_NAME, MILESTONE, VERSION, TRADEMARK_NOTICE

USES = {"Private use": "private", "Noncommercial sharing": "noncommercial",
        "Commercial / public software": "commercial", "Brand identity": "brand"}
IMAGE_TERMS = {
    "All licenses": None,
    "No attribution required": (False, False),
    "Attribution acceptable": (True, False),
    "Attribution and ShareAlike acceptable": (True, True),
}
TERMS_HINTS = {
    None: "Browse all licenses. Accept credit or ShareAlike for individual images. Only eligible images can be saved or edited.",
    (False, False): "CC0 only. No credit required. IconEvolver keeps the source with your export.",
    (True, False): "Accept attribution for CC BY 4.0 and supported earlier versions. Keep credits, notices, links and edit notes. Includes CC0.",
    (True, True): "Accept credit, notices, links and edit notes for all supported BY and BY-SA matches. Share BY-SA edits under the same license. Includes CC0.",
}
FILTERS = {
    "eligible": ("Available to use", "#13734b"),
    "all": ("All images found", "#345776"),
    "review": ("Needs further verification", "#ab6900"),
    "blocked": ("Excluded by license policy", "#b02b36"),
}
LABELS = {"eligible": "Policy eligible", "review": "Review required", "blocked": "Blocked"}


def image_page(record):
    """Reconstruct fixed-host browser links independently of license eligibility."""
    evidence = record.evidence
    if evidence and type(evidence.page_id) is int and evidence.page_id > 0:
        return f"https://commons.wikimedia.org/w/index.php?curid={evidence.page_id}"
    try:
        identifier = UUID(record.asset.discovery_id)
    except (ValueError, TypeError, AttributeError):
        return None
    return f"https://openverse.org/image/{identifier}/"


class AdvisorApp:
    def __init__(self, root, service=None, intent_service=None, edit_service=None):
        self.root = root
        if os.name == "nt":
            # Tk inherits the default for future dialogs. Decode each embedded PNG
            # explicitly because older Tk iconbitmap readers expect bitmap ICOs.
            with Image.open(resource_root() / "packaging" / "iconevolver.ico") as icon:
                sizes = sorted(icon.ico.sizes(), reverse=True)
                self.window_icons = [ImageTk.PhotoImage(icon.ico.getimage(size), master=root) for size in sizes]
            root.iconphoto(True, *self.window_icons)
        self.service = service if service is not None else AdvisorService()
        self.session = AdvisorSession(self.service.policy_loader)
        self.intent_service = intent_service if intent_service is not None else IntentService()
        self.reasoning_config = None
        self.community_settings = CommunitySettings.for_desktop()
        self.image_model = environment("ICONEVOLVER_IMAGE_MODEL", "")
        self.edit_service = edit_service if edit_service is not None else EditingService(
            self.service.verifier, self.service.media_fetch, self.intent_service.credentials, self.service.policy_loader)
        self.editor_window = None
        self.editing_active = False
        provider = environment("ICONEVOLVER_REASONING_PROVIDER", "google")
        try:
            self.default_intent = ReasoningConfig(provider, environment("ICONEVOLVER_REASONING_MODEL") or TEXT_MODELS[provider][0])
        except (KeyError, ValueError):
            self.default_intent = None
        if environment("ICONEVOLVER_REASONING_MODEL") or environment("ICONEVOLVER_REASONING_PROVIDER"):
            self.reasoning_config = self.default_intent
        self.search_plan = None
        self.searched_text = ""
        self.intent_result = None
        self.review_keywords = tk.BooleanVar(root, False)
        self.original_description = None
        self.intent_accepted_at = None
        self.intent_message = tk.StringVar(value="AI may cost money. It sends your description to the provider and the keywords to the search source.")
        self.executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="iconevolver")
        self.events = queue.Queue()
        self.generation = 0
        self.busy = False
        self.preview_busy = False
        self.closed = False
        self.photos = {}
        self.viewing_photos = {}
        self.preview_timer = None
        self.thumbnails = {}
        self.preview_errors = {}
        self.preview_photo = None
        self._last_decisions = ()
        self.refresh_queue = {}
        self.refresh_errors = {}
        self.refresh_active = None
        self.query = tk.StringVar(value="red panda")
        self.query_edited = False
        self.query.trace_add("write", self.mark_query_edited)
        self.limit = tk.StringVar(value="20")
        self.source = tk.StringVar(value="All sources")
        self.use = tk.StringVar(value="Commercial / public software")
        self.software = tk.StringVar(value="Unspecified")
        self.terms = tk.StringVar(value=next(iter(IMAGE_TERMS)))
        self.session.preferences = self._current_preferences()
        self.terms_hint = tk.StringVar(value=TERMS_HINTS[None])
        self.filter = tk.StringVar(value="all")
        self.status = tk.StringVar(value="Search all licenses or choose a narrower license preference.")
        self.summary = tk.StringVar(value="0 evaluated   ·   0 policy eligible   ·   0 review required   ·   0 blocked")
        self.result_message = tk.StringVar(value="No search yet. Search makes free metadata requests; no API key needed.")
        self.preview_message = tk.StringVar(value="Select a result to inspect it.")
        self._build()
        for variable in (self.use, self.software, self.terms):
            variable.trace_add("write", self._preferences_changed)
        self.filter.trace_add("write", lambda *_: self.render())
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(80, self._poll)
        root.after(30000, self._refresh_age)

    def _build(self):
        root = self.root
        root.title(f"{DISPLAY_NAME} · License Compatibility Advisor - All Licenses")
        # Keep the license decision and acceptance controls visible on
        # short Windows work areas without shrinking the text.
        compact = root.maxsize()[1] < 900
        self._compact = compact
        gap = 2 if compact else 8
        button_pad = (8, 3) if compact else (12, 7)
        root.geometry("1320x920")
        root.minsize(1080, 760)
        root.configure(bg="#eef3f7")
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TFrame", background="#eef3f7")
        style.configure("TLabel", background="#eef3f7", foreground="#172c40", font=("Segoe UI", 10))
        style.configure("TCheckbutton", background="#eef3f7", font=("Segoe UI", 10))
        style.configure("TButton", padding=button_pad, font=("Segoe UI", 10))
        style.configure("TRadiobutton", background="#eef3f7", font=("Segoe UI", 10))
        style.configure("Accent.TButton", foreground="white", background="#126d76")
        style.configure("Accent.TMenubutton", foreground="white", arrowcolor="white", background="#126d76",
                        padding=button_pad)
        style.configure("Advisor.TPanedwindow", background=root.cget("background"))
        style.configure("Treeview", font=("Segoe UI", 10), rowheight=64, background="white", fieldbackground="white")
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"), padding=7)
        top = ttk.Frame(root, padding=(20, gap))
        top.pack(fill="x")
        if os.name == "nt":
            brand_icon = next(image for image in self.window_icons if image.width() == 32)
            ttk.Label(top, image=brand_icon).pack(side="left", padx=(0, 8))
        ttk.Label(top, text=DISPLAY_NAME, font=("Segoe UI", 23, "bold")).pack(side="left")
        self.help_button = ttk.Menubutton(top, text="Help I Want To…")
        self.help_menu = tk.Menu(self.help_button, tearoff=False)
        self.help_menu.add_command(label="Choose a journey…", command=self.choose_journey)
        self.help_menu.add_separator()
        for label, filename in HELP_JOURNEYS:
            self.help_menu.add_command(label=label, command=lambda name=filename: self.open_help_journey(name))
        self.help_menu.add_separator()
        self.help_menu.add_command(label="About IconEvolver", command=self.show_about)
        self.help_button.configure(menu=self.help_menu)
        self.help_button.pack(side="right", padx=(12, 0))
        from iconevolver.clients.windows.privacy_window import show_privacy
        self.privacy_button = ttk.Button(top, text="Privacy", command=lambda: show_privacy(self.root))
        self.privacy_button.pack(side="right", padx=(12, 0))
        self.check_name_button = ttk.Button(top, text="Check a trademark…", style="Accent.TButton",
                                            command=self.open_name_research)
        self.check_name_button.pack(side="right", padx=(12, 0))
        self.policy_label = ttk.Label(top, text="Policy 0.4.1 · Draft")
        self.policy_label.pack(side="right")
        description = ttk.Frame(root, padding=(20, 0, 20, gap))
        description.pack(fill="x")
        ttk.Label(description, text="Describe your image", font=("Segoe UI", 11, "bold")).pack(side="left", padx=(0, 12))
        self.query_entry = ttk.Entry(description, textvariable=self.query, font=("Segoe UI", 12))
        self.query_entry.pack(side="left", fill="x", expand=True)
        self.query_entry.bind("<Return>", lambda _: self.search())
        self.brand_shortlist = None
        self.brand_button = ttk.Button(description, text="Name my app & find a logo…", style="Accent.TButton",
                                       command=self.open_brand_shortlist)
        self.brand_button.pack(side="right", padx=(8, 0))

        paths = ttk.Frame(root, padding=(20, 0, 20, 2 if compact else 10))
        paths.pack(fill="x")
        paths.columnconfigure(0, weight=1)
        paths.columnconfigure(1, weight=1)
        search = ttk.Frame(paths)
        search.grid(row=0, column=0, sticky="ew", padx=(0, 12))
        self.search_button = ttk.Button(search, text="Find & modify", style="Accent.TButton", command=self.search)
        self.search_button.pack(side="left", padx=(0, 8))
        ttk.Combobox(search, textvariable=self.source, values=("All sources", "Openverse for editing", "Commons direct", "Openverse Commons"), state="readonly", width=21).pack(side="left", padx=5)
        ttk.Label(search, text="Limit").pack(side="left", padx=(10, 3))
        self.limit_box = ttk.Combobox(search, values=(10, 20, 50, 100), state="readonly", textvariable=self.limit, width=4)
        self.limit_box.pack(side="left")
        ttk.Label(paths, text="Search & verify licenses for free, then choose an image to edit.").grid(
            row=1, column=0, sticky="w", pady=(4, 0))
        create = ttk.Frame(paths)
        create.grid(row=0, column=1, sticky="ew")
        self.import_menu_button = ttk.Menubutton(create, text="Import…", style="Accent.TMenubutton")
        self.import_menu = tk.Menu(self.import_menu_button, tearoff=False)
        self.import_menu.add_command(label="Image file…", command=self.import_image)
        self.import_menu.add_command(label="Saved IconEvolver / IconPress export…", command=self.choose_saved)
        self.import_menu_button.configure(menu=self.import_menu)
        self.import_menu_button.pack(side="left", padx=(0, 8))
        self.create_button = ttk.Button(create, text="Create from scratch...", style="Accent.TButton",
                                        command=self.open_creator)
        self.create_button.pack(side="left")
        if self.community_settings:
            self.community_button = ttk.Button(create, text="Search Community Creations (itch.io)",
                                               style="Accent.TButton", command=self.open_community)
            self.community_button.pack(side="left", padx=8)
        self.library_button = ttk.Button(create, text="My images", style="Accent.TButton", width=-1,
                                         command=self.open_library)
        self.library_button.pack(side="left")
        ttk.Label(paths, text="Import to edit locally for free. Creating from scratch uses paid AI.").grid(
            row=1, column=1, sticky="w", pady=(4, 0))
        ai = ttk.Frame(root, padding=(20, 0, 20, gap))
        ai.pack(fill="x")
        self.ai_settings_button = ttk.Button(ai, text="AI settings", command=self.open_ai_settings)
        self.ai_settings_button.pack(side="left", padx=(0, 8))
        self.interpret_button = ttk.Button(ai, text="Interpret with AI", command=self.interpret)
        self.interpret_button.pack(side="left", padx=(0, 10))
        self.review_box = ttk.Checkbutton(ai, text="Review keywords first", variable=self.review_keywords,
                                          command=self.update_intent_label)
        self.review_box.pack(side="left", padx=(0, 8))
        self.restore_button = ttk.Button(ai, text="Restore description", command=self.restore_description, state="disabled")
        self.restore_button.pack(side="left", padx=(0, 8))
        self.update_intent_label()
        ttk.Label(ai, textvariable=self.intent_message, wraplength=445).pack(side="left", fill="x", expand=True)
        prefs = ttk.LabelFrame(root, text="Your intended use", padding=(12, 2 if compact else 6))
        prefs.pack(fill="x", padx=20, pady=(0, 2 if compact else 10))
        prefs.columnconfigure(2, weight=1)
        ttk.Combobox(prefs, textvariable=self.use, values=tuple(USES), state="readonly", width=28).grid(
            row=0, column=0, padx=(0, 14), sticky="w")
        ttk.Label(prefs, text="License preference").grid(row=0, column=1, padx=(0, 6))
        self.terms_box = ttk.Combobox(prefs, textvariable=self.terms, values=tuple(IMAGE_TERMS),
                                      state="readonly", width=51)
        self.terms_box.grid(row=0, column=2, sticky="ew")
        self.advanced_button = ttk.Button(prefs, text="Advanced...", command=self.toggle_advanced)
        self.advanced_button.grid(row=0, column=3, padx=(12, 0))
        ttk.Label(prefs, textvariable=self.terms_hint, wraplength=960).grid(
            row=1, column=0, columnspan=4, sticky="w", pady=(5, 0))
        self.advanced = ttk.Frame(prefs)
        self.advanced.grid(row=2, column=0, columnspan=4, sticky="w", pady=(8, 0))
        ttk.Label(self.advanced, text="Software license").pack(side="left", padx=(0, 6))
        ttk.Combobox(self.advanced, textvariable=self.software,
                     values=("Unspecified", "MIT", "Apache-2.0", "GPL", "Proprietary"),
                     state="readonly", width=16).pack(side="left")
        ttk.Label(self.advanced, text="Saved with exports. This does not filter images or check compatibility.").pack(
            side="left", padx=12)
        self.advanced.grid_remove()
        summary = ttk.Frame(root, padding=(20, 0, 20, 5))
        summary.pack(fill="x")
        ttk.Label(summary, textvariable=self.summary, font=("Segoe UI", 12, "bold")).pack(anchor="w")
        self.browser_recovery = None
        self.recovery = ttk.Frame(summary)
        self.browser_button = ttk.Button(self.recovery, text="Open in browser", command=self.open_openverse)
        self.browser_button.pack(side="left")
        self.copy_hint = ttk.Label(self.recovery, text="On the Openverse results page, press Ctrl+A then Ctrl+C.",
                                   font=("Segoe UI", 10, "bold"))
        self.copy_hint.pack(side="left", padx=12)
        self.import_button = ttk.Button(self.recovery, text="Import from clipboard", command=self.import_browser)
        self.import_button.pack(side="left", padx=(0, 6))
        self.retry_button = ttk.Button(self.recovery, text="Retry search", command=self.search)
        self.retry_button.pack(side="right")
        feedback = ttk.Frame(root)
        feedback.pack(side="bottom", fill="x", padx=20)
        self.retry_direct = ttk.Button(feedback, text="Search Commons direct", command=self.search_commons)
        self.error_details = ""
        self.error_link = ttk.Label(feedback, text="Error details", cursor="hand2", takefocus=True,
                                    foreground="#075c91", font=("Segoe UI", 10, "underline"), padding=(8, 5))
        for event in ("<Button-1>", "<Return>", "<space>"):
            self.error_link.bind(event, self.show_error_details)
        self.status.trace_add("write", self._clear_error)
        self.status_label = ttk.Label(feedback, textvariable=self.status, wraplength=740, padding=(0, 5))
        self.activity = Activity(self.root)
        self.status_label.pack(side="left", fill="x", expand=True)
        split = ttk.Panedwindow(root, orient="horizontal", style="Advisor.TPanedwindow")
        split.pack(fill="both", expand=True, padx=20, pady=(0, 2 if compact else 10))
        left, right_pane = ttk.Frame(split), ttk.Frame(split)
        split.add(left, weight=3)
        split.add(right_pane, weight=2)
        left.columnconfigure(0, weight=1)
        left.rowconfigure(1, weight=1)
        tools = ttk.Frame(left, padding=(0, 0, 0, gap))
        tools.grid(row=0, column=0, sticky="ew")
        ttk.Label(tools, text="Show").pack(side="left", padx=(0, 6))
        self.filter_button = ttk.Menubutton(tools, width=22 if compact else 34)
        self.filter_menu = tk.Menu(self.filter_button, tearoff=False)
        self.filter_button.configure(menu=self.filter_menu)
        self.filter_button.pack(side="left", padx=(0, 12))
        self.filter_icons = {}
        for key, (_, color) in FILTERS.items():
            icon = tk.PhotoImage(master=root, width=12, height=12)
            icon.put(color, to=(1, 1, 11, 11))
            self.filter_icons[key] = icon
            self.filter_menu.add_radiobutton(variable=self.filter, value=key, image=icon, compound="left")
        self._update_filters({})
        self.filter_tip = None
        self.filter_timer = None
        self.filter_button.bind("<Enter>", self._schedule_filter_tip)
        for event in ("<Leave>", "<ButtonPress>", "<KeyPress>", "<Destroy>"):
            self.filter_button.bind(event, self._hide_filter_tip, add="+")
        self.license_url_button = ttk.Button(tools, text="License URL..." if compact else "Test license by URL...", command=self.test_url)
        self.license_url_button.pack(side="right")
        ttk.Button(tools, text="Trademark..." if compact else "Trademark Advisor...", command=self.open_trademark_advisor).pack(side="right", padx=4)
        self.result_label = ttk.Label(tools, textvariable=self.result_message, width=1)
        self.result_label.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.result_label.bind("<Configure>", lambda event: self.result_label.configure(wraplength=event.width))
        pagination = ttk.Frame(right_pane, padding=(0, 0, 0, gap))
        pagination.pack(fill="x")
        pagination.pack_propagate(False)
        tools.bind("<Configure>", lambda event: pagination.configure(height=event.height))
        right = ttk.Frame(right_pane)
        right.pack(fill="both", expand=True)
        self.more = ttk.Frame(pagination)
        self.more_buttons = []
        for count in (20, 50):
            button = ttk.Button(self.more, text=f"Load {count} more", command=lambda n=count: self.load_more(n))
            button.pack(side="left", padx=(6, 0))
            self.more_buttons.append(button)
        self.tree = ttk.Treeview(left, columns=("title", "source", "license", "status"), selectmode="browse", height=6)
        self.result_sort = None
        self.result_headings = {"#0": "Preview"}
        self.tree.heading("#0", text="Preview", command=lambda: self._sort_results("#0"))
        self.tree.column("#0", width=95, minwidth=78, stretch=False)
        for name, title, width in (("title", "Image", 130 if compact else 235), ("source", "Source", 95), ("license", "License", 105), ("status", "Policy status", 120)):
            self.result_headings[name] = title
            self.tree.heading(name, text=title, command=lambda column=name: self._sort_results(column))
            self.tree.column(name, width=width, minwidth=70)
        scroll = ttk.Scrollbar(left, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.grid(row=1, column=1, sticky="ns")
        self.tree.grid(row=1, column=0, sticky="nsew")
        self.tree.tag_configure("eligible", foreground="#08635b")
        self.tree.tag_configure("review", foreground="#8a5600")
        self.tree.tag_configure("blocked", foreground="#a12639")
        self.tree.bind("<<TreeviewSelect>>", lambda _: self.inspect())
        self.validation_timer = None
        self.preview_source = None
        self.preview = ttk.Label(right, anchor="center")
        self.preview.pack(fill="x", pady=(0, 1 if compact else 4))
        ttk.Label(right, textvariable=self.preview_message, wraplength=480).pack(fill="x", padx=10)
        actions = ttk.Frame(right, padding=(8, 2 if compact else 6))
        actions.pack(fill="x")
        self.preview_button = ttk.Button(actions, text="Verified preview", width=-1, command=self.load_preview, state="disabled")
        self.preview_button.pack(side="left", padx=(0, 8))
        self.source_button = ttk.Button(actions, text="Source ↗", width=-1, command=self.open_source, state="disabled")
        self.source_button.pack(side="left")
        self.verify_license = ttk.Button(actions, text="Verify license", width=-1,
                                         command=self.verify_source, state="disabled")
        self.verify_license.pack(side="left", padx=(8, 0))
        self.review_license = ttk.Button(actions, text="AI review...", width=-1,
                                         command=self.test_license, state="disabled")
        self.review_license.pack(side="left", padx=(8, 0))
        self.accept_button = ttk.Button(right, command=self.toggle_acceptance)
        self.output = output = ttk.Frame(right)
        output.pack(fill="x", padx=8, pady=(6, 0))
        self.original_button = ttk.Button(output, text="Save original + ICO + Teams...", style="Accent.TButton",
                                          command=self.save_original, state="disabled")
        self.original_button.pack(side="left", padx=(0, 8))
        self.edit_button = ttk.Button(output, text="Edit & export...", command=self.open_editor, state="disabled")
        self.edit_button.pack(side="left")
        for button in (self.preview_button, self.source_button, self.verify_license, self.review_license,
                       self.accept_button, self.original_button, self.edit_button):
            button.configure(padding=(5 if button.master is actions else 10, 2 if compact else 4))
        self.edit_hint = tk.StringVar(root)
        self.hint_label = ttk.Label(right, textvariable=self.edit_hint, wraplength=390)
        self.hint_label.pack(fill="x", padx=10, pady=(2, 2 if compact else 6))
        right.bind("<Configure>", self._size_preview)
        tabs = ttk.Notebook(right)
        tabs.pack(fill="both", expand=True, padx=(8, 0))
        self.details = {}
        for name in ("Decision & obligations", "Source evidence"):
            panel = ttk.Frame(tabs)
            tabs.add(panel, text=name)
            text = tk.Text(panel, wrap="word", font=("Segoe UI", 10), bg="white", fg="#172c40", relief="flat", padx=12, pady=5, width=48, height=8)
            scroll = ttk.Scrollbar(panel, command=text.yview)
            text.configure(yscrollcommand=scroll.set)
            scroll.pack(side="right", fill="y")
            text.pack(fill="both", expand=True)
            self.details[name] = text
        ttk.Label(root, text="Metadata corroboration is not ownership or trademark clearance. Visual AI screening: not run. Local styles are free. Google and OpenAI edits require paid API access.", foreground="#536577", padding=(20, 0, 20, 12)).pack(fill="x")
        self.render()

    def toggle_advanced(self):
        if self.advanced.grid_info():
            self.advanced.grid_remove()
            self.advanced_button.configure(text="Advanced...")
        else:
            self.advanced.grid()
            self.advanced_button.configure(text="Hide advanced")

    def _current_preferences(self):
        return Preferences(USES[self.use.get()], self.software.get(), *(IMAGE_TERMS[self.terms.get()] or (False, False)))

    def _preferences_changed(self, *_):
        if self.editor_window and not self.editor_window.closed:
            self.editor_window.invalidate("Preferences changed. Close and reopen the editor to re-evaluate.")
        terms = IMAGE_TERMS[self.terms.get()]
        self.session.accepted.clear()
        self.terms_hint.set(TERMS_HINTS[terms])
        self.session.preferences = self._current_preferences()
        if not self.busy:
            self.status.set("Brand identity requires review." if self.use.get() == "Brand identity" else
                            "Search again to find images matching your current license preferences.")
        self.render()

    def toggle_acceptance(self):
        index = self.selected()
        if index is None or self.busy or self.editing_active:
            return
        if self.session.preferences_for(index) is not self.session.preferences:
            self.session.accepted.pop(index)
            if self.editor_window and not self.editor_window.closed:
                self.editor_window.invalidate("Acceptance changed. Reopen the editor to re-evaluate.")
            self.status.set("Acceptance removed for this image.")
        elif self.session.rows()[index][2].reason_codes == ("FEDERAL_SCOPE",):
            self.confirm_federal(index)
            return
        elif self.session.accept_terms(index):
            self.status.set("Terms accepted for this image until you search again or change preferences.")
        else:
            self.footer_error("Review the current decision before continuing.", "License review")
        self.render_decision(index)

    def confirm_federal(self, index, *, offer_ai=False):
        """Return True only for a deliberate request to continue to optional AI review."""
        record = self.session.results.records[index]
        prefs = self.session.preferences_for(index)
        agency = verified_agency(record.asset, record.evidence)
        if not agency:
            return False
        message = (
            f"{agency} federal work \u00b7 {display(record.asset.title, 100)}\n\n"
            "Commons identifies this file as public domain in the United States. "
            "IconEvolver retains the agency credit and notes changes. Check for third-party material, "
            "identifiable people, logos and agency restrictions. Do not imply endorsement.\n\n"
            "Confirm you have reviewed these limits, have any required permissions and will use "
            "this file within the U.S. scope. No AI call is needed."
        )
        if offer_ai:
            choice = messagebox.askyesnocancel("Confirm U.S. use", message +
                "\n\nYes: Confirm and enable editing for free.\nNo: Continue to optional AI review."
                "\nCancel: Leave the image unchanged.", parent=self.root, default="cancel")
        else:
            choice = messagebox.askyesno("Confirm U.S. use", message, parent=self.root, default="no")
        if (choice is None or self.selected() != index or not self.session.results
                or self.session.results.records[index] is not record or self.session.preferences_for(index) is not prefs):
            return False
        if not choice:
            return offer_ai
        if (self.session.rows()[index][2].reason_codes != ("FEDERAL_SCOPE",)
                or not self.session.accept_terms(index)):
            self.footer_error("Source or use changed. Review the image again.", "Federal use")
            return False
        self.status.set("U.S. scope confirmed for this image and current use.")
        self.render_decision(index)
        return False

    def render_decision(self, index):
        decision = self.session.rows()[index][2]
        if self.selected() == index and self.filter.get() not in ("all", decision.status):
            self.filter.set("all")
        self.render()
        return decision

    def verify_source(self):
        index = self.selected()
        if index is None or self.busy or self.editing_active or index in self.refresh_queue:
            return
        _, record, decision = self.session.rows()[index]
        if decision.status == "eligible" or "SOURCE_UNAPPROVED" in decision.reason_codes:
            return
        token = self.generation
        self.busy = True
        self._busy_controls(True)
        self.inspect()
        self.status.set("Checking the original Commons file and license for free...")

        def work():
            try:
                evidence = self.service.verifier.verify(record.asset)
            except Exception:
                evidence = None
            self.events.put((token, "source_check", (index, record, evidence)))

        self.executor.submit(work)

    def test_url(self):
        if not self.busy and not self.editing_active:
            from iconevolver.clients.windows.license_url import LicenseDialog
            self.license_dialog = LicenseDialog(self)

    def choose_journey(self, *, startup=False):
        from iconevolver.clients.windows.journey_picker import JourneyPicker, skip_on_startup
        if self.closed or (startup and skip_on_startup()):
            return
        if self.busy or self.editing_active:
            self.status.set("Finish your current task before choosing a journey.")
            return
        return JourneyPicker(self)

    def open_brand_shortlist(self):
        if self.busy or self.editing_active:
            return
        if self.brand_shortlist is not None:
            self.brand_shortlist.restore()
        else:
            from iconevolver.clients.windows.naming_shortlist_window import NamingShortlistWindow
            self.brand_shortlist = NamingShortlistWindow(self, self.root)
        return self.brand_shortlist

    def prepare_visual_search(self, shortlist, keywords):
        """Stage a literal query without starting discovery or changing the use policy."""
        if self.busy or self.editing_active:
            return False
        self.brand_shortlist = shortlist
        self.brand_button.configure(text="Return to shortlist…")
        if self.query.get() != keywords:
            self.original_description = self.query.get()
        self.intent_result = None
        self.intent_accepted_at = None
        self.query.set(keywords)
        self.restore_button.configure(state="normal" if self.original_description else "disabled")
        self.intent_message.set("Review your keywords, then click Find & modify. Search with AI is optional and may cost money.")
        self.status.set("Keywords ready. Current results belong to the previous search." if self.session.results is not None
                        else "Keywords ready. Review or edit them before searching.")
        self.root.lift()
        self.query_entry.focus_set()
        self.query_entry.icursor("end")
        return True

    def open_name_research(self):
        from iconevolver.clients.windows.name_research_window import NameResearchWindow
        return NameResearchWindow(self, self.root)

    def open_trademark_advisor(self):
        from iconevolver.clients.windows.trademark_window import TrademarkDialog
        TrademarkDialog(self)

    def open_license_file(self, results):
        self._reset_search()
        self.recovery.pack_forget()
        self.browser_recovery = None
        self.session.results = results
        self.query.set(results.query)
        self.search_scope = self._scope()
        self.filter.set("all")
        self.status.set("Commons file verified. Review its terms under Decision & obligations.")
        self.test_license()

    def test_license(self):
        index = self.selected()
        if index is None or self.busy or self.editing_active:
            return
        record = self.session.results.records[index]
        prefs = self.session.preferences_for(index)
        path = license_review.report_path(record, prefs, self.service.policy_loader())
        if not path:
            self.footer_error("Select an exact Commons file with current page evidence.", "AI license test")
            return
        decision = self.session.rows()[index][2]
        if decision.reason_codes == ("FEDERAL_SCOPE",) and not self.confirm_federal(index, offer_ai=True):
            return
        if self.session.can_accept(decision) and "CREDIT_CREATOR" in decision.obligations:
            terms = "Credit the creators, retain the title, notices and license link, and indicate changes."
            if "SHARE_ALIKE_ASSET_SAME_LICENSE" in decision.obligations:
                terms += " Share adapted artwork under the same license."
            choice = messagebox.askyesnocancel(
                "Verified license", f"{display(record.asset.title, 100)}\n{record.evidence.license_uri}\n\n"
                f"{terms}\n\nYes: Accept these terms for this image without an AI call.\n"
                "No: Continue to optional AI review.\nCancel: Leave this image unchanged.",
                default="cancel", parent=self.root)
            if (choice is None or self.selected() != index or self.session.results.records[index] is not record
                    or self.session.preferences_for(index) is not prefs):
                return
            if choice:
                self.toggle_acceptance()
                return
        note = license_review.read_report(path)
        if note and not messagebox.askyesno("Saved AI license assessment",
                note.description() + "\n\nRun another potentially paid check?",
                default="no", parent=self.root):
            return
        config = self.reasoning_config or self.default_intent
        if not config:
            self.open_ai_settings()
            return
        confirmed = messagebox.askyesno("Test license with AI",
            f"{display(record.asset.title, 100)} · {prefs.intended_use} use\n\n"
            f"Send the public Commons file page text, rights metadata and intended use to "
            f"{config.provider} ({config.model})? Charges may apply. No image is sent.\n\n"
            "An exact, unconditional no-credit grant can enable editing until the metadata expires. Results are saved locally.",
            default="no", parent=self.root)
        if not confirmed:
            return
        token = self.generation
        self.busy = True
        self._busy_controls(True)
        self.inspect()
        self.status.set("Rechecking Commons and requesting a text-only license assessment...")

        def valid():
            return (not self.closed and self.generation == token and self.session.results is not None
                    and self.session.results.records[index] is record and self.session.preferences_for(index) is prefs)

        def work():
            try:
                note = license_review.review(self.service, self.intent_service, record, prefs, config,
                                             confirmed=confirmed, context_valid=valid)
                self.events.put((token, "license_note", (index, record, note)))
            except license_review.ReviewError as exc:
                self.events.put((token, "license_error", str(exc)))
        self.executor.submit(work)

    def save_original(self):
        index = self.selected()
        if index is None or self.busy or self.editing_active:
            return
        _, record, decision = self.session.rows()[index]
        if decision.status != "eligible":
            return
        prefs = self.session.preferences_for(index)
        destination = choose_destination(self.root)
        if destination and self.selected() == index and prefs is self.session.preferences_for(index):
            self.export_saved(None, destination, "fit", original=record)

    def choose_saved(self):
        if self.busy or self.editing_active:
            return
        folder = filedialog.askdirectory(parent=self.root, title="Choose an IconEvolver or IconPress export folder", mustexist=True)
        if folder:
            return choose_formats(self.root, lambda dest, teams: self.export_saved(folder, dest, teams))

    def export_saved(self, folder, destination, teams, *, original=None):
        if self.busy or self.editing_active:
            return
        self.busy = True
        self._busy_controls(True)
        index = self.selected() if original is not None else None
        prefs, token = self.session.preferences_for(index), self.generation
        self.status.set("Checking the source and saving your files...")
        def valid():
            return not self.closed and self.generation == token and self.session.preferences_for(index) is prefs
        def work():
            try:
                if original is not None:
                    path = self.edit_service.export_original(original, prefs, destination, teams=teams, context_valid=valid)
                else:
                    path = self.edit_service.export_saved(folder, prefs, destination, teams=teams, context_valid=valid)
                self.events.put((token, "original_saved" if original is not None else "saved", path))
            except Exception as exc:
                message = str(exc) if isinstance(exc, EditingError) else "Could not save the image files."
                self.events.put((token, "saved_error", message))
        self.executor.submit(work)

    def open_ai_settings(self):
        if not self.busy and not self.editing_active:
            from iconevolver.clients.windows.ai_settings import show_settings
            return show_settings(self)

    def _busy_controls(self, busy):
        self.activity.set(busy)
        self.restore_button.configure(state="disabled" if busy or self.editing_active or not self.original_description else "normal")
        for button in (*self.more_buttons, self.license_url_button, self.library_button, self.import_menu_button,
                       self.import_button, self.browser_button, self.retry_button, self.search_button, self.brand_button,
                       self.interpret_button, self.ai_settings_button, self.review_box, self.create_button):
            button.configure(state="disabled" if busy or self.editing_active else "normal")

    def update_intent_label(self):
        config = self.reasoning_config or self.default_intent
        name = {"google": "Google", "openai": "OpenAI", "anthropic": "Anthropic"}
        action = "Suggest keywords" if self.review_keywords.get() else "Search with AI"
        self.interpret_button.configure(text=action + (f" ({name[config.provider]})" if config else ""))

    def restore_description(self):
        if self.original_description and not self.busy and not self.editing_active:
            self.query.set(self.original_description)
            self.original_description = None
            self.restore_button.configure(state="disabled")
            self.query_entry.focus_set()
            self.status.set("Description restored. Choose Find & modify for literal search.")

    def interpret(self):
        if self.busy or self.editing_active:
            return
        config = self.reasoning_config or self.default_intent
        if config is None:
            self.footer_error("Choose a valid text provider and model in AI settings.", "AI settings")
            self.open_ai_settings()
            return
        description = self.query.get()
        review = self.review_keywords.get()
        scope = (self.source.get(), self.limit.get())
        if not 1 <= len(description.strip()) <= 2000:
            self.footer_error("Enter a description of 1-2000 characters for AI interpretation.", "AI search")
            return
        self.generation += 1
        token = self.generation
        self.busy = True
        self.preview_busy = False
        self._busy_controls(True)
        self.result_message.set("Finding search keywords...")
        self.activity.set(True, "Waiting for AI search…")
        self.status.set(f"Interpreting with {config.provider} / {config.model}...")
        def work():
            try:
                result = self.intent_service.parse(description, config)
                self.events.put((token, "intent", (description, result, review, scope)))
            except MissingIntentKey as exc:
                self.events.put((token, "intent_key", str(exc)))
            except Exception as exc:
                message = str(exc) if isinstance(exc, IntentError) else "AI interpretation failed; use keyword search or review AI settings."
                self.events.put((token, "intent_error", message))
        self.executor.submit(work)

    def _clear_error(self, *_):
        self.error_details = ""
        self.error_link.pack_forget()

    def footer_error(self, message, operation, *, detail=None, recovery=False):
        self.status.set(message)
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        parts = [f"{DISPLAY_NAME}   /   {timestamp}", operation, display(detail or message, 4000)]
        self.error_recovery = bool(recovery and self.recovery_url)
        if self.error_recovery:
            parts.append("Openverse image search   /   api.openverse.org/v1/images/   /   format=json")
            parts.append("Try Commons direct or open the browser results. Once the image list loads, "
                         "press Ctrl+A then Ctrl+C and choose Import from clipboard in IconEvolver.")
        self.error_details = "\n\n".join(parts)
        self.error_link.pack(side="right", before=self.status_label)

    def show_error_details(self, event=None):
        if not self.error_details:
            return
        from tkinter.scrolledtext import ScrolledText
        dialog = tk.Toplevel(self.root)
        dialog.title("IconEvolver - Error details")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.bind("<Escape>", lambda _: dialog.destroy())
        panel = ttk.Frame(dialog, padding=16)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="Error details", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        text = ScrolledText(panel, width=72, height=14, wrap="word", font=("Segoe UI", 10), padx=8, pady=8)
        text.pack(fill="both", expand=True, pady=10)
        text.insert("1.0", self.error_details)
        text.configure(state="disabled")

        def copy():
            dialog.clipboard_clear()
            dialog.clipboard_append(text.get("1.0", "end-1c"))
            copy_button.configure(text="Copied")

        copy_button = ttk.Button(panel, text="Copy details", command=copy)
        copy_button.pack(side="left")
        if self.error_recovery:
            def recover(action):
                dialog.destroy()
                action()

            ttk.Button(panel, text="Open in browser", command=lambda: recover(self.open_openverse)).pack(
                side="left", padx=8)
            ttk.Button(panel, text="Search Commons direct", command=lambda: recover(self.search_commons)).pack(
                side="left")
        ttk.Button(panel, text="Close", command=dialog.destroy).pack(side="right")
        return dialog

    def search_commons(self):
        if not self.busy and not self.editing_active:
            self.source.set("Commons direct")
            self.search()

    def _reset_search(self):
        self.more.pack_forget()
        self.retry_direct.pack_forget()
        self.generation += 1
        if self.editor_window and not self.editor_window.closed and self.editor_window.record is not None:
            self.editor_window.invalidate("Search changed. Close and reopen the editor for the selected source.")
        self.session.accepted.clear()
        self.session.results = None
        self.refresh_queue.clear()
        self.refresh_errors.clear()
        self.refresh_active = None
        self.photos.clear()
        self.viewing_photos.clear()
        self.thumbnails.clear()
        self.preview_errors.clear()
        self.preview_busy = False

    def _scope(self):
        return self.query.get(), self.source.get(), self.limit.get(), self.terms.get()

    @property
    def recovery_url(self):
        return self.browser_recovery.url if self.browser_recovery else ""

    def import_browser(self):
        recovery = self.browser_recovery
        if not recovery or self.busy or self.editing_active:
            return
        if self.search_scope != self._scope():
            self.footer_error("Search settings changed. Restore them or run a new search before importing.", "Clipboard import")
            return
        try:
            text = self.root.clipboard_get()
        except tk.TclError:
            self.footer_error("Copy the Openverse results page first (Ctrl+A, Ctrl+C).", "Clipboard import")
            return
        token = self.generation
        self.busy = True
        self._busy_controls(True)
        self.status.set("Checking browser results and verifying original sources...")

        def work():
            try:
                def progress(message):
                    if self.closed:
                        raise RuntimeError("Window closed")
                    self.events.put((token, "progress", message))
                results = self.service.import_browser_results(recovery, text, progress)
                self.events.put((token, "imported", results))
            except Exception as exc:
                message = str(exc) if isinstance(exc, AdvisorError) else "Import failed. Existing results are unchanged."
                self.events.put((token, "import_error", message))

        self.executor.submit(work)

    def open_openverse(self):
        if not self.recovery_url:
            return
        try:
            opened = webbrowser.open(self.recovery_url)
        except (OSError, webbrowser.Error):
            opened = False
        if opened:
            self.status.set("After the challenge, click inside the Image List page. Press Ctrl+A and Ctrl+C, "
                            "then click Import from clipboard. The full page or raw JSON works.")
        else:
            self.footer_error("Could not open your default browser. Check your browser settings or use Commons direct.", "Browser")

    def search(self):
        if self.busy or self.editing_active:
            return
        try:
            limit = int(self.limit.get())
            if not 1 <= limit <= 100 or not 1 <= len(self.query.get().strip()) <= 200:
                raise ValueError
        except ValueError:
            self.footer_error("Enter a search of 1–200 characters and a limit of 10, 20, 50 or 100.", "Search")
            return
        self._reset_search()
        token = self.generation
        self.search_scope = self._scope()
        self.busy = True
        self._busy_controls(True)
        self.recovery.pack_forget()
        self.browser_recovery = None
        direct = self.source.get() == "Commons direct"
        self.status.set("Searching Commons directly..." if direct or self.source.get() == "All sources"
                        else "Searching Openverse...")
        self.render()
        query, source = self.query.get(), None if self.source.get() == "All sources" else "wikimedia"
        if direct:
            source = "commons_direct"
        broad = self.terms.get() == "All licenses"
        target = self.session.preferences if not broad or self.source.get() != "Openverse Commons" else None
        intent = self.intent_result.intent if self.intent_result and self.intent_result.intent.search_terms == query else None
        self.search_plan = plan_search(query.strip(), intent)
        self.searched_text = query
        options = {"all_licenses": True} if broad and target else {}
        if self.intent_result is None or intent is None:
            self.intent_message.set("AI sends your description to the selected provider and may incur charges.")
        if target and self.search_plan and (self.search_plan.style or self.search_plan.alternatives):
            options["plan"] = self.search_plan
            self.intent_message.set("Searching: " + " / ".join(variants(self.search_plan)))
        def work():
            try:
                def progress(message):
                    if self.closed:
                        raise RuntimeError("Window closed")
                    self.events.put((token, "progress", message))
                found = self.service.search(query, limit, source, progress, editing_preferences=target,
                                            on_results=lambda r: self.events.put((token, "batch", r)), **options)
                self.events.put((token, "results", found))
            except Exception as exc:
                # No remote response body or traceback is surfaced in the UI.
                message = str(exc) if isinstance(exc, (AdvisorError, ValueError)) else "Search could not complete. Check connectivity and retry."
                recovery = exc.recovery if isinstance(exc, AdvisorError) else None
                if source == "wikimedia" and isinstance(exc, AdvisorError) and "Commons direct" not in message:
                    message += " Try Commons direct in the source list."
                self.events.put((token, "error", (message, recovery)))
        self.executor.submit(work)

    def load_more(self, count):
        results = self.session.results
        if self.busy or self.editing_active or not results or not results.pages:
            return
        if self.refresh_active is not None:
            self.footer_error("Wait for the current license check, then load more.", "Load more")
            return
        if self._scope() != self.search_scope:
            self.footer_error("Search settings changed. Restore them or run a new search.", "Load more")
            return
        self.busy = True
        self._busy_controls(True)
        token = self.generation
        self.status.set(f"Loading up to {count} more images...")

        def progress(message):
            if self.closed:
                raise RuntimeError("Window closed")
            self.events.put((token, "progress", message))

        def work():
            try:
                found = self.service.load_more(results, count, progress,
                                               lambda r: self.events.put((token, "batch", r)))
                self.events.put((token, "results", found))
            except Exception:
                self.events.put((token, "more_error", results))

        self.executor.submit(work)

    def _poll(self):
        redraw = False
        while not self.events.empty():
            token, kind, payload = self.events.get_nowait()
            if kind == "refreshed":
                self._finish_refresh(*payload)
                continue
            if token != self.generation:
                continue
            if kind == "source_check":
                self.busy = False
                self._busy_controls(False)
                index, record, evidence = payload
                results = self.session.results
                if not results or index >= len(results.records) or results.records[index] is not record:
                    self.render()
                    continue
                rows = list(results.records)
                rows[index] = replace(record, evidence=evidence)
                self.session.results = replace(results, records=tuple(rows))
                self.session.accepted.pop(index, None)
                self.refresh_errors.pop(index, None)
                decision = self.render_decision(index)
                self.status.set(f"{display(record.asset.title, 80)} · {LABELS[decision.status]} · "
                                + decision.explanations[0])
            elif kind in ("license_note", "license_error"):
                self.busy = False
                self._busy_controls(False)
                if kind == "license_error":
                    self.render()
                    self.footer_error(payload, "AI license test")
                else:
                    index, record, note = payload
                    results = self.session.results
                    if results.records[index] is record and note.snapshot_time != record.evidence.retrieved_at_utc:
                        # Only an explicit test of stale metadata can renew its timestamp.
                        rows = list(results.records)
                        rows[index] = replace(record, evidence=replace(record.evidence,
                                                                     retrieved_at_utc=note.snapshot_time))
                        self.session.results = replace(results, records=tuple(rows))
                    decision = self.render_decision(index)
                    if "VERIFIED_TEXT_GRANT" in decision.obligations:
                        message = "Policy eligible. Validated for use, editing and packaging without mandatory credit."
                    elif decision.status == "eligible":
                        message = "This image already qualifies under its verified terms."
                    elif self.session.can_accept(decision):
                        message = "Review and accept the terms shown above Save to enable editing."
                    else:
                        message = "Editing remains disabled. " + decision.explanations[0]
                        if note.rating == "Favorable":
                            if not all(note.permissions.values()):
                                message += " See the unconfirmed permissions below."
                            elif set(decision.reason_codes) <= {"PUBLIC_DOMAIN_UNVERIFIED", "LICENSE_MISSING"}:
                                message += " The excerpt did not match a supported unconditional grant on this file."
                            else:
                                message += " The AI assessment cannot override the policy reasons in Decision & obligations."
                    self.status.set(message)
                    messagebox.showinfo("AI license assessment",
                                        display(record.asset.title, 100) + "\n\n" + message
                                        + "\n\n" + note.description(), parent=self.root)
            elif kind == "batch":
                self.session.results = payload
                redraw = True
            elif kind == "more_error":
                # Revert to the last completed page and discard any previews from unfinished rows.
                for cache in (self.photos, self.viewing_photos, self.thumbnails, self.preview_errors,
                              self.refresh_queue, self.refresh_errors):
                    for index in list(cache):
                        if index >= len(payload.records):
                            del cache[index]
                self.generation += 1
                self.preview_busy = False
                self.session.results = payload
                self.busy = False
                self._busy_controls(False)
                self.footer_error("Could not finish loading images. Previous results retained. Retry Load more.", "Load more")
                self.render()
            elif kind == "progress":
                self.status.set(payload)
            elif kind in {"saved", "original_saved", "saved_error"}:
                self.busy = False
                self._busy_controls(False)
                self.render()
                if kind != "saved_error":
                    self.status.set("Export complete: " + str(payload))
                    show_saved(self.root, payload, original_only=kind == "original_saved")
                else:
                    self.footer_error(payload, "File export")
            elif kind in {"intent", "intent_error", "intent_key"}:
                self.busy = False
                self._busy_controls(False)
                self.render()
                if kind in {"intent_error", "intent_key"}:
                    self.footer_error(payload, "AI search")
                    if kind == "intent_key":
                        self.open_ai_settings()
                else:
                    original, result, review, scope = payload
                    if self.query.get() != original:
                        self.footer_error("Description changed while AI ran. Result ignored; interpret again when ready.", "AI search")
                        continue
                    self.original_description = original
                    self.restore_button.configure(state="normal")
                    planned = plan_search(result.intent.search_terms, result.intent)
                    result = replace(result, intent=planned)
                    self.intent_result = result
                    self.intent_accepted_at = datetime.now(timezone.utc)
                    self.query.set(result.intent.search_terms)
                    self.intent_message.set(f"Last AI: {result.provider} / requested {result.requested_model} / reported {result.reported_model or 'not reported'}. "
                                            f"Suggested use: {result.intent.requested_use}. Future edit: {display(result.intent.edit_prompt, 220)}")
                    if (planned.style or planned.alternatives) and self.source.get() != "Openverse Commons":
                        self.intent_message.set("Planned searches: " + " / ".join(variants(planned)))
                    if review or scope != (self.source.get(), self.limit.get()):
                        self.status.set("Keywords ready. Review them and click Find & modify.")
                        self.result_message.set("Suggested keywords only. No new search yet.")
                    else:
                        self.search()
            elif kind == "import_error":
                self.busy = False
                self._busy_controls(False)
                self.footer_error(payload, "Clipboard import")
                self.render()
            elif kind in {"results", "error", "imported"}:
                imported = kind == "imported"
                if imported:
                    self._reset_search()
                    self.recovery.pack_forget()
                    kind = "results"
                self.busy = False
                self._busy_controls(False)
                if kind == "results":
                    self.browser_recovery = payload.recovery
                    self.session.results = payload
                    if payload.searches:
                        self.intent_message.set("Searched: " + " / ".join(payload.searches) +
                                                f". Removed {payload.duplicates_removed} duplicates.")
                    for index, image in payload.previews:
                        if self.session.rows()[index][2].status == "eligible":
                            self._cache_preview(index, image, self.photos)
                    if self.use.get() == "Brand identity":
                        self.status.set("Brand identity requires separate review. Editing is disabled for this use.")
                    elif self.session.counts()["eligible"]:
                        self.status.set("Choose an eligible image to preview or edit. Search again after changing license preferences.")
                    else:
                        self.status.set("Select an image to check its requirements. You can accept terms when that is the only step left.")
                else:
                    message, self.browser_recovery = payload
                    self.footer_error("Search failed: " + display(message, 240), self.search_scope[1] + " search",
                                      detail=message, recovery=True)
                    if self.search_scope[1] in ("Openverse Commons", "Openverse for editing"):
                        self.retry_direct.pack(side="right")
                if self.recovery_url:
                    self.recovery.pack(fill="x", pady=(4, 0))
                if imported:
                    message = (f"Imported {payload.imported_count} from the clipboard. "
                               f"Removed {payload.duplicates_removed} duplicates. "
                               f"Evaluated {len(payload.records)} after applying filters and the limit.")
                    if payload.partial_error:
                        message += " " + display(payload.partial_error, 240)
                        self.footer_error(message, "Clipboard import with partial results", detail=payload.partial_error)
                    else:
                        self.status.set(message)
                elif kind == "results" and payload.partial_error:
                    prefix = "Showing partial results. " if payload.records else "Search incomplete. "
                    self.footer_error(prefix + display(payload.partial_error, 240),
                                      self.search_scope[1] + " search", detail=payload.partial_error, recovery=True)
                elif kind == "results" and payload.previews and self.session.counts()["eligible"]:
                    self.status.set("Select a source and click Edit & export to apply the style, or Create from scratch to use text only.")
                self.render()
            elif kind in {"preview", "viewing_preview", "preview_error"}:
                self.preview_busy = False
                index, value = payload
                if kind == "preview" and self.session.rows()[index][2].status != "eligible":
                    kind, value = "preview_error", "Preferences changed or evidence expired. Preview was not displayed."
                if kind in {"preview", "viewing_preview"}:
                    cache = self.photos if kind == "preview" else self.viewing_photos
                    self._cache_preview(index, value, cache)
                    self.preview_errors.pop(index, None)
                else:
                    self.preview_errors[index] = value
                # Update only the completed row. Rebuilding the table here would reset scrolling.
                if kind != "preview_error" and self.tree.exists(str(index)):
                    self.tree.item(str(index), image=self.thumbnails[index])
                    if self.result_sort and self.result_sort[0] == "#0":
                        self._order_results()
                self._refresh_decisions()
                self.inspect()
        if not self.closed:
            if redraw and self.busy:
                self.render()
            self.root.after(80, self._poll)

    def _update_filters(self, counts):
        for index, (key, (label, _)) in enumerate(FILTERS.items()):
            count = sum(counts.values()) if key == "all" else counts.get(key, 0)
            if key == "eligible" and counts.get("refreshing"):
                label = "Available + refreshing"
                count += counts["refreshing"]
            text = f"  {label} ({count})"
            self.filter_menu.entryconfigure(index, label=text)
            if key == self.filter.get():
                self.filter_button.configure(text=text, image=self.filter_icons[key], compound="left")

    def _hide_filter_tip(self, event):
        if self.filter_timer:
            self.filter_button.after_cancel(self.filter_timer)
            self.filter_timer = None
        if self.filter_tip:
            self.filter_tip.destroy()
            self.filter_tip = None

    def _schedule_filter_tip(self, event):
        self._hide_filter_tip(event)
        self.filter_timer = self.filter_button.after(500, self._show_filter_tip)

    def _show_filter_tip(self):
        self.filter_timer = None
        tip = self.filter_tip = tk.Toplevel(self.filter_button)
        tip.overrideredirect(True)
        button = self.filter_button
        tip.geometry(f"+{button.winfo_rootx()}+{button.winfo_rooty() + button.winfo_height() + 3}")
        ttk.Label(tip, padding=10, relief="solid", wraplength=410,
                  text="Filter the images already evaluated. No new search runs. "
                       "Available images meet the current policy for your selected use. "
                       "Choose All images found to inspect why others need review or are excluded.").pack()

    def selected(self):
        items = self.tree.selection()
        return int(items[0]) if items else None

    def _sort_results(self, column):
        reverse = self.result_sort == (column, False)
        self.result_sort = column, reverse
        for key, title in self.result_headings.items():
            arrow = (" ▼" if reverse else " ▲") if key == column else ""
            self.tree.heading(key, text=title + arrow)
        self._order_results()
        if self.tree.selection():
            self.tree.see(self.tree.selection()[0])

    def _order_results(self):
        if not self.result_sort:
            return
        column, reverse = self.result_sort

        def key(iid):
            if column == "#0":
                return int(iid) not in self.thumbnails
            return self.tree.set(iid, column).casefold()

        # Keep record IDs intact for verification, preview delivery and export.
        children = self.tree.get_children()
        ordered = sorted(children, key=key, reverse=reverse)
        if tuple(ordered) != children:
            self.tree.set_children("", *ordered)

    def render(self, keep_selection=True, keep_preview_message=False):
        selected = self.selected() if keep_selection else None
        policy = self.service.policy_loader().validated()
        self.policy_label.configure(text="Policy 0.4.1 · Draft" if policy else "Policy invalid · approval disabled")
        records = self.session.rows()
        self._schedule_validation_expiry(records)
        self._last_decisions = tuple((d.status, d.reason_codes, d.policy_sha256) for _, _, d in records)
        for index, record, decision in records:
            if index not in self.refresh_errors and self.session.expired_only(record, decision):
                self.refresh_queue.setdefault(index, (record, self.session.preferences_for(index)))
        self._start_refresh()
        counts = dict(eligible=0, review=0, blocked=0, refreshing=0)
        rows = []
        for index, record, decision in records:
            pending = index in self.refresh_queue and self.session.expired_only(record, decision)
            status = "refreshing" if pending else decision.status
            counts[status] += 1
            if self.filter.get() in ("all", "eligible" if pending else status):
                rows.append((index, record, decision))
        if self.session.results and self.session.results.display_order:
            positions = {index: rank for rank, index in enumerate(self.session.results.display_order)}
            rows.sort(key=lambda row: positions.get(row[0], row[0]))
        if self.filter.get() == "all":
            rows.sort(key=lambda row: row[2].status != "eligible" and row[0] not in self.refresh_queue)
        total = len(records)
        self.summary.set(f"{total} evaluated   ·   {counts['eligible']} policy eligible   ·   {counts['review']} review required   ·   {counts['blocked']} blocked")
        if counts["refreshing"]:
            self.summary.set(self.summary.get() + f"   /   {counts['refreshing']} refreshing")
        scroll = self.tree.yview()[0] if self.tree.get_children() else 0
        self.tree.delete(*self.tree.get_children())
        self._update_filters(counts)
        for index, record, decision in rows:
            a = record.asset
            label = "Refreshing..." if index in self.refresh_queue and self.session.expired_only(record, decision) else LABELS[decision.status]
            if decision.reason_codes == ("FEDERAL_SCOPE",):
                label = "Confirm U.S. use"
            elif self.session.can_accept(decision):
                label = "Accept credit + ShareAlike" if "SHARE_ALIKE_DECLINED" in decision.reason_codes else "Attribution required"
            kwargs = {"image": self.thumbnails[index]} if index in self.thumbnails else {}
            license_text = ("US federal" if record.evidence and record.evidence.license_uri == STATUTE
                            else display(f"{a.license_code or '?'} {a.license_version or ''}", 35))
            if "VERIFIED_TEXT_GRANT" in decision.obligations:
                label, license_text = "Policy eligible", "No credit"
            self.tree.insert("", "end", iid=str(index), text="—", values=(display(a.title, 120), display(a.source, 30), license_text, label), tags=(decision.status,), **kwargs)
        self._order_results()
        results = self.session.results
        if not self.busy:
            if results and results.pages:
                self.more.pack(side="right")
                for button in self.more_buttons:
                    button.configure(state="disabled" if self.editing_active else "normal")
            else:
                self.more.pack_forget()
        if counts["refreshing"]:
            message = "Refreshing license verification... You can keep browsing."
        elif self.busy:
            message = f"Checking sources... {total} evaluated so far."
        elif self.session.results is None:
            message = "No results loaded."
        elif total == 0:
            message = ("No matches on these pages. Load more to continue." if results.pages else
                       "Try fewer keywords or return to the shortlist for a different visual idea." if self.brand_shortlist
                       else "No results found. Try fewer keywords or another source.")
        elif not rows:
            message = "No matches here. Choose All images found for reasons or search again with different preferences."
        else:
            # The summary above the table already gives the total evaluated.
            # Wrapping this field to many lines also pushes down the license tabs.
            message = (f"{len(rows)} of {total}" if self._compact
                       else f"Showing {len(rows)} of {total} evaluated.")
            if results.catalog_total is not None and results.catalog_total >= total:
                message += (f" · {results.catalog_total} catalog matches" if self._compact
                            else f" {results.catalog_total} catalog matches before filtering.")
        self.result_message.set(message)
        ids = {str(index) for index, _, _ in rows}
        if selected is not None and str(selected) in ids:
            self.tree.selection_set(str(selected))
            self.tree.yview_moveto(scroll)
            if not self.busy:
                self.tree.see(str(selected))
        elif rows:
            self.tree.selection_set(self.tree.get_children()[0])
        self.inspect(keep_message=keep_preview_message)

    def _schedule_validation_expiry(self, rows):
        if self.validation_timer is not None:
            self.root.after_cancel(self.validation_timer)
            self.validation_timer = None
        expiries = []
        policy = self.service.policy_loader()
        for _, record, decision in rows:
            if "VERIFIED_TEXT_GRANT" in decision.obligations:
                note = license_review.read_report(license_review.report_path(record, self.session.preferences, policy))
                if note:
                    expiries.append(note.expires)
        if expiries:
            delay = (min(expiries) - datetime.now(timezone.utc)).total_seconds()
            self.validation_timer = self.root.after(max(1, int(delay * 1000) + 1), self.render)

    def _size_preview(self, event=None):
        panel = self.preview.master
        width = max(240, panel.winfo_width() - 24)
        self.hint_label.configure(wraplength=width)
        photo = self.preview_source
        if photo is None:
            return
        reserved = (self.output.winfo_reqheight() + self.review_license.winfo_reqheight()
                    + self.hint_label.winfo_reqheight() + 113)
        if self.accept_button.winfo_manager():
            reserved += self.accept_button.winfo_reqheight()
        # Keep the license tabs readable even when a full-size preview and
        # per-image acceptance button are both present.
        height = max(28 if self._compact else 42, min(120, panel.winfo_height() - reserved - 110))
        if photo.height() > height or photo.width() > width:
            thumb = ImageTk.getimage(photo)
            thumb.thumbnail((width, height), Image.Resampling.LANCZOS)
            photo = ImageTk.PhotoImage(thumb, master=self.root)
        self.preview.displayed = photo
        self.preview.configure(image=photo)

    def inspect(self, keep_message=False):
        self.preview_source = None
        index = self.selected()
        self.preview.configure(image="")
        self.preview_photo = None
        if self.preview_timer is not None and getattr(self, "_preview_index", None) != index:
            self.root.after_cancel(self.preview_timer)
            self.preview_timer = None
        self.accept_button.pack_forget()
        self.verify_license.configure(state="disabled")
        self.review_license.configure(state="disabled", text="AI review...")
        self.edit_hint.set("Select an image to check editing requirements.")
        for text in self.details.values():
            text.configure(state="normal")
            text.delete("1.0", "end")
        self.preview_button.configure(state="disabled")
        self.source_button.configure(state="disabled")
        self.edit_button.configure(state="disabled")
        self.original_button.configure(state="disabled")
        if self.editor_window and not self.editor_window.closed:
            current = self.session.results.records[index] if index is not None and self.session.results else None
            if self.editor_window.record is not None and current is not self.editor_window.record:
                self.editor_window.invalidate("Selected source changed. Close and reopen the editor.")
        if index is None:
            self.preview_message.set("Select a result. Use All images found to inspect excluded images.")
        else:
            _, record, decision = self.session.rows()[index]
            asset, evidence = record.asset, record.evidence
            eligible = decision.status == "eligible"
            agency = verified_agency(asset, evidence)
            path = license_review.report_path(record, self.session.preferences, self.service.policy_loader())
            note = license_review.read_report(path)
            if (not eligible and "SOURCE_UNAPPROVED" not in decision.reason_codes
                    and not self.busy and not self.editing_active and index not in self.refresh_queue):
                self.verify_license.configure(state="normal")
            if path and not self.busy and not self.editing_active and index not in self.refresh_queue:
                self.review_license.configure(state="normal", text=f"AI: {note.rating}..." if note else "AI review...")
            hint = "Save includes the original, shortcut icon and Teams background."
            if not eligible:
                reason = next((message for code, message in zip(decision.reason_codes, decision.explanations)
                               if code not in {"FEDERAL_SCOPE", "ATTRIBUTION_DECLINED", "SHARE_ALIKE_DECLINED"}),
                              decision.explanations[0])
                hint = "Edit disabled · " + reason
                if "SOURCE_UNAVAILABLE" in decision.reason_codes and "SOURCE_UNAPPROVED" not in decision.reason_codes:
                    hint = "Click Verify license to retry Commons for free. AI review needs a verified file."
                if decision.reason_codes == ("FEDERAL_SCOPE",):
                    hint = f"Edit disabled · Review {agency} restrictions and confirm U.S. use above."
            elif self.busy or self.editing_active:
                hint = "Edit disabled · Wait for the current task or close the active editor."
            elif agency:
                hint = f"{agency} · U.S. scope confirmed. Retain credit and avoid endorsement."
            if note and "VERIFIED_TEXT_GRANT" in decision.obligations and not self.busy and not self.editing_active:
                hint = f"No credit required. Validation expires at {note.expires.astimezone():%H:%M:%S}."
                self.review_license.configure(text="Validated...")
            if note and note.rating == "Concern":
                hint = "AI flagged a concern. Read the saved note. " + hint
            self.edit_hint.set(hint)
            self.hint_label.configure(foreground="#824000" if not eligible or hint.startswith("AI flagged") else "#172c40")
            accepted = self.session.preferences_for(index) is not self.session.preferences
            if accepted or self.session.can_accept(decision):
                label = ("Undo acceptance for this image" if accepted else
                         f"Review {agency} terms and confirm U.S. use..." if agency else
                         "Accept attribution and ShareAlike for this image" if "SHARE_ALIKE_DECLINED" in decision.reason_codes
                         else "Accept attribution for this image")
                self.accept_button.configure(text=label, state="disabled" if self.busy or self.editing_active else "normal")
                self.accept_button.pack(before=self.output, anchor="w", padx=8)
            if index in self.photos and eligible:
                self.preview_photo = self.photos[index]
                self.preview_source = self.preview_photo
                self.preview_message.set(f"Preview · {display(evidence.creator if evidence else asset.creator, 100)} · {agency or display(asset.license_code, 20).upper()} {display(asset.license_version, 15)}")
            elif index in self.viewing_photos or index in self.photos:
                # Only verified, eligible images populate preview_photo for the editor.
                self.preview_source = self.viewing_photos.get(index, self.photos.get(index))
                self.preview_message.set(self.preview_errors.get(
                    index, "View only. Load a verified preview to check the original." if eligible
                    else "View only. " + LABELS[decision.status] + ". See Decision & obligations."))
            elif index in self.preview_errors:
                self.preview_message.set(self.preview_errors[index])
            elif not keep_message:
                self.preview_message.set("Loading preview..." if eligible else "Loading preview for viewing only...")
                if not self.preview_busy and self.preview_timer is None:
                    self._preview_index = index
                    self.preview_timer = self.root.after(350, self._auto_preview)
            self._size_preview()
            self.preview_button.configure(text="Verified preview" if eligible else "Preview (view only)",
                                          state="disabled" if self.preview_busy else "normal")
            state = "normal" if decision.status == "eligible" and not self.busy and not self.editing_active else "disabled"
            self.edit_button.configure(state=state)
            self.original_button.configure(state=state)
            if image_page(record):
                self.source_button.configure(state="normal")
            guidance = []
            if "CREDIT_CREATOR" in decision.obligations:
                guidance.append("Credit the creator, retain notices, link the source and license, and mark edits.")
            if "SHARE_ALIKE_ASSET_SAME_LICENSE" in decision.obligations:
                guidance.append(f"Share modified artwork under the same CC BY-SA {asset.license_version} license.")
            explanation = [display(asset.title), LABELS[decision.status].upper(), *guidance, "", *decision.explanations, "", "Reason codes", *decision.reason_codes, "", "Obligations", *decision.obligations, "", f"Creator: {display(evidence.creator if evidence else asset.creator)}", f"Declared license: {display(asset.declared_license_uri)}", f"Corroborated license: {display(evidence.license_uri if evidence else None)}", "", "Software license is context only; artwork retains its own terms.", "Visual AI screening: not run"]
            if index in self.refresh_queue and self.session.expired_only(record, decision):
                explanation = [display(asset.title), "Refreshing license verification...",
                               "Preview is available while editing and saving wait for verification."]
                if index in self.photos or index in self.viewing_photos:
                    self.preview_message.set("View only. Refreshing license verification...")
            elif index in self.refresh_errors:
                explanation.insert(2, self.refresh_errors[index])
            if agency:
                explanation[2:2] = [f"{agency} · U.S. federal work, 17 USC 105. Check agency use restrictions.",
                                     "https://www.nasa.gov/nasa-brand-center/images-and-media/" if agency == "NASA" else STATUTE]
            if note:
                explanation[2:2] = [note.description(), "The independent file and source checks still apply."]
            self.details["Decision & obligations"].insert("end", "\n".join(explanation))
            facts = [f"Source page: {display(asset.source_page_url)}", f"Identity: {display(asset.canonical_source_id)}", f"Discovery retrieved: {self.session.results.retrieved_at_utc}", f"Policy: {decision.policy_version or 'invalid'}", f"Intent fingerprint: {decision.intent_fingerprint}"]
            if evidence:
                facts += [f"Page ID: {evidence.page_id}", f"Revision: {evidence.revision}", f"Retrieved UTC: {evidence.retrieved_at_utc}", f"Media: {display(evidence.media_url)}", f"Media SHA-1: {display(evidence.media_sha1)}", f"Snapshot SHA-256: {evidence.snapshot_sha256}", "", "Captured metadata (inert text)", json.dumps(json.loads(evidence.snapshot), indent=2, ensure_ascii=True)]
            self.details["Source evidence"].insert("end", "\n".join(facts))
        for text in self.details.values():
            text.configure(state="disabled")

    def _cache_preview(self, index, image, cache):
        cache[index] = ImageTk.PhotoImage(image)
        small = image.copy()
        small.thumbnail((56, 56))
        self.thumbnails[index] = ImageTk.PhotoImage(small)

    def _auto_preview(self):
        self.preview_timer = None
        index = self.selected()
        if (index is not None and index not in self.photos and index not in self.viewing_photos
                and index not in self.preview_errors):
            self.load_preview(thumbnail_only=True)

    def load_preview(self, *, thumbnail_only=False):
        index = self.selected()
        if index is None or self.preview_busy:
            return
        record = self.session.results.records[index]
        self.preview_errors.pop(index, None)
        preferences, token = self.session.preferences_for(index), self.generation
        verified = not thumbnail_only and self.session.rows()[index][2].status == "eligible"
        self.preview_busy = True
        self.preview_button.configure(state="disabled")
        self.preview_message.set("Verifying and loading a bounded original raster…")
        if not verified:
            self.preview_message.set("Loading a view-only thumbnail...")
        def work():
            try:
                if verified:
                    try:
                        value = self.service.preview(record, preferences)
                    except PreviewError:
                        raise
                    except Exception:
                        # A failed verification may still allow browsing a public thumbnail.
                        pass
                    else:
                        self.events.put((token, "preview", (index, value)))
                        return
                value = self.service.viewing_preview(record)
                self.events.put((token, "viewing_preview", (index, value)))
            except PreviewTimeout:
                self.events.put((token, "preview_error", (index, "Preview skipped. This image took too long. Select another image or retry.")))
            except Exception:
                self.events.put((token, "preview_error", (index, "Preview unavailable or source changed. Try Source or repeat the search.")))
        self.executor.submit(work)

    def open_source(self):
        index = self.selected()
        if index is not None:
            url = image_page(self.session.results.records[index])
            if url:
                webbrowser.open(url)

    def mark_query_edited(self, *_):
        self.query_edited = True

    def open_library(self):
        if self.busy or self.editing_active:
            return
        from iconevolver.clients.windows.image_library import LibraryWindow
        return LibraryWindow(self)

    def open_help_journey(self, filename):
        try:
            path = journey_pdf(filename)
        except (ValueError, OSError):
            self.footer_error("Help guide unavailable. Check that you have the complete IconEvolver package.", "Journey help")
            return
        try:
            os.startfile(str(path))
        except (OSError, AttributeError):
            self.footer_error("Could not open the help PDF. Open it with your PDF viewer.", "Journey help", detail=str(path))

    def show_about(self):
        window = tk.Toplevel(self.root)
        window.title("About IconEvolver")
        window.transient(self.root)
        window.configure(bg="#eef3f7")
        window.resizable(False, False)

        panel = ttk.Frame(window, padding=24)
        panel.pack(fill="both", expand=True)
        header = ttk.Frame(panel)
        header.pack(fill="x")
        with Image.open(resource_root() / "packaging" / "iconevolver.ico") as icon:
            window.logo = ImageTk.PhotoImage(icon.ico.getimage((128, 128)), master=window)
        ttk.Label(header, image=window.logo).pack(side="left", padx=(0, 20))
        identity = ttk.Frame(header)
        identity.pack(side="left", fill="x", expand=True)
        ttk.Label(identity, text="IconEvolver™", font=("Segoe UI", 24, "bold")).pack(anchor="w")
        ttk.Label(identity, text=f"Version {VERSION} · Community · {MILESTONE}").pack(anchor="w", pady=(3, 9))
        ttk.Label(identity, text="by EnterpriseEvolver.ai™", font=("Segoe UI", 13, "bold")).pack(anchor="w")
        ttk.Label(identity, text="Small solutions, big results.").pack(anchor="w", pady=(3, 0))

        links = ttk.Frame(panel)
        links.pack(fill="x", pady=(18, 20))
        ttk.Button(links, text="GitHub repository ↗", command=lambda: webbrowser.open(
            "https://github.com/EnterpriseEvolver/IconEvolver")).pack(side="left", padx=(0, 10))
        ttk.Button(links, text="Microsoft Store ↗", style="Accent.TButton", command=lambda: webbrowser.open(
            "https://apps.microsoft.com/detail/9n9jpv8gt3p3")).pack(side="left")
        ttk.Button(panel, text="Third-party licenses", command=self.open_third_party_licenses).pack(anchor="w", pady=(0, 12))

        ttk.Separator(panel).pack(fill="x")
        ttk.Label(panel, text="Trademark notice", font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(15, 6))
        ttk.Label(panel, text=TRADEMARK_NOTICE, wraplength="5i", justify="left").pack(anchor="w")
        close = ttk.Button(panel, text="Close", command=window.destroy)
        close.pack(anchor="e", pady=(20, 0))
        window.bind("<Escape>", lambda _: window.destroy())
        window.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - window.winfo_reqwidth()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - window.winfo_reqheight()) // 2
        window.geometry(f"+{max(0, x)}+{max(0, y)}")
        close.focus_set()
        return window

    def open_third_party_licenses(self):
        if getattr(sys, "frozen", False):
            path = Path(sys.executable).parent / "THIRD_PARTY_NOTICES"
        else:
            path = resource_root().parent / "packaging" / "third_party"
        try:
            os.startfile(str(path))
        except OSError:
            messagebox.showerror("Third-party licenses", "Could not open the license folder.", parent=self.root)

    def import_image(self):
        from iconevolver.clients.windows.internal_window import choose_image
        return choose_image(self)

    def open_library_editor(self, draft):
        if self.busy or self.editing_active or (self.editor_window and not self.editor_window.closed):
            return
        from iconevolver.clients.windows.edit_window import EditWindow
        self.editor_window = EditWindow(self, None, self.session.preferences, draft=draft)
        return self.editor_window

    def open_community(self):
        if self.community_settings is None:
            return
        from iconevolver.clients.windows.community_window import CommunityWindow
        return CommunityWindow(self.root, self.community_settings, self.query.get() if self.query_edited else "")

    def open_creator(self):
        if self.busy or self.editing_active:
            return
        if self.session.preferences.intended_use == "brand":
            self.footer_error("Brand use requires separate review.", "Create from scratch")
            return
        if self.editor_window and not self.editor_window.closed:
            if self.editor_window.creating and self.editor_window.valid():
                self.editor_window.window.lift()
                return self.editor_window
            self.footer_error("Save any edit you want to keep and close the editor first.", "Create from scratch")
            self.editor_window.window.lift()
            return
        from iconevolver.clients.windows.edit_window import EditWindow
        self.editor_window = EditWindow(self, None, self.session.preferences)
        return self.editor_window

    def open_editor(self):
        index = self.selected()
        if index is None or self.busy or self.editing_active:
            return
        _, record, decision = self.session.rows()[index]
        if decision.status != "eligible":
            self.footer_error("Editing requires current policy eligibility; review the selected image's reasons.", "Image editing")
            return
        if self.editor_window and not self.editor_window.closed:
            if self.editor_window.record is record and self.editor_window.valid():
                self.editor_window.window.lift()
                return self.editor_window
            if self.editor_window.draft is not None or (self.editor_window.creating and self.editor_window.result):
                self.footer_error("Save any work you want to keep and close the open editor first.", "Image editing")
                self.editor_window.window.lift()
                return
            self.editor_window.close()
        from iconevolver.clients.windows.edit_window import EditWindow
        self.editor_window = EditWindow(self, record, self.session.preferences_for(index),
                                        original_photo=self.photos.get(index))
        return self.editor_window

    def _start_refresh(self):
        """One metadata request at a time, selected row first. Never restart a search."""
        if not self.refresh_queue or self.closed or self.busy:
            return
        editor = self.editor_window
        if editor and not editor.closed and editor.record is not None and not editor.busy:
            if any(editor.record is row for row, _ in self.refresh_queue.values()):
                editor.set_refreshing(True)
        if self.refresh_active is not None:
            return
        selected = self.selected()
        index = selected if selected in self.refresh_queue else next(iter(self.refresh_queue))
        original, preferences = self.refresh_queue[index]
        self.refresh_active = original

        def work():
            try:
                updated = self.service.refresh_evidence(original, preferences)
                error = None
            except Exception as exc:
                updated = None
                error = str(exc) if isinstance(exc, AdvisorError) else "Source unavailable. Repeat Find & modify to retry."
            self.events.put((None, "refreshed", (index, original, updated, error)))

        self.executor.submit(work)

    def _finish_refresh(self, index, original, updated, error):
        # A new search may already own this index. Never install an old response.
        if self.refresh_active is not original or index not in self.refresh_queue or self.refresh_queue[index][0] is not original:
            return
        self.refresh_active = None
        del self.refresh_queue[index]
        results = self.session.results
        if not results or index >= len(results.records) or results.records[index] is not original:
            self._start_refresh()
            return
        editor = self.editor_window
        attached = editor and not editor.closed and editor.record is original
        if updated is None:
            self.refresh_errors[index] = error
            if attached:
                editor.invalidate(error)
            if self.selected() == index and self.filter.get() == "eligible":
                self.filter.set("all")
            self.footer_error(error, "Source verification")
        else:
            rows = list(results.records)
            rows[index] = updated
            self.session.results = replace(results, records=tuple(rows))
            if attached:
                editor.record = updated
                editor.set_refreshing(False)
        self.render()

    def _refresh_decisions(self):
        current = tuple((d.status, d.reason_codes, d.policy_sha256) for _, _, d in self.session.rows())
        if current != self._last_decisions:
            self.render()

    def _refresh_age(self):
        self._refresh_decisions()
        if not self.closed:
            self.root.after(30000, self._refresh_age)

    def close(self):
        if self.editor_window and not self.editor_window.closed:
            self.editor_window.close()
        self.closed = True
        if self.preview_timer is not None:
            self.root.after_cancel(self.preview_timer)
        self.generation += 1
        self.executor.shutdown(wait=False, cancel_futures=True)
        self.intent_service.credentials.clear()
        self.edit_service.clear()
        self.root.destroy()


def main():
    root = tk.Tk()
    app = AdvisorApp(root)
    root.after_idle(lambda: app.choose_journey(startup=True))
    root.mainloop()


if __name__ == "__main__":
    main()
