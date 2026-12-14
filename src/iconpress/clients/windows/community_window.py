"""Community links are kept outside the advisor's editable selection."""
import tkinter as tk
from tkinter import filedialog, ttk
import webbrowser

from iconpress.clients.windows.itch_setup import SetupGuide

from iconpress.services import community


class CommunityWindow:
    def __init__(self, parent, query=""):
        win = self.window = tk.Toplevel(parent)
        win.title("IconPress Community")
        win.transient(parent)
        win.minsize(680, 475)
        win.bind("<Escape>", lambda _: win.destroy())
        box = ttk.Frame(win, padding=20)
        box.pack(fill="both", expand=True)
        ttk.Label(box, text="IconPress Community", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(box, text="Discover AI artwork on itch.io. Search by title, creator or keywords.").pack(anchor="w")
        bar = ttk.Frame(box)
        bar.pack(fill="x", pady=(14, 8))
        self.rows, self.warning = community.load()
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
        ttk.Label(box, text="CC0 is creator-declared. Check the project and rights before reuse. "
                  "Local listings may be private or unpublished.", wraplength=640).pack(anchor="w")
        actions = ttk.Frame(box)
        actions.pack(fill="x", pady=(14, 0))
        self.visit = ttk.Button(actions, text="Open on itch.io", style="Accent.TButton", command=self.open_project)
        self.visit.pack(side="left")
        self.export = ttk.Button(actions, text="Save listing for review...", command=self.save)
        self.export.pack(side="left", padx=8)
        self.setup = ttk.Button(actions, text="Set up itch.io", command=lambda: SetupGuide(win))
        self.setup.pack(side="left")
        ttk.Button(actions, text="Close", command=win.destroy).pack(side="right")
        self.query.trace_add("write", self.render)
        self.render()
        win.grab_set()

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
        item, origin = self.selected()
        self.visit.configure(state="normal" if item else "disabled")
        self.export.configure(state="normal" if origin == "This PC" else "disabled")
        self.details.set(f"{item.url}\n{', '.join(item.keywords)}" if item else "")

    def open_project(self):
        item, _ = self.selected()
        if item and not webbrowser.open(item.url):
            self.summary.set("Could not open the browser. Use the project URL below.")

    def save(self):
        item, origin = self.selected()
        if origin != "This PC":
            return
        path = filedialog.asksaveasfilename(parent=self.window, initialfile="community-listing.json",
                                            defaultextension=".json", filetypes=[("JSON", "*.json")])
        if path:
            try:
                item.export(path)
                self.summary.set("Saved metadata only. Send the JSON to the catalog maintainer for review.")
            except OSError:
                self.summary.set("Could not save. Choose a new filename in a writable folder.")
