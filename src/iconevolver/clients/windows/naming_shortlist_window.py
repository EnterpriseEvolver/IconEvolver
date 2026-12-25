"""Desktop name exploration with explicit candidate selection and evidence review."""

import threading
import tkinter as tk
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText
import webbrowser

from iconevolver.domain.intent import bounded_text
from iconevolver.services.visual_treatments import visual_treatments
from iconevolver.services.name_research import Candidate, GUIDELINES, NO_HITS, OFFICIAL_SEARCH
from iconevolver.services.naming_shortlist import (
    MAX_BATCH, MAX_SHORTLIST, WORDNET_SOURCE, Suggestion, check_candidate, refine_names, suggest_names,
)


class NamingShortlistWindow:
    def __init__(self, app, parent, description="", initial_name=""):
        self.app = app
        self.window = window = tk.Toplevel(parent)
        window.title("IconEvolver — Trademark naming shortlist")
        width, height = 1080, 820
        screen_width, screen_height = window.winfo_screenwidth(), window.winfo_screenheight()
        width, height = min(width, screen_width - 40), min(height, screen_height - 80)
        window.geometry(f"{width}x{height}+{max(0, (screen_width - width) // 2)}+{max(0, (screen_height - height) // 2)}")
        window.minsize(780, 620)
        window.transient(parent)
        self.cancel = threading.Event()
        window.bind("<Destroy>", self._destroyed, add=True)
        self.suggestions = {}
        self.results = {}
        self.checked_description = ""
        self.hidden_windows = []
        self.link_count = 0
        frame = ttk.Frame(window, padding=14)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Find a distinctive product name", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(frame, text="Select one name for visual ideas, or up to five for research. You can explore artwork before checking a name.", font=("Segoe UI", 11), wraplength=950).pack(anchor="w", pady=(3, 8))
        fields = ttk.Frame(frame)
        fields.pack(fill="x")
        fields.columnconfigure(1, weight=1)
        self.description = self._field(fields, 0, "What does the application do?", description)
        self.themes = self._field(fields, 1, "Naming themes (optional)", "")
        self.feedback = self._field(fields, 2, "Refinement preferences (optional)", "")
        ttk.Label(fields, text="Example themes: vigilance, foresight, shelter. Preferences: short, playful, no tech jargon.", font=("Segoe UI", 10)).grid(row=3, column=1, sticky="w")
        actions = ttk.Frame(frame)
        actions.pack(fill="x", pady=8)
        self.generate_button = ttk.Button(actions, text="Suggest names (free, local)", command=self.generate)
        self.generate_button.pack(side="left")
        self.refine_button = ttk.Button(actions, text="Refine with AI…", command=self.refine)
        self.refine_button.pack(side="left", padx=6)
        self.visual_button = ttk.Button(actions, text="Pick a visual treatment…", command=self.open_visuals)
        self.visual_button.pack(side="left")
        ttk.Button(actions, text="WordNet source ↗", command=lambda: webbrowser.open(WORDNET_SOURCE)).pack(side="right")
        add_row = ttk.Frame(frame)
        add_row.pack(fill="x")
        ttk.Label(add_row, text="Add your own name").pack(side="left")
        self.manual = ttk.Entry(add_row)
        self.manual.pack(side="left", fill="x", expand=True, padx=6)
        self.add_button = ttk.Button(add_row, text="Add", command=self.add_manual)
        self.add_button.pack(side="left")
        self.manual.bind("<Return>", lambda _: self.add_manual() if self.add_button.instate(["!disabled"]) else None)
        selection = ttk.Frame(frame)
        selection.pack(fill="x", pady=(9, 4))
        ttk.Label(selection, text=f"Select up to {MAX_BATCH} names (Ctrl/Shift + click). Only selected names are checked.", font=("Segoe UI", 10)).pack(side="left")
        self.check_button = ttk.Button(selection, text="Check selected names…", style="Accent.TButton", command=self.check_selected)
        self.check_button.pack(side="right")
        self.remove_button = ttk.Button(selection, text="Remove selected", command=self.remove_selected)
        self.remove_button.pack(side="right", padx=5)
        table = ttk.Frame(frame)
        table.pack(fill="both", expand=True)
        ttk.Style(window).configure("Naming.Treeview", rowheight=26, font=("Segoe UI", 10))
        self.tree = ttk.Treeview(table, columns=("rank", "name", "origin", "status", "matches", "unknown"), show="headings", selectmode="extended", height=7, style="Naming.Treeview")
        for column, label, width in (("rank", "Rank", 55), ("name", "Candidate", 200), ("origin", "Origin", 125),
                                     ("status", "Preliminary assessment", 240), ("matches", "Matches", 75), ("unknown", "Unknown", 75)):
            self.tree.heading(column, text=label)
            self.tree.column(column, width=width, minwidth=width, stretch=column in {"name", "status"})
        scroll = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.tag_configure("pass", foreground="#166534", font=("Segoe UI", 10, "bold"))
        self.tree.tag_configure("review", foreground="#9a4910", font=("Segoe UI", 10, "bold"))
        self.tree.bind("<<TreeviewSelect>>", self.show_details)
        self.status = tk.StringVar(value="WordNet suggestions stay on this computer. No check has run.")
        ttk.Label(frame, textvariable=self.status, wraplength=960, font=("Segoe UI", 10)).pack(anchor="w", pady=5)
        self.details = ScrolledText(frame, wrap="word", height=7, font=("Segoe UI", 11), state="disabled", padx=8, pady=5)
        self.details.pack(fill="both", expand=True)
        self.details.tag_configure("pass", foreground="#166534", font=("Segoe UI", 11, "bold"))
        self.details.tag_configure("review", foreground="#9a4910", font=("Segoe UI", 11, "bold"))
        self.details.tag_configure("heading", font=("Segoe UI", 13, "bold"))
        ttk.Label(frame, text="Green means preliminary assessment passed or a particular query returned no hit. Federal clearance remains a separate review.", wraplength=960, font=("Segoe UI", 10)).pack(anchor="w", pady=(5, 0))
        if initial_name.strip():
            try:
                self._add([Suggestion(bounded_text(initial_name, 120), "Entered by you", "Your name")])
            except ValueError:
                self.status.set("Enter a shorter proposed name (up to 120 characters) to add it to the shortlist.")

    def _field(self, frame, row, label, value):
        ttk.Label(frame, text=label, font=("Segoe UI", 11)).grid(row=row, column=0, sticky="w", padx=(0, 8), pady=3)
        entry = ttk.Entry(frame, font=("Segoe UI", 11))
        entry.insert(0, value)
        entry.grid(row=row, column=1, sticky="ew", pady=3)
        return entry

    def _destroyed(self, event):
        if event.widget == self.window:
            self.cancel.set()
            if self.app.brand_shortlist is self:
                self.app.brand_shortlist = None
                if not self.app.closed:
                    self.app.brand_button.configure(text="Name my app & find a logo…")

    def _busy(self, busy):
        for widget in (self.generate_button, self.refine_button, self.check_button, self.add_button, self.visual_button,
                       self.remove_button, self.description, self.themes, self.feedback, self.manual):
            widget.configure(state="disabled" if busy else "normal")

    def open_visuals(self):
        selected = self.tree.selection()
        if len(selected) != 1:
            self.status.set("Select one candidate for visual ideas. You can add an unchecked name of your own.")
            return
        name = self.suggestions[selected[0]].name
        try:
            options = visual_treatments(name, self.description.get(), self.themes.get())
        except ValueError:
            self.status.set("Use up to 500 characters for the description and 200 for naming themes.")
            return
        return VisualTreatmentWindow(self, name, options)

    def stage_query(self, keywords):
        if not self.app.prepare_visual_search(self, keywords):
            return False
        # The shortlist may have been opened from either of the two Advisor dialogs.
        current = self.window
        while current is not self.app.root:
            self.hidden_windows.append(current)
            current.withdraw()
            current = current.master
        return True

    def restore(self):
        for window in reversed(self.hidden_windows):
            window.deiconify()
        self.hidden_windows.clear()
        self.window.lift()
        self.tree.focus_set()
        self.show_details()

    def _add(self, suggestions):
        existing = {item.name.casefold() for item in self.suggestions.values()}
        added = 0
        for item in suggestions:
            if len(self.suggestions) >= MAX_SHORTLIST:
                break
            if item.name.casefold() in existing:
                continue
            iid = self.tree.insert("", "end", values=("", item.name, item.origin, "Unchecked", "–", "–"))
            self.suggestions[iid] = item
            existing.add(item.name.casefold())
            added += 1
        return added

    def add_manual(self):
        try:
            name = bounded_text(self.manual.get(), 120)
        except ValueError:
            self.status.set("Enter a candidate name (up to 120 characters).")
            return
        if self._add([Suggestion(name, "Entered by you", "Your name")]):
            self.manual.delete(0, "end")
            self.status.set("Name added. Select it explicitly if you want to run trademark checks.")
        else:
            self.status.set("Name already exists or the shortlist is full.")

    def remove_selected(self):
        for iid in list(self.tree.selection()):
            self.tree.delete(iid)
            self.suggestions.pop(iid, None)
            self.results.pop(iid, None)
        self._rank()
        self.show_details()

    def _names(self):
        return tuple(item.name for item in self.suggestions.values())

    def _poll(self, future, callback):
        if self.cancel.is_set():
            return
        if future.done():
            callback(future)
        else:
            self.window.after(100, lambda: self._poll(future, callback))

    def _start_suggestions(self, function, message):
        self._busy(True)
        self.status.set(message)
        self._poll(self.app.executor.submit(function), self._suggested)

    def generate(self):
        try:
            description = bounded_text(self.description.get(), 500)
            themes = bounded_text(self.themes.get(), 200, empty=True)
        except ValueError:
            self.status.set("Describe the application (up to 500 characters) and optional themes (up to 200).")
            return
        names = self._names()
        self._start_suggestions(lambda: suggest_names(description, themes, names), "Exploring WordNet locally…")

    def _suggested(self, future):
        self._busy(False)
        try:
            count = self._add(future.result())
            self.status.set(f"Added {count} new names. Select candidates yourself or refine the ideas again.")
        except Exception:
            self.status.set("Suggestions unavailable. Check the bundled WordNet file or your selected AI provider.")

    def _config(self, values):
        config = self.app.reasoning_config or self.app.default_intent
        try:
            key = self.app.intent_service.credentials.get(config.provider) if config else None
        except Exception:
            raise ValueError("Could not read the configured text AI key. Open AI settings.") from None
        if not config or not key:
            raise ValueError("Configure your text AI key in AI settings.")
        if any(key in value for value in values):
            raise ValueError("Remove the API key from the naming fields.")
        return config, key

    def refine(self):
        try:
            description = bounded_text(self.description.get(), 500)
            themes = bounded_text(self.themes.get(), 200, empty=True)
            feedback = bounded_text(self.feedback.get(), 300, empty=True)
            names = self._names()
            config, key = self._config((description, themes, feedback, *names))
        except ValueError as error:
            self.status.set(str(error))
            return
        if not messagebox.askyesno("Refine with AI", f"Send the application description, themes, refinement preferences and visible candidate names to {config.provider} ({config.model}) for one optional AI request? Charges may apply.", parent=self.window, default="no"):
            return

        def work():
            from iconevolver.providers.reasoning import create_chat
            return refine_names(description, themes, names, feedback, create_chat(config, key, max_tokens=1536, low_latency=True))

        self._start_suggestions(work, "Refining candidate names with AI…")

    def check_selected(self):
        selected = tuple(self.tree.selection())
        if not 1 <= len(selected) <= MAX_BATCH:
            self.status.set(f"Select one to {MAX_BATCH} candidates to check.")
            return
        try:
            description = bounded_text(self.description.get(), 500)
            candidates = tuple((iid, Candidate(self.suggestions[iid].name, description)) for iid in selected)
            config, key = self._config((description, *(candidate.name for _, candidate in candidates)))
        except ValueError as error:
            self.status.set(str(error))
            return
        if not messagebox.askyesno("Check selected candidates", f"Run up to {len(candidates)} AI assessments using {config.provider} ({config.model}) for the selected names and application description? Charges may apply. Favorable assessments trigger public repository and domain checks. Other names remain unchecked. Changing the application description clears previous check results.", parent=self.window, default="no"):
            return
        if description != self.checked_description:
            self.results.clear()
            self.checked_description = description
            self._rank()
        self._busy(True)
        self._check_next(candidates, config, key)

    def _check_next(self, pending, config, key):
        if not pending or self.cancel.is_set():
            self._busy(False)
            self.status.set("Selected checks complete. Rank compares preliminary results and observed source evidence; open each candidate for details.")
            return
        iid, candidate = pending[0]
        self.status.set(f"Checking {candidate.name}… ({len(pending)} remaining)")

        def work():
            from iconevolver.providers.reasoning import create_chat
            return check_candidate(candidate, create_chat(config, key, max_tokens=1024, low_latency=True))

        def finish(future):
            from iconevolver.services.naming_shortlist import CandidateResearch
            try:
                self.results[iid] = future.result()
            except Exception:
                self.results[iid] = CandidateResearch(candidate, None, error="AI provider unavailable.")
            self._rank()
            self.show_details()
            self._check_next(pending[1:], config, key)

        self._poll(self.app.executor.submit(work), finish)

    def _rank(self):
        ordered = sorted(self.results, key=lambda iid: (self.results[iid].rank_key, self.suggestions[iid].name.casefold()))
        ranked = [iid for iid in ordered if self.results[iid].rank_key[0] == 0]
        ranks = {}
        for position, iid in enumerate(ranked, 1):
            ranks.setdefault(self.results[iid].rank_key, position)
        for iid, item in self.suggestions.items():
            result = self.results.get(iid)
            rank, status, match, unknown, tag = "", "Unchecked", "–", "–", ""
            if result:
                if result.screening:
                    category = result.screening.category.capitalize()
                    status = f"Pass · {category}" if result.screening.proceed else f"Review · {category}"
                    tag = "pass" if result.screening.proceed else "review"
                if result.observations:
                    match, unknown = result.counts
                if result.error:
                    status = (status + " · incomplete") if result.screening else "Assessment unavailable"
                    tag = "review"
                if iid in ranked:
                    rank = ranks[result.rank_key]
            self.tree.item(iid, values=(rank, item.name, item.origin, status, match, unknown), tags=(tag,) if tag else ())
        for index, iid in enumerate(ordered):
            self.tree.move(iid, "", index)

    def _link(self, label, url):
        self.link_count += 1
        tag = f"link-{self.link_count}"
        self.details.tag_configure(tag, underline=True, foreground="#116f77")
        self.details.tag_bind(tag, "<Button-1>", lambda _, url=url: webbrowser.open(url))
        self.details.insert("end", label + "\n", tag)

    def show_details(self, _event=None):
        self.details.configure(state="normal")
        self.details.delete("1.0", "end")
        selected = self.tree.selection()
        if len(selected) == 1:
            iid = selected[0]
            item = self.suggestions[iid]
            self.details.insert("end", item.name + "\n", "heading")
            self.details.insert("end", item.basis + "\n")
            result = self.results.get(iid)
            if result:
                self.details.insert("end", f"Assessed for: {result.candidate.goods}\n")
                if result.screening:
                    self.details.insert("end", f"Preliminary {'PASS' if result.screening.proceed else 'REVIEW'} · {result.screening.category.capitalize()}\n", "pass" if result.screening.proceed else "review")
                    self.details.insert("end", result.screening.explanation + "\n")
                    for number, (url, _) in enumerate(GUIDELINES, 1):
                        self._link(f"[{number}] USPTO guidance ↗", url)
                if result.error:
                    self.details.insert("end", result.error + "\n", "review")
                for observation in result.observations:
                    self.details.insert("end", f"{observation.source} · {observation.query} — {observation.status}\n", "pass" if observation.status in NO_HITS else "review")
                    self.details.insert("end", f"{observation.detail}\nChecked {observation.observed_at}\n")
                    self._link("Open source evidence ↗", observation.url)
                self._link("Search official federal trademark records ↗", OFFICIAL_SEARCH)
        else:
            self.details.insert("end", "Select a single candidate to inspect its naming rationale and check evidence. Use Ctrl/Shift for a research batch.")
        self.details.configure(state="disabled")


class VisualTreatmentWindow:
    """Choose an illustrated concept using only local, editable search terms."""

    def __init__(self, shortlist, name, options):
        self.shortlist = shortlist
        self.window = window = tk.Toplevel(shortlist.window)
        window.title("IconEvolver — Pick a visual treatment")
        window.transient(shortlist.window)
        frame = ttk.Frame(window, padding=18)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(0, weight=1)
        ttk.Label(frame, text=f"Visual ideas for {name}", font=("Segoe UI", 16, "bold"),
                  wraplength=630).grid(row=0, column=0, sticky="w")
        ttk.Label(frame, text="Choose a direction or write your own. These ideas are local. No search or trademark check runs here.",
                  wraplength=620).grid(row=1, column=0, sticky="w", pady=(4, 12))
        self.choice = tk.IntVar(window, value=0)
        self.queries = [idea.keywords for idea in options] + [""]
        self.previous = 0
        self.radios = []
        for index, idea in enumerate(options):
            radio = ttk.Radiobutton(frame, text=f"{idea.title}   ·   {idea.keywords}", value=index,
                                    variable=self.choice, command=self.choose)
            radio.grid(row=2 + index * 2, column=0, sticky="w")
            self.radios.append(radio)
            ttk.Label(frame, text=idea.meaning, wraplength=575).grid(
                row=3 + index * 2, column=0, sticky="w", padx=25, pady=(0, 10))
        row = 2 + len(options) * 2
        custom = ttk.Radiobutton(frame, text="I have my own idea", value=len(options),
                                 variable=self.choice, command=self.choose)
        custom.grid(row=row, column=0, sticky="w", pady=(0, 10))
        self.radios.append(custom)
        ttk.Label(frame, text="Editable image search keywords", font=("Segoe UI", 11, "bold")).grid(
            row=row + 1, column=0, sticky="w")
        keywords_row = ttk.Frame(frame)
        keywords_row.grid(row=row + 2, column=0, sticky="ew", pady=5)
        self.keywords = ttk.Entry(keywords_row, font=("Segoe UI", 12), width=36)
        self.keywords.pack(side="left", fill="x", expand=True)
        self.keywords.insert(0, self.queries[0])
        ttk.Label(keywords_row, text="Style").pack(side="left", padx=8)
        self.style = ttk.Combobox(keywords_row, state="readonly", width=14,
                                  values=("Any style", "Line art", "Watercolor", "Sketch", "Pixel art", "Cartoon"))
        self.style.current(0)
        self.style.pack(side="left")
        self.notice = tk.StringVar(window, value="Only the keywords and selected style will fill the image field. Review them before searching public catalogs.")
        ttk.Label(frame, textvariable=self.notice, wraplength=615).grid(row=row + 3, column=0, sticky="w", pady=(2, 10))
        actions = ttk.Frame(frame)
        actions.grid(row=row + 4, column=0, sticky="ew")
        ttk.Button(actions, text="Back to shortlist", command=window.destroy).pack(side="left")
        self.apply_button = ttk.Button(actions, text="Use these keywords", style="Accent.TButton", command=self.apply)
        self.apply_button.pack(side="right")
        window.bind("<Escape>", lambda _: window.destroy())
        window.grab_set()

    def choose(self):
        self.queries[self.previous] = self.keywords.get()
        self.previous = self.choice.get()
        self.keywords.delete(0, "end")
        self.keywords.insert(0, self.queries[self.previous])
        self.keywords.focus_set()

    def apply(self):
        try:
            query = bounded_text(self.keywords.get(), 200)
            if self.style.current() > 0:
                style = self.style.get().lower()
                if not query.casefold().endswith(" " + style) and query.casefold() != style:
                    query = bounded_text(f"{query} {style}", 200)
        except ValueError:
            self.notice.set("Enter 1 to 200 characters of image keywords, including the style.")
            return
        if not self.shortlist.stage_query(query):
            self.notice.set("Finish the current search or edit before returning to image discovery.")
            return
        self.window.destroy()
        self.shortlist.app.query_entry.focus_set()
