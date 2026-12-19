"""Community links are kept outside the advisor's editable selection."""
from queue import Empty, Queue
from threading import Thread
import tkinter as tk
from tkinter import ttk
import webbrowser

from iconevolver.services import community, itch


class CommunityWindow:
    def __init__(self, parent, settings: community.CommunitySettings, query=""):
        win = self.window = tk.Toplevel(parent)
        win.title("IconEvolver Community")
        win.transient(parent)
        win.minsize(680, 475)
        win.bind("<Escape>", lambda _: win.destroy())
        box = ttk.Frame(win, padding=20)
        box.pack(fill="both", expand=True)
        ttk.Label(box, text="IconEvolver Community", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(box, text="Discover AI artwork on itch.io. Search by title, creator or keywords.").pack(anchor="w")
        bar = ttk.Frame(box)
        bar.pack(fill="x", pady=(14, 8))
        self.settings = settings
        self.rows, self.warning = [], "Loading the shared catalog..."
        self.generation, self.fetching = 0, False
        self.events = Queue()
        self.query = tk.StringVar(win, query)
        entry = ttk.Entry(bar, textvariable=self.query, font=("Segoe UI", 12))
        entry.pack(side="left", fill="x", expand=True)
        entry.focus_set()
        entry.select_range(0, "end")
        ttk.Button(bar, text="Show all", command=lambda: self.query.set("")).pack(side="left", padx=(8, 0))
        self.summary = tk.StringVar(win)
        ttk.Label(box, textvariable=self.summary, wraplength=640).pack(anchor="w", pady=(0, 8))
        frame = ttk.Frame(box)
        frame.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(frame, columns=("Title", "Creator", "Listing"), show="headings",
                                 height=6, selectmode="browse")
        for label, width in zip(self.tree["columns"], (300, 180, 130)):
            self.tree.heading(label, text=label, anchor="w")
            self.tree.column(label, width=width)
        scroll = ttk.Scrollbar(frame, command=self.tree.yview)
        scroll.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.inspect)
        self.details = tk.StringVar(win)
        ttk.Label(box, textvariable=self.details, wraplength=640, justify="left").pack(anchor="w", pady=10)
        ttk.Label(box, text="Check the license and ZIP checksum before reuse.", wraplength=640).pack(anchor="w")
        actions = ttk.Frame(box)
        actions.pack(fill="x", pady=(14, 0))
        self.visit = ttk.Button(actions, text="Open on itch.io", style="Accent.TButton", command=self.open_project)
        self.visit.pack(side="left")
        self.refresh_button = ttk.Button(actions, text="Refresh", command=self.refresh)
        self.refresh_button.pack(side="left", padx=8)
        self.license_button = ttk.Button(actions, text="License", command=self.open_license)
        self.license_button.pack(side="left")
        ttk.Button(actions, text="Manage posts", command=lambda: webbrowser.open(self.settings.portal)).pack(side="left", padx=8)
        ttk.Button(actions, text="Close", command=win.destroy).pack(side="right")
        self.query.trace_add("write", self.render)
        self.render()
        win.grab_set()
        self.refresh_timer = None
        self.poll_timer = None
        win.bind("<Destroy>", self.stop)
        self.refresh()

    def refresh(self):
        if self.fetching:
            return
        if self.refresh_timer is not None:
            self.window.after_cancel(self.refresh_timer)
            self.refresh_timer = None
        self.fetching = True
        self.refresh_button.configure(state="disabled")
        self.rows, self.warning = [], "Loading the shared catalog..."
        self.render()

        def work():
            try:
                self.events.put(community.load_shared(self.settings.catalog, self.settings.portal))
            except (OSError, ValueError, RecursionError, itch.ShareError):
                self.events.put(None)

        Thread(target=work, daemon=True).start()
        self.poll_timer = self.window.after(50, self.poll)

    def poll(self):
        self.poll_timer = None
        try:
            result = self.events.get_nowait()
        except Empty:
            self.poll_timer = self.window.after(50, self.poll)
            return
        self.fetching = False
        self.refresh_button.configure(state="normal")
        if result is not None and result[0] >= self.generation:
            self.generation, self.rows = result
            self.warning = ""
        else:
            self.warning = "Could not load a current catalog. Try Refresh."
        self.render()
        self.refresh_timer = self.window.after(60_000, self.refresh)

    def stop(self, event):
        if event.widget is self.window:
            for timer in (self.refresh_timer, self.poll_timer):
                if timer is not None:
                    self.window.after_cancel(timer)

    def render(self, *_):
        self.matches = community.search(self.rows, self.query.get())
        self.tree.delete(*self.tree.get_children())
        for index, (item, origin) in enumerate(self.matches):
            self.tree.insert("", "end", iid=str(index), values=(item.title, item.creator, origin))
        n = len(self.matches)
        count = ("1 listing" if n == 1 else f"{n} listings") if n else "No matches. Try fewer words or Show all."
        self.summary.set(f"{count}   {self.warning}")
        if n:
            self.tree.selection_set("0")
            self.tree.focus("0")
        self.inspect()

    def selected(self):
        selection = self.tree.selection()
        return self.matches[int(selection[0])] if selection else (None, None)

    def inspect(self, *_):
        item, _ = self.selected()
        self.visit.configure(state="normal" if item else "disabled")
        self.license_button.configure(state="normal" if item else "disabled")
        details = f"{item.url}\n{', '.join(item.keywords)}" if item else ""
        if isinstance(item, community.SharedListing):
            details += f"\n{item.filename}\nZIP SHA-256 {item.zip_sha256}"
        self.details.set(details)

    def open_license(self):
        item, _ = self.selected()
        if isinstance(item, community.SharedListing):
            webbrowser.open(f"{self.settings.portal}/license/{item.id}")

    def open_project(self):
        item, _ = self.selected()
        if item and not webbrowser.open(item.url):
            self.summary.set("Could not open the browser. Use the project URL below.")
