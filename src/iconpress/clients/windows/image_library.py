"""Browse private drafts saved by the current Windows user."""

from datetime import datetime
from io import BytesIO
import tkinter as tk
from tkinter import messagebox, ttk

from PIL import Image, ImageTk

from iconpress.clients.windows.internal_window import InternalWindow
from iconpress.services import image_library as library
from iconpress.services.advisor import display


class LibraryWindow:
    def __init__(self, app):
        self.app = app
        self.offset = 0
        win = self.window = tk.Toplevel(app.root)
        win.title("IconPress  /  My images")
        win.transient(app.root)
        win.grab_set()
        panel = ttk.Frame(win, padding=16)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="My images", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(panel, text="Private drafts on this PC. Removing a draft leaves original files and exports alone.").pack(anchor="w")
        frame = ttk.Frame(panel)
        frame.pack(fill="both", expand=True, pady=10)
        ttk.Style(win).configure("Draft.Treeview", rowheight=64)
        tree = self.tree = ttk.Treeview(frame, columns=("saved",), height=6, selectmode="browse",
                                       style="Draft.Treeview")
        tree.heading("#0", text="Image", anchor="w")
        tree.column("#0", width=410)
        tree.heading("saved", text="Last saved", anchor="w")
        tree.column("saved", width=165)
        scroll = ttk.Scrollbar(frame, command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        tree.pack(fill="both", expand=True)
        tree.bind("<Double-1>", lambda e: self.resume() if tree.identify_row(e.y) else None)
        tree.bind("<Return>", lambda e: self.resume())
        self.message = tk.StringVar(win)
        ttk.Label(panel, textvariable=self.message, wraplength=610).pack(anchor="w", pady=(0, 8))
        row = ttk.Frame(panel)
        row.pack(fill="x")
        self.resume_button = ttk.Button(row, text="Resume editing", style="Accent.TButton", command=self.resume)
        self.remove_button = ttk.Button(row, text="Remove...", command=self.remove)
        self.previous = ttk.Button(row, text="Previous", command=lambda: self.refresh(-library.PAGE_SIZE))
        self.next = ttk.Button(row, text="Next", command=lambda: self.refresh(library.PAGE_SIZE))
        for button in (self.resume_button, self.remove_button, self.previous, self.next):
            button.pack(side="left", padx=3)
        ttk.Button(row, text="Close", command=win.destroy).pack(side="right")
        self.refresh()

    def refresh(self, delta=0):
        self.offset = max(0, self.offset + delta)
        self.tree.delete(*self.tree.get_children())
        self.photos = []
        try:
            rows = library.recent(self.offset)
            if not rows and self.offset:
                return self.refresh(-library.PAGE_SIZE)
            self.message.set("Select a draft to resume editing." if rows else
                             "No drafts yet. Choose Import image, then Save draft to keep your work here.")
        except library.LibraryError as exc:
            self.message.set(str(exc))
            rows = []
        for key, name, saved, thumb in rows[:library.PAGE_SIZE]:
            try:
                stamp = datetime.fromisoformat(saved).astimezone().strftime("%Y-%m-%d %H:%M")
                with Image.open(BytesIO(thumb), formats=("PNG",)) as image:
                    if image.width > 88 or image.height > 60:
                        raise ValueError
                    photo = ImageTk.PhotoImage(image, master=self.window)
                    self.photos.append(photo)
            except (ValueError, OSError, TypeError, OverflowError, Image.DecompressionBombError):
                photo, stamp = "", "Unavailable"
            self.tree.insert("", "end", iid=str(key), text=display(str(name), 120), image=photo, values=(stamp,))
        if rows:
            self.tree.selection_set(str(rows[0][0]))
        for button, enabled in ((self.resume_button, rows), (self.remove_button, rows),
                                (self.previous, self.offset), (self.next, len(rows) > library.PAGE_SIZE)):
            button.state(["!disabled" if enabled else "disabled"])

    def resume(self):
        if not self.tree.selection():
            return
        if self.app.session.preferences.intended_use == "brand":
            self.message.set("Brand identity requires separate review. Editing is disabled.")
            return
        try:
            draft = library.load(int(self.tree.selection()[0]))
        except library.LibraryError as exc:
            self.message.set(str(exc))
            return
        self.window.destroy()
        return InternalWindow(self.app, draft)

    def remove(self):
        if self.tree.selection() and messagebox.askyesno(
                "Remove saved draft?", "Delete this local draft and its settings? This cannot be undone.",
                parent=self.window, default="no"):
            try:
                library.remove(int(self.tree.selection()[0]))
                self.refresh()
            except library.LibraryError as exc:
                self.message.set(str(exc))
