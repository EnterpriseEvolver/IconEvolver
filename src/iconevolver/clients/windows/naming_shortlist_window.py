"""Desktop name exploration with explicit candidate selection and evidence review."""

from datetime import datetime, timezone
from pathlib import Path
import re
import threading
from tkinter import filedialog

from iconevolver.clients.windows.activity import Activity
import tkinter as tk
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText
import webbrowser

from iconevolver.domain.intent import bounded_text
from iconevolver.services.visual_treatments import visual_treatments
from iconevolver.services.name_research import Candidate, GUIDELINES, LOOKUP_NOTICE, MATCHES, NO_HITS, OFFICIAL_SEARCH
from iconevolver.services.naming_projects import Check, NamingProject, ProjectRow, load_project, project_folder, save_project
from iconevolver.services.naming_shortlist import (
    MAX_BATCH, MAX_SHORTLIST, WORDNET_SOURCE, Suggestion, check_candidate, refine_names, suggest_names, suggest_preferences,
)


class NamingShortlistWindow:
    def __init__(self, app, parent, description="", initial_name=""):
        self.app = app
        self.window = window = tk.Toplevel(parent)
        self.activity = Activity(window)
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
        self.favorites = set()
        self.sort_column = None
        self.descending = False
        self.results = {}
        self.checks = {}
        self.project_path = None
        self.save_offered = False
        self.loading = False
        self.fields = []
        self.current_brief = description.strip()
        self.save_timer = None
        self.hidden_windows = []
        self.link_count = 0
        frame = ttk.Frame(window, padding=14)
        frame.pack(fill="both", expand=True)
        self.step = 1
        self.working = False
        self.batch_total = 0
        self.layout = []
        nav = ttk.Frame(frame)
        nav.pack(fill="x", pady=(0, 6))
        self.steps = []
        for number, title in enumerate(("Describe", "Shortlist", "Research"), 1):
            button = ttk.Button(nav, text=f"{number}. {title}", command=lambda n=number: self._go(n))
            button.pack(side="left", padx=(0, 5))
            self.steps.append(button)
        self.mode_button = ttk.Button(nav, text="Show all controls", command=lambda: self._go(0 if self.step else self.last_step))
        self.mode_button.pack(side="right")
        self.open_button = ttk.Button(nav, text="Open project…", command=self.open_project)
        self.open_button.pack(side="left", padx=(8, 4))
        self.save_button = ttk.Button(nav, text="Save project…", command=self.save_as)
        self.save_button.pack(side="left")
        self.last_step = 1

        def section(title):
            heading = ttk.Label(frame, text=title, foreground="#126d76", font=("Segoe UI", 13, "bold"))
            heading.pack(anchor="w", pady=(5, 3))
            return heading

        first = section("1. Describe your app")
        fields = ttk.Frame(frame)
        fields.pack(fill="x")
        fields.columnconfigure(1, weight=1)
        self.description = self._field(fields, 0, "What does the application do?", description)
        self.themes = self._field(fields, 1, "Naming themes (optional)", "")
        intro = ttk.Frame(frame)
        intro.pack(fill="x", pady=12)
        ttk.Label(intro, text="Start with what your app does, who uses it and what they gain.",
                  font=("Segoe UI", 12, "bold")).pack(anchor="w")
        ttk.Label(intro, text="For example, students earn time to play after finishing their schoolwork.",
                  wraplength=700).pack(anchor="w", pady=(3, 16))
        self.round_button = ttk.Button(intro, text="Start an AI round…", style="Accent.TButton",
                                       command=lambda: self.draft_preferences(guided=True))
        self.round_button.pack(anchor="w")
        ttk.Label(intro, text="Review a draft, then generate names. Up to two paid requests per round.",
                  wraplength=700).pack(anchor="w", pady=(4, 18))
        self.local_start = ttk.Button(intro, text="Suggest names for free", command=self.generate)
        self.local_start.pack(anchor="w")
        ttk.Label(intro, text="Use the WordNet dictionary on this computer.", wraplength=700).pack(anchor="w", pady=(3, 16))
        ttk.Button(intro, text="Enter my own names →", command=lambda: self._go(2)).pack(anchor="w")
        second = section("2. Build your shortlist")
        actions = ttk.Frame(frame)
        actions.pack(fill="x", pady=(0, 5))
        self.generate_button = ttk.Button(actions, text="Suggest names (free, local)", command=self.generate)
        self.generate_button.pack(side="left")
        ttk.Button(actions, text="WordNet source ↗", command=lambda: webbrowser.open(WORDNET_SOURCE)).pack(side="right")
        add_row = ttk.Frame(frame)
        add_row.pack(fill="x")
        ttk.Label(add_row, text="Add your own name").pack(side="left")
        self.manual = ttk.Entry(add_row)
        self.manual.pack(side="left", fill="x", expand=True, padx=6)
        self.add_button = ttk.Button(add_row, text="Add", command=self.add_manual)
        self.add_button.pack(side="left")
        self.manual.bind("<Return>", lambda _: self.add_manual() if self.add_button.instate(["!disabled"]) else None)
        preferences = ttk.Frame(frame)
        preferences.pack(fill="x", pady=(4, 0))
        preferences.columnconfigure(1, weight=1)
        self.feedback = self._field(preferences, 0, "Naming preferences (optional)", "")
        self.preferences_button = ttk.Button(preferences, text="Suggest preferences with AI…", command=self.draft_preferences)
        self.preferences_button.grid(row=0, column=2, padx=(6, 0))
        self.refine_button = ttk.Button(preferences, text="Enrich with AI…", command=self.refine)
        self.refine_button.grid(row=0, column=3, padx=(5, 0))
        self.favorite_hint = tk.StringVar()
        self._update_hint()
        hint = ttk.Label(frame, textvariable=self.favorite_hint, wraplength=920)
        hint.pack(anchor="w", pady=(1, 5))
        rounds = ttk.Frame(frame)
        rounds.pack(fill="x", pady=(0, 5))
        self.repeat_button = ttk.Button(rounds, text="Another AI round…", command=lambda: self.draft_preferences(guided=True))
        self.repeat_button.pack(side="left")
        self.next_button = ttk.Button(rounds, text="Choose names to check →", style="Accent.TButton", command=lambda: self._go(3))
        self.next_button.pack(side="right")
        table = ttk.Frame(frame)
        table.pack(fill="both", expand=True)
        style = ttk.Style(window)
        style.configure("Naming.Treeview", rowheight=26, font=("Segoe UI", 10), background="white")
        style.map("Naming.Treeview", background=[("selected", "#dbeafe")], foreground=[])
        self.tree = ttk.Treeview(table, columns=("rank", "name", "origin", "status", "matches", "unknown", "favorite", "checked"),
                                displaycolumns=("favorite", "rank", "name", "origin", "status", "matches", "unknown", "checked"),
                                show="headings", selectmode="extended", height=3, style="Naming.Treeview")
        self.headings = {}
        self.column_widths = {}
        for column, label, width in (("rank", "Rank", 60), ("name", "Candidate", 145), ("origin", "Origin", 104),
                                     ("status", "Preliminary assessment", 200), ("matches", "Matches", 88), ("unknown", "Unknown", 88),
                                     ("favorite", "Favorite", 84), ("checked", "Last checked", 178)):
            self.column_widths[column] = width
            self.headings[column] = label
            self.tree.heading(column, text=label, command=lambda col=column: self._sort_by(col))
            stretch = column in {"name", "status"}
            self.tree.column(column, width=width, minwidth=width - 35 if stretch else width, stretch=stretch)
        self.tree.column("favorite", anchor="center")
        self.tree.bind("<Button-1>", self._favorite_click)
        self.tree.bind("<Control-space>", lambda _: self._toggle_favorite(self.tree.focus()))
        scroll = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        self.match_labels = {}
        def update_scroll(first, last):
            scroll.set(first, last)
            self._refresh_matches()

        self.tree.configure(yscrollcommand=update_scroll)
        horizontal = ttk.Scrollbar(table, orient="horizontal", command=self.tree.xview)
        def pan(first, last):
            horizontal.set(first, last)
            if float(first) > 0 or float(last) < 1:
                horizontal.pack(side="bottom", fill="x", before=self.tree)
            else:
                horizontal.pack_forget()
            self._refresh_matches()
        self.tree.configure(xscrollcommand=pan)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.tag_configure("pass", foreground="#166534", font=("Segoe UI", 10, "bold"))
        self.tree.tag_configure("review", foreground="#9a4910", font=("Segoe UI", 10, "bold"))
        self.tree.bind("<Configure>", self._refresh_matches)
        third = section("3. Explore a name")
        selection = ttk.Frame(frame)
        selection.pack(fill="x")
        self.visual_button = ttk.Button(selection, text="Pick a visual treatment…", command=self.open_visuals)
        self.visual_button.pack(side="left")
        self.check_button = ttk.Button(selection, text="Check selected names…", style="Accent.TButton", command=self.check_selected)
        self.check_button.pack(side="left", padx=6)
        self.store_button = ttk.Button(selection, text="Search app stores…", command=self.open_stores)
        self.store_button.pack(side="left")
        self.remove_button = ttk.Button(selection, text="Remove selected", command=self.remove_selected)
        self.remove_button.pack(side="right")
        disclosure = ttk.Label(frame, wraplength=930, text=(
            "WordNet runs locally. Checking names sends them and your app description to your AI provider. "
            + LOOKUP_NOTICE))
        disclosure.pack(fill="x", pady=(4, 0))
        selection_help = ttk.Label(frame, wraplength=730)
        self.selection_help = selection_help
        selection_help.pack(anchor="w", pady=(4, 0))
        self.research_hint = tk.StringVar()
        research = ttk.Frame(frame)
        research.pack(fill="x", pady=4)
        ttk.Button(research, text="← Back to favorites", command=lambda: self._go(2)).pack(side="left")
        ttk.Label(research, textvariable=self.research_hint).pack(side="left", padx=8)
        self.status = tk.StringVar(value="WordNet suggestions stay on this computer. No check has run.")
        ttk.Label(frame, textvariable=self.status, wraplength=960, font=("Segoe UI", 10)).pack(anchor="w", pady=5)
        self.details = ScrolledText(frame, wrap="word", height=4, font=("Segoe UI", 11), state="disabled", padx=8, pady=5)
        self.details.pack(fill="both", expand=True)
        self.details.tag_configure("pass", foreground="#166534", font=("Segoe UI", 11, "bold"))
        self.details.tag_configure("review", foreground="#9a4910", font=("Segoe UI", 11, "bold"))
        self.details.tag_configure("match", foreground="#b91c1c", font=("Segoe UI", 11, "bold"))
        self.details.tag_configure("heading", font=("Segoe UI", 13, "bold"))
        legend = ttk.Label(frame, text="Green indicates a preliminary pass or no hits. Investigate red matches. Federal clearance requires separate review.", wraplength=960, font=("Segoe UI", 10))
        legend.pack(anchor="w", pady=(5, 0))
        # Keep the same controls, text and evidence when switching steps or using the full view.
        pages = {
            first: (0, 1), fields: (0, 1), intro: (1,),
            second: (0, 2), actions: (0, 2), add_row: (0, 2), preferences: (0, 2),
            hint: (0, 2), rounds: (2,), table: (0, 2, 3),
            third: (0, 3), selection: (0, 3), disclosure: (0, 3), selection_help: (0,), research: (3,),
            self.details.frame: (0, 2, 3), legend: (0, 3),
        }
        for widget in frame.pack_slaves():
            if widget is nav:
                continue
            options = widget.pack_info()
            options.pop("in")
            self.layout.append((widget, options, pages.get(widget, (0, 1, 2, 3))))
        self.tree.bind("<<TreeviewSelect>>", self._selection_changed)
        self._go(1)
        if initial_name.strip():
            try:
                self._add([Suggestion(bounded_text(initial_name, 120), "Entered by you", "Your name")])
            except ValueError:
                self.status.set("Enter a shorter proposed name (up to 120 characters) to add it to the shortlist.")

    def _go(self, step):
        if self.working:
            return
        if step == 3 and not self.suggestions:
            self._go(2)
            self.status.set("Add a name in step 2 before starting research.")
            return
        if step == 3 and self.step != 3:
            # Carry a manageable favorite list into research. Never silently take
            # the first five when the user has marked more than a batch.
            self.tree.selection_set(self._favorite_rows() if len(self.favorites) <= MAX_BATCH else ())
        self.step = step
        if step:
            self.last_step = step
        self.mode_button.configure(text="Show all controls" if step else "Guided mode")
        for index, button in enumerate(self.steps, 1):
            button.configure(style="Accent.TButton" if step == index else "TButton")
        for widget, _, _ in self.layout:
            widget.pack_forget()
        for widget, options, pages in self.layout:
            if step in pages:
                widget.pack(**options)
        columns = ("favorite", "rank", "name", "origin", "status", "matches", "unknown", "checked")
        if step == 2:
            columns = ("favorite", "name", "origin")
        elif step == 3:
            columns = ("favorite", "rank", "name", "status", "matches", "unknown", "checked")
        # Tk retains expanded widths when columns return after the shortlist.
        for column, width in self.column_widths.items():
            self.tree.column(column, width=width)
        self.tree.configure(displaycolumns=columns)
        self.tree.heading("favorite", text="Check" if step == 3 else "Favorite",
                          command=self._selection_changed if step == 3 else lambda: self._sort_by("favorite"))
        if step != 3:
            for iid in self.suggestions:
                self.tree.set(iid, "favorite", "☑" if iid in self.favorites else "☐")
        self._update_hint()
        self._selection_changed()
        if step == 1:
            self.status.set("Describe your app to begin. You can edit your brief between rounds.")
            self.description.focus_set()
        elif step == 2:
            self.status.set("Add a name or check favorites, then try another round or choose names for research.")
            self.manual.focus_set()
        elif step == 3:
            self.status.set(f"Review up to {MAX_BATCH} checked names, then click Check selected names. Click one row for details or artwork.")
            self.tree.focus_set()

    def _favorite_rows(self):
        return tuple(iid for iid in self.tree.get_children() if iid in self.favorites)

    def _research_rows(self):
        if self.step == 0 and self.favorites:
            return self._favorite_rows()
        return self.tree.selection()

    def _update_check_action(self):
        count = len(self._research_rows())
        use_favorites = self.step == 0 and bool(self.favorites)
        label = "Check favorites" if use_favorites else "Check selected names"
        if any(iid in self.checks for iid in self._research_rows()):
            label = "Recheck favorites" if use_favorites else "Recheck selected names"
        self.check_button.configure(text=f"{label} ({count})…" if count else f"{label}…")
        if self.step == 0:
            if use_favorites:
                hint = (f"{count} favorites checked. Choose Research to pick up to {MAX_BATCH} for this batch."
                        if count > MAX_BATCH else "Research uses checked favorites. Highlight a row for artwork or removal.")
            else:
                hint = f"Check Favorite or highlight up to {MAX_BATCH} rows for research. Highlight one row for artwork."
            self.selection_help.configure(text=hint)

    def _selection_changed(self, event=None):
        self._update_check_action()
        if self.step == 3:
            selected = set(self.tree.selection())
            if len(selected) > MAX_BATCH:
                self.tree.selection_set(self.tree.selection()[:MAX_BATCH])
                self.status.set(f"Only {MAX_BATCH} names fit in one research batch. Review your choices before checking.")
                return
            for iid in self.suggestions:
                self.tree.set(iid, "favorite", "☑" if iid in selected else "☐")
            repeat = sum(iid in self.checks for iid in selected)
            hint = f"{len(selected)} of {MAX_BATCH} selected"
            if repeat:
                hint += f" · {repeat} already checked. Read below for free."
            self.research_hint.set(hint)
        self.show_details()

    def _field(self, frame, row, label, value):
        ttk.Label(frame, text=label, font=("Segoe UI", 11)).grid(row=row, column=0, sticky="w", padx=(0, 8), pady=3)
        variable = tk.StringVar(value=value)
        self.fields.append(variable)
        variable.trace_add("write", lambda *_: self._field_changed(variable))
        entry = ttk.Entry(frame, font=("Segoe UI", 11), textvariable=variable)
        entry.grid(row=row, column=1, sticky="ew", pady=3)
        return entry

    def _field_changed(self, variable):
        # Pasting a paragraph into a single-line Tk entry can leave invisible
        # line breaks. Keep the displayed brief, saved project and checks aligned.
        raw = variable.get()
        if any(c in raw for c in "\r\n\t"):
            variable.set(re.sub(r"[ \t\r\n]+", " ", raw).strip(" "))
        if self.loading:
            return
        if self.checks and self.fields[0].get().strip() != self.current_brief:
            self._rank()
            self.show_details()
        if self.project_path:
            if self.save_timer:
                self.window.after_cancel(self.save_timer)
            self.save_timer = self.window.after(450, self._autosave)

    def _project(self):
        rows = tuple(ProjectRow(item, iid in self.favorites, tuple(self.checks.get(iid, ())))
                     for iid, item in self.suggestions.items())
        return NamingProject(*(field.get() for field in self.fields), rows)

    def _autosave(self):
        if self.save_timer:
            self.window.after_cancel(self.save_timer)
            self.save_timer = None
        if self.loading or not self.project_path:
            return True
        try:
            save_project(self.project_path, self._project())
            return True
        except (ValueError, OSError):
            self.project_path = None
            if self.window.winfo_exists():
                self.save_button.configure(text="Retry save…")
                self.window.title("IconEvolver — Unsaved naming project")
            messagebox.showwarning("Autosave stopped", "Your changes are in memory. Check field lengths and folder access, then save again. The last saved copy is intact.")
            return False

    def _use_file(self, path):
        self.project_path = Path(path)
        self.save_offered = True
        self.save_button.configure(text="Save as…")
        self.window.title(f"IconEvolver — {self.project_path.stem} · Autosave on")

    def save_as(self):
        try:
            folder = project_folder()
            folder.mkdir(parents=True, exist_ok=True)
        except OSError:
            folder = Path.home()
        path = filedialog.asksaveasfilename(parent=self.window, title="Save and autosave naming project on this PC",
                                            initialdir=folder, defaultextension=".json",
                                            filetypes=[("Naming projects", "*.json")])
        if not path:
            return
        self._use_file(path)
        if self._autosave():
            self.status.set(f"Autosaving names, favorites and evidence to {self.project_path.name}.")

    def open_project(self):
        try:
            folder = project_folder()
            path = filedialog.askopenfilename(parent=self.window, title="Open naming project for autosave (offline)",
                                              initialdir=folder if folder.is_dir() else Path.home(),
                                              filetypes=[("Naming projects", "*.json")])
            if path:
                self._load_project(Path(path))
        except (ValueError, OSError):
            messagebox.showerror("Cannot open project", "Choose a valid IconEvolver naming project. Your current shortlist is intact.", parent=self.window)

    def _load_project(self, path):
        if self.working or (self.save_timer and not self._autosave()):
            return
        project = load_project(path)
        if not self.project_path and (self.suggestions or any(f.get() for f in self.fields)):
            if not messagebox.askyesno("Replace unsaved shortlist?", "Opening this project replaces the current unsaved shortlist. Continue?", parent=self.window, default="no"):
                return
        self.loading = True
        try:
            self.tree.delete(*self.tree.get_children())
            self.suggestions.clear()
            self.favorites.clear()
            self.results.clear()
            self.checks.clear()
            self.manual.delete(0, "end")
            for field, value in zip(self.fields, (project.description, project.themes, project.preferences)):
                field.set(value)
            self._add([row.suggestion for row in project.rows])
            for iid, row in zip(self.suggestions, project.rows):
                if row.favorite:
                    self.favorites.add(iid)
                if row.checks:
                    self.checks[iid] = list(row.checks)
                    self.results[iid] = row.displayed.result
            self.sort_column = None
            self.descending = False
            for column, heading in self.headings.items():
                self.tree.heading(column, text=heading)
            self._use_file(path)
            self._go(3 if self.results else 2 if self.suggestions else 1)
            self._rank()
            first_checked = next((iid for iid in self.tree.get_children() if iid in self.results), None)
            if first_checked:
                self.tree.selection_set(first_checked)
                self.tree.see(first_checked)
            self._selection_changed()
            self.status.set(f"Opened {path.name} offline. Click a row to review saved evidence for free. Rechecking may cost money.")
        finally:
            self.loading = False

    def _destroyed(self, event):
        if event.widget == self.window:
            if self.save_timer:
                self._autosave()
            self.cancel.set()
            if self.app.brand_shortlist is self:
                self.app.brand_shortlist = None
                if not self.app.closed:
                    self.app.brand_button.configure(text="Name my app & find a logo…")

    def _busy(self, busy):
        self.working = busy
        self.activity.set(busy)
        for button in (*self.steps, self.open_button, self.save_button, self.mode_button, self.round_button, self.repeat_button, self.local_start, self.next_button):
            button.configure(state="disabled" if busy else "normal")
        for widget in (self.generate_button, self.preferences_button, self.refine_button, self.check_button, self.add_button, self.visual_button,
                       self.remove_button, self.store_button, self.description, self.themes, self.feedback, self.manual):
            widget.configure(state="disabled" if busy else "normal")

    def open_stores(self):
        from iconevolver.clients.windows.store_research_window import open_stores
        selected = self.tree.selection()
        if len(selected) != 1:
            self.status.set("Highlight one name to search app stores.")
            return
        return open_stores(self, self.suggestions[selected[0]].name)

    def open_visuals(self):
        selected = self.tree.selection()
        if len(selected) != 1:
            self.status.set("Click one row for visual ideas. Return to favorites to add a name of your own.")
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
            iid = self.tree.insert("", "end", values=("", item.name, item.origin, "Unchecked", "–", "–", "☐", "–"))
            self.suggestions[iid] = item
            existing.add(item.name.casefold())
            added += 1
        if added and self.step == 1 and not self.loading:
            self._go(2)
        if added and self.sort_column and not self.loading:
            self._order_rows()
        if added:
            self._autosave()
        return added

    def add_manual(self):
        try:
            name = bounded_text(self.manual.get(), 120)
        except ValueError:
            self.status.set("Enter a candidate name (up to 120 characters).")
            return
        if self._add([Suggestion(name, "Entered by you", "Your name")]):
            self.manual.delete(0, "end")
            self.status.set("Name added. Check Favorite to guide the next round or go to Research.")
        else:
            self.status.set("Name already exists or the shortlist is full.")

    def remove_selected(self):
        if self.working:
            return
        if self.project_path and any(iid in self.checks for iid in self.tree.selection()):
            if not messagebox.askyesno("Remove saved evidence?", "Removing these names also removes their saved checks from this project. Continue?",
                                       parent=self.window, default="no"):
                return
        for iid in list(self.tree.selection()):
            self.favorites.discard(iid)
            self.tree.delete(iid)
            self.suggestions.pop(iid, None)
            self.results.pop(iid, None)
            self.checks.pop(iid, None)
        self._autosave()
        self._update_hint()
        self._rank()
        self._update_check_action()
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

    def _start_suggestions(self, function, message, source="WordNet"):
        self._busy(True)
        self.status.set(message)
        self.activity.set(True, "Waiting for AI names…" if source != "WordNet" else "Finding local names…")
        self._poll(self.app.executor.submit(function), lambda future: self._suggested(future, source))

    def generate(self):
        values = []
        for field, label, limit, optional in (
            (self.description, "App description", 500, False),
            (self.themes, "Naming themes", 200, True),
        ):
            value = field.get()
            try:
                values.append(bounded_text(value, limit, empty=optional))
            except ValueError:
                if not value.strip() and not optional:
                    self.status.set("Describe what your app does before requesting free suggestions.")
                elif len(value) > limit:
                    self.status.set(f"{label} has {len(value)} characters. Shorten it to {limit} or fewer.")
                    field.selection_range(limit, "end")
                    field.xview(limit)
                else:
                    self.status.set(f"{label} contains an unsupported character. Try retyping it as plain text.")
                field.focus_set()
                return
        description, themes = values
        names = self._names()
        self._start_suggestions(lambda: suggest_names(description, themes, names), "Exploring WordNet locally…")

    def _suggested(self, future, source="WordNet"):
        self._busy(False)
        try:
            before = set(self.tree.get_children())
            count = self._add(future.result())
            added = [iid for iid in self.tree.get_children() if iid not in before]
            if added and source != "WordNet":
                self.tree.see(added[0])
            if count:
                self.status.set(f"{source} completed. Added {count} new names. Select candidates to explore or check.")
            else:
                self.status.set(f"{source} completed, but added no new names. Returned ideas may already be listed or excluded by the naming filters. Try different refinement preferences.")
        except ValueError:
            self.status.set(f"{source} did not return a usable naming response. No names added. Try again or choose another text model in AI settings.")
        except Exception:
            self.status.set(f"{source} failed. No names added. Check the configured model, key, quota and connection." if source != "WordNet"
                            else "WordNet suggestions unavailable. Check the bundled WordNet file.")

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

    def _favorite_names(self):
        return tuple(item.name for iid, item in self.suggestions.items() if iid in self.favorites)

    def draft_preferences(self, *, guided=False):
        if guided and len(self.suggestions) >= MAX_SHORTLIST:
            self.status.set("Remove names from the full shortlist before starting a new round.")
            return
        favorites = self._favorite_names()
        if not self.description.get().strip():
            if self.step == 2:
                self._go(1)
            self.description.focus_set()
            self.favorite_hint.set("Enter what your app does in step 1, then click Suggest preferences with AI.")
            self.status.set("Enter what your app does before starting a round.")
            return
        try:
            description = bounded_text(self.description.get(), 500)
            themes = bounded_text(self.themes.get(), 200, empty=True)
            feedback = bounded_text(self.feedback.get(), 300, empty=True)
            config, key = self._config((description, themes, feedback, *favorites))
        except ValueError as error:
            self.favorite_hint.set(str(error))
            self.status.set(str(error))
            return
        names = self._names()
        if guided and any(key in name for name in names):
            self.status.set("Remove the API key from the shortlist.")
            return
        preview = "Checked favorites: " + ", ".join(favorites[:5]) if favorites else "Start from the description alone."
        if len(favorites) > 5:
            preview += f" and {len(favorites) - 5} more"
        scope = ("Approve up to two paid requests for this round. First, draft preferences. "
                 "After you edit the draft and choose Generate names, send the reviewed guidance and entire "
                 "shortlist to the same model for new ideas. Cancel the review to stop after one request."
                 if guided else "One request may incur charges. You can edit the draft before requesting new names.")
        if not messagebox.askyesno("Start an AI round" if guided else "Suggest preferences with AI",
                f"Send your description, optional themes, current preferences and any checked favorites to {config.provider} "
                f"({config.model})?\n\n{preview}\n\n{scope}", parent=self.window, default="no"):
            self._update_hint()
            return

        def work():
            from iconevolver.providers.reasoning import create_chat
            chat = create_chat(config, key, max_tokens=1536, low_latency=True)
            return suggest_preferences(description, themes, favorites, feedback, chat)

        def finish(future):
            self._busy(False)
            self._update_hint()
            try:
                draft = future.result()
            except ValueError:
                self.status.set("The AI draft was empty or exceeded the 300-character limit. Your preferences are intact.")
                self.favorite_hint.set(self.status.get())
                return
            except Exception:
                self.status.set("Could not draft preferences. Check your AI settings, quota and connection.")
                self.favorite_hint.set(self.status.get())
                return
            def generate(reviewed):
                self._enrich(description, themes, names, reviewed, favorites, config, key)

            self._review_preferences(draft, generate if guided else None)

        self._busy(True)
        self.activity.set(True, "Waiting for AI preferences…")
        self.status.set(f"Drafting preferences with {config.provider} ({config.model})…")
        self.favorite_hint.set(self.status.get())
        self._poll(self.app.executor.submit(work), finish)

    def _review_preferences(self, draft, generate=None):
        self.status.set("Review the draft. Cancel to keep your current preferences.")
        dialog = tk.Toplevel(self.window)
        dialog.transient(self.window)
        dialog.title("Review naming preferences")
        panel = ttk.Frame(dialog, padding=16)
        panel.pack(fill="both", expand=True)
        if self.feedback.get().strip():
            ttk.Label(panel, text="Current preferences", font=("Segoe UI", 10, "bold")).pack(anchor="w")
            ttk.Label(panel, text=self.feedback.get(), wraplength=540).pack(anchor="w", pady=(2, 10))
        notice = tk.StringVar(value="Edit the AI draft below (up to 300 characters).")
        ttk.Label(panel, textvariable=notice).pack(anchor="w")
        editor = ScrolledText(panel, height=6, width=55, font=("Segoe UI", 11), wrap="word")
        editor.pack(fill="both", expand=True, pady=8)
        editor.insert("1.0", draft)

        def apply():
            try:
                value = bounded_text(" ".join(editor.get("1.0", "end-1c").split()), 300)
            except ValueError:
                notice.set("Enter 1 to 300 characters of naming preferences.")
                return
            self.feedback.delete(0, "end")
            self.feedback.insert(0, value)
            dialog.destroy()
            if generate:
                generate(value)
                return
            self.status.set("Preferences ready. Click Enrich with AI when you want more names.")
            self.feedback.focus_set()

        ttk.Button(panel, text="Generate names" if generate else "Use these preferences", command=apply, style="Accent.TButton").pack(side="right")
        ttk.Button(panel, text="Cancel", command=dialog.destroy).pack(side="left")
        dialog.bind("<Escape>", lambda _: dialog.destroy())
        dialog.update_idletasks()
        dialog.geometry(f"+{max(0, self.window.winfo_rootx() + (self.window.winfo_width() - dialog.winfo_reqwidth()) // 2)}+{max(0, self.window.winfo_rooty() + (self.window.winfo_height() - dialog.winfo_reqheight()) // 2)}")
        dialog.grab_set()
        editor.focus_set()

    def refine(self):
        if len(self.suggestions) >= MAX_SHORTLIST:
            self.status.set("The shortlist is full. Remove some names before enriching with AI.")
            return
        try:
            description = bounded_text(self.description.get(), 500)
            themes = bounded_text(self.themes.get(), 200, empty=True)
            feedback = bounded_text(self.feedback.get(), 300, empty=True)
            names = self._names()
            favorites = self._favorite_names()
            config, key = self._config((description, themes, feedback, *names))
        except ValueError as error:
            self.status.set(str(error))
            return
        guidance = "Favorites to build on: " + ", ".join(favorites) if favorites else "Explore fresh directions from the description and preferences."
        if not messagebox.askyesno("Enrich with AI", f"{guidance}\n\nSend your description, themes, preferences, shortlist and favorite choices to {config.provider} ({config.model})? One request may incur charges. New names will be added to the list.", parent=self.window, default="no"):
            return

        self._enrich(description, themes, names, feedback, favorites, config, key)

    def _enrich(self, description, themes, names, feedback, favorites, config, key):
        if key in feedback:
            self.status.set("Remove the API key from your preferences before sending.")
            return

        def work():
            from iconevolver.providers.reasoning import create_chat
            chat = create_chat(config, key, max_tokens=3072, low_latency=True, naming=True)
            return refine_names(description, themes, names, feedback, chat, favorites=favorites)

        source = f"AI enrichment via {config.provider} ({config.model})"
        self._start_suggestions(work, f"{source}…", source)

    def check_selected(self):
        if self.working:
            return
        selected = self._research_rows()
        if not 1 <= len(selected) <= MAX_BATCH:
            if self.step == 0 and len(self.favorites) > MAX_BATCH:
                self._go(3)
                self.status.set(f"You have {len(self.favorites)} favorites. Choose up to {MAX_BATCH} names for this batch.")
            else:
                self.status.set(f"Select one to {MAX_BATCH} candidates to check.")
                messagebox.showinfo("Choose names to research", self.status.get(), parent=self.window)
            return
        try:
            description = bounded_text(self.description.get(), 500)
            candidates = tuple((iid, Candidate(self.suggestions[iid].name, description)) for iid in selected)
            config, key = self._config((description, *(candidate.name for _, candidate in candidates)))
        except ValueError as error:
            if not self.description.get().strip():
                if self.step == 3:
                    self._go(1)
                self.description.focus_set()
                self.status.set("Describe what your app does before checking names.")
            else:
                self.status.set(str(error))
            messagebox.showinfo("Before checking names", self.status.get(), parent=self.window)
            return
        preview = "\n".join(f"• {candidate.name}" + (" (recheck)" if iid in self.checks else "")
                            for iid, candidate in candidates)
        if not messagebox.askyesno("Check selected candidates",
                f"{preview}\n\nRun up to {len(candidates)} AI assessments using {config.provider} ({config.model}) "
                f"for these names and your application description? Charges may apply.\n\n{LOOKUP_NOTICE}\n\n"
                "Reviewing saved results is free. Rechecks add a dated entry.",
                parent=self.window, default="no"):
            return
        if not self.save_offered:
            self.save_offered = True
            if messagebox.askyesno("Save this project on this PC?",
                    "Automatically save your brief, preferences, names, favorites and dated evidence in a local JSON file? "
                    "Choose No to keep this session in memory. You can use Save project later.",
                    parent=self.window, default="no"):
                try:
                    folder = project_folder()
                except OSError:
                    self.save_offered = False
                    self.status.set("Cannot access the local profile. Choose Save project or continue in memory.")
                    return
                self._use_file(folder / datetime.now().strftime("Shortlist-%Y%m%d-%H%M%S-%f.json"))
                if not self._autosave():
                    return
        self._busy(True)
        self.batch_total = len(candidates)
        self.batch_selection = tuple(selected)
        self._check_next(candidates, config, key)

    def _check_next(self, pending, config, key):
        if not pending or self.cancel.is_set():
            self._busy(False)
            if self.step == 3:
                self.tree.selection_set(self.batch_selection)
                self._selection_changed()
            self.status.set("Checks complete. Click one name to review its evidence. Go back to favorites to try another round.")
            return
        iid, candidate = pending[0]
        progress = f"Checking {self.batch_total - len(pending) + 1} of {self.batch_total}: {candidate.name}…"
        self.activity.set(True, progress)
        self.status.set(progress)

        def work():
            from iconevolver.providers.reasoning import create_chat
            return check_candidate(candidate, create_chat(config, key, max_tokens=1024, low_latency=True))

        def finish(future):
            from iconevolver.services.naming_shortlist import CandidateResearch
            try:
                result = future.result()
            except Exception:
                result = CandidateResearch(candidate, None, error="AI provider unavailable.")
            self._record(iid, Check(datetime.now(timezone.utc).isoformat(timespec="seconds"), result))
            self._selection_changed()
            self._check_next(pending[1:], config, key)

        self._poll(self.app.executor.submit(work), finish)

    def _record(self, iid, check):
        history = self.checks.setdefault(iid, [])
        history.append(check)
        self.results[iid] = ProjectRow(self.suggestions[iid], iid in self.favorites, history).displayed.result
        self._autosave()
        self._rank()

    def _previous_brief(self, result):
        return result.candidate.goods != self.current_brief

    def _rank(self):
        self.current_brief = self.description.get().strip()
        ordered = sorted(self.results, key=lambda iid: (self.results[iid].rank_key, self.suggestions[iid].name.casefold()))
        ranked = [iid for iid in ordered if self.results[iid].rank_key[0] == 0
                  and not self._previous_brief(self.results[iid]) and self.checks[iid][-1].result is self.results[iid]]
        ranks = {}
        for position, iid in enumerate(ranked, 1):
            ranks.setdefault(self.results[iid].rank_key, position)
        for iid, item in self.suggestions.items():
            result = self.results.get(iid)
            rank, status, match, unknown, tag = "", "Unchecked", "–", "–", ""
            date = "–"
            if result:
                latest = self.checks[iid][-1]
                if latest.result is result:
                    date = f"{latest.date} · {latest.outcome}"
                else:
                    prior = next(c for c in reversed(self.checks[iid]) if c.result is result)
                    date = f"{prior.date} · Prior"
                if result.screening:
                    category = result.screening.category.capitalize()
                    status = f"Pass · {category}" if result.screening.proceed else f"Review · {category}"
                    tag = "pass" if result.screening.proceed else "review"
                if result.observations:
                    match, unknown = result.counts
                if result.error:
                    status = (status + " · incomplete") if result.screening else "Assessment unavailable"
                    tag = "review"
                if self._previous_brief(result):
                    status, tag = "Previous description", "review"
                elif latest.result is not result:
                    status, tag = "Recheck failed · prior result", "review"
                if iid in ranked:
                    rank = ranks[result.rank_key]
            checked = self.tree.selection() if self.step == 3 else self.favorites
            self.tree.item(iid, values=(rank, item.name, item.origin, status, match, unknown, "☑" if iid in checked else "☐", date), tags=(tag,) if tag else ())
        self._order_rows()

    def _favorite_click(self, event):
        if self.tree.identify_region(event.x, event.y) == "cell" and self.tree.identify_column(event.x) == "#1":
            return self._toggle_favorite(self.tree.identify_row(event.y))

    def _update_hint(self):
        if self.favorites:
            self.favorite_hint.set("Use your favorites to draft preferences, edit them, then enrich the list. Each AI step is optional and may cost money.")
        else:
            self.favorite_hint.set("Start with your app description alone. Check Favorite later to guide another round. AI requests may cost money.")

    def _toggle_favorite(self, iid):
        if self.working:
            return "break"
        if self.step == 3 and iid in self.suggestions:
            if iid not in self.tree.selection() and len(self.tree.selection()) >= MAX_BATCH:
                self.status.set(f"Choose at most {MAX_BATCH} names. Uncheck one to add another.")
            else:
                self.tree.selection_toggle(iid)
                self._selection_changed()
            return "break"
        if iid in self.suggestions:
            self.favorites.symmetric_difference_update({iid})
            self._autosave()
            self._update_hint()
            self._update_check_action()
            self.tree.set(iid, "favorite", "☑" if iid in self.favorites else "☐")
            if self.sort_column == "favorite":
                self._order_rows()
                self.tree.see(iid)
        return "break"

    def _sort_by(self, column):
        self.descending = not self.descending if self.sort_column == column else column == "favorite"
        self.sort_column = column
        for key, title in self.headings.items():
            arrow = (" ▼" if self.descending else " ▲") if key == column else ""
            self.tree.heading(key, text=title + arrow)
        self._order_rows()

    def _order_rows(self):
        column = self.sort_column
        if column is None:
            def research_order(iid):
                result = self.results.get(iid)
                if not result:
                    return (2,), ""
                if self._previous_brief(result) or self.checks[iid][-1].result is not result:
                    return (1,), self.suggestions[iid].name.casefold()
                return result.rank_key, self.suggestions[iid].name.casefold()
            ordered = sorted(self.suggestions, key=research_order)
        else:
            def sort_value(iid):
                if column == "favorite":
                    return iid in self.favorites
                if column == "checked":
                    return datetime.fromisoformat(self.checks[iid][-1].checked_at)
                value = self.tree.set(iid, column)
                return int(value) if column in {"rank", "matches", "unknown"} else value.casefold()
            known, missing = [], []
            for iid in self.suggestions:
                (missing if self.tree.set(iid, column) in ("", "–") else known).append(iid)
            ordered = sorted(known, key=sort_value, reverse=self.descending) + missing
        self.tree.set_children("", *ordered)
        self._refresh_matches()

    def _refresh_matches(self, _event=None):
        if self.step in (1, 2):
            for label in self.match_labels.values():
                label.destroy()
            self.match_labels.clear()
            return
        # Tk 8.6 tags color entire rows. Keep the real values in the tree and
        # overlay only visible positive counts, forwarding input to the row.
        selected = self.tree.selection()
        visible = set()
        for iid, result in self.results.items():
            count = result.counts[0]
            if not count:
                continue
            bounds = self.tree.bbox(iid, "matches")
            if not bounds:
                continue
            visible.add(iid)
            if iid not in self.match_labels:
                label = tk.Label(self.tree, foreground="#b91c1c", font=("Segoe UI", 10, "bold"),
                                 anchor="w", padx=4, borderwidth=0)
                for sequence in ("<Button-1>", "<B1-Motion>", "<ButtonRelease-1>", "<MouseWheel>"):
                    label.bind(sequence, lambda event, seq=sequence: self._forward_match_event(event, seq))
                self.match_labels[iid] = label
            label = self.match_labels[iid]
            label.configure(text=str(count), background="#dbeafe" if iid in selected else "white")
            x, y, width, height = bounds
            label.place(x=x, y=y, width=width, height=height)
        for iid in self.match_labels.keys() - visible:
            self.match_labels.pop(iid).destroy()

    def _forward_match_event(self, event, sequence):
        options = dict(x=event.widget.winfo_x() + event.x, y=event.widget.winfo_y() + event.y, state=event.state)
        if sequence == "<MouseWheel>":
            options["delta"] = event.delta
        self.tree.event_generate(sequence, **options)

    def _link(self, label, url):
        self.link_count += 1
        tag = f"link-{self.link_count}"
        self.details.tag_configure(tag, underline=True, foreground="#116f77")
        self.details.tag_bind(tag, "<Button-1>", lambda _, url=url: webbrowser.open(url))
        self.details.insert("end", label + "\n", tag)

    def show_details(self, _event=None):
        self._refresh_matches()
        self.details.configure(state="normal")
        self.details.delete("1.0", "end")
        for number in range(1, self.link_count + 1):
            self.details.tag_delete(f"link-{number}")
        self.link_count = 0
        selected = self.tree.selection()
        if len(selected) == 1:
            iid = selected[0]
            item = self.suggestions[iid]
            self.details.insert("end", item.name + "\n", "heading")
            self.details.insert("end", item.basis + "\n")
            from iconevolver.clients.windows.federal_evidence import show_local_records
            show_local_records(self.details, self._link, item.name)
            history = self.checks.get(iid, ())
            if history and self._previous_brief(self.results[iid]):
                self.details.insert("end", "Previous description. Review the original brief below before relying on this evidence.\n", "review")
            for index, check in enumerate(reversed(history)):
                result = check.result
                stamp = datetime.fromisoformat(check.checked_at).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
                heading = "Last checked" if index == 0 else "Earlier check"
                self.details.insert("end", f"{heading} {stamp} · {check.outcome}\n", "heading")
                if check.outcome == "Partial":
                    self.details.insert("end", "Some sources remain unresolved. Review the evidence below.\n", "review")
                if index == 0 and result is not self.results[iid]:
                    self.details.insert("end", "Recheck failed. Earlier evidence is retained below.\n", "review")
                self.details.insert("end", f"Assessed for: {result.candidate.goods}\n")
                if result.screening:
                    self.details.insert("end", f"Preliminary {'PASS' if result.screening.proceed else 'REVIEW'} · {result.screening.category.capitalize()}\n", "pass" if result.screening.proceed else "review")
                    self.details.insert("end", result.screening.explanation + "\n")
                    for number, (url, _) in enumerate(GUIDELINES, 1):
                        self._link(f"[{number}] USPTO guidance ↗", url)
                if result.error:
                    self.details.insert("end", result.error + "\n", "review")
                for observation in result.observations:
                    evidence_tag = "pass" if observation.status in NO_HITS else "review"
                    if observation.status in MATCHES:
                        evidence_tag = "match"
                    self.details.insert("end", f"{observation.source} · {observation.query} — {observation.status}\n", evidence_tag)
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
