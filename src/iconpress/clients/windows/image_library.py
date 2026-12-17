"""Browse local image drafts and prepare Community ZIPs."""

from datetime import datetime
from io import BytesIO
import tkinter as tk
from tkinter import messagebox, ttk
import webbrowser

from PIL import Image, ImageTk

from iconpress.clients.windows.export_options import choose_community_zip
from iconpress.clients.windows.internal_window import InternalWindow
from iconpress.services import image_library as library
from iconpress.services.advisor import display
from iconpress.services.editing import EditingError


class LibraryWindow:
    def __init__(self, app):
        self.app = app
        self.offset = 0
        self.busy = False
        self.artwork = set()
        win = self.window = tk.Toplevel(app.root)
        win.title("IconPress  /  My images")
        win.transient(app.root)
        win.grab_set()
        win.protocol("WM_DELETE_WINDOW", self.close)
        panel = ttk.Frame(win, padding=16)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="My images", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(panel, text="Resume a private draft or make a Community ZIP from saved artwork.").pack(anchor="w")
        frame = ttk.Frame(panel)
        frame.pack(fill="both", expand=True, pady=10)
        ttk.Style(win).configure("Draft.Treeview", rowheight=64)
        tree = self.tree = ttk.Treeview(frame, columns=("kind", "saved"), height=6, selectmode="browse",
                                       style="Draft.Treeview")
        tree.heading("#0", text="Image", anchor="w")
        tree.column("#0", width=310)
        tree.heading("kind", text="Type", anchor="w")
        tree.column("kind", width=145)
        tree.heading("saved", text="Last saved", anchor="w")
        tree.column("saved", width=165)
        scroll = ttk.Scrollbar(frame, command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        tree.pack(fill="both", expand=True)
        tree.bind("<Double-1>", lambda e: self.resume() if tree.identify_row(e.y) else None)
        tree.bind("<Return>", lambda e: self.resume())
        tree.bind("<<TreeviewSelect>>", lambda e: self.update_selection())
        self.message = tk.StringVar(win)
        ttk.Label(panel, textvariable=self.message, wraplength=610).pack(anchor="w", pady=(0, 8))
        row = ttk.Frame(panel)
        row.pack(fill="x")
        self.resume_button = ttk.Button(row, text="Resume editing", style="Accent.TButton", command=self.resume)
        self.copy_button = ttk.Button(row, text="Copy to Community...", command=self.copy_to_community)
        self.remove_button = ttk.Button(row, text="Remove...", command=self.remove)
        self.previous = ttk.Button(row, text="Previous", command=lambda: self.refresh(-library.PAGE_SIZE))
        self.next = ttk.Button(row, text="Next", command=lambda: self.refresh(library.PAGE_SIZE))
        for button in (self.resume_button, self.copy_button, self.remove_button, self.previous, self.next):
            button.pack(side="left", padx=3)
        self.close_button = ttk.Button(row, text="Close", command=self.close)
        self.close_button.pack(side="right")
        self.refresh()

    def refresh(self, delta=0):
        self.offset = max(0, self.offset + delta)
        self.tree.delete(*self.tree.get_children())
        self.photos = []
        self.artwork.clear()
        try:
            rows = library.recent(self.offset)
            if not rows and self.offset:
                return self.refresh(-library.PAGE_SIZE)
            self.message.set("Select an image." if rows else
                             "Use Save draft in the private editor or Save to My Images after generating or editing artwork.")
        except library.LibraryError as exc:
            self.message.set(str(exc))
            rows = []
        for key, name, saved, thumb, community_artwork in rows[:library.PAGE_SIZE]:
            try:
                stamp = datetime.fromisoformat(saved).astimezone().strftime("%Y-%m-%d %H:%M")
                with Image.open(BytesIO(thumb), formats=("PNG",)) as image:
                    if image.width > 88 or image.height > 60:
                        raise ValueError
                    photo = ImageTk.PhotoImage(image, master=self.window)
                    self.photos.append(photo)
            except (ValueError, OSError, TypeError, OverflowError, Image.DecompressionBombError):
                photo, stamp = "", "Unavailable"
            if community_artwork:
                self.artwork.add(str(key))
            kind = "Community artwork" if community_artwork else "Private draft"
            self.tree.insert("", "end", iid=str(key), text=display(str(name), 120), image=photo, values=(kind, stamp))
        if rows:
            self.tree.selection_set(str(rows[0][0]))
        self.has_next = len(rows) > library.PAGE_SIZE
        self.update_selection()

    def update_selection(self):
        selection = self.tree.selection()
        artwork = selection and selection[0] in self.artwork
        for button, enabled in ((self.resume_button, selection and not artwork),
                                (self.copy_button, selection),
                                (self.remove_button, selection), (self.close_button, True),
                                (self.previous, self.offset), (self.next, self.has_next)):
            button.state(["!disabled" if enabled and not self.busy else "disabled"])

    def copy_to_community(self):
        selection = self.tree.selection()
        if self.busy or not selection:
            return
        item = selection[0]
        if item not in self.artwork:
            self.message.set("Private drafts lack Community provenance. Save a text-only creation or a verified Commons CC0 edit to My Images.")
            return
        path = choose_community_zip(self.window, self.tree.item(item, "text"))
        if not path:
            return
        self.busy = True
        self.update_selection()
        self.message.set("Checking provenance and preparing the Community ZIP...")
        future = self.app.executor.submit(self.app.edit_service.export_library_community, int(item), path,
                                          consent=True, context_valid=lambda: not self.app.closed)

        def poll():
            if not future.done():
                self.window.after(50, poll)
                return
            self.busy = False
            self.update_selection()
            try:
                saved = future.result()
            except (EditingError, library.LibraryError) as exc:
                self.message.set(str(exc))
            except Exception:
                self.message.set("Could not save the Community ZIP. Check your connection and destination.")
            else:
                self.message.set(f"Saved {saved.name}. Upload it to your free public itch.io project, then enter its filename in the Community portal.")
                if self.app.community_settings:
                    webbrowser.open(self.app.community_settings.portal)
        self.window.after(50, poll)

    def close(self):
        if not self.busy:
            self.window.destroy()

    def resume(self):
        if self.busy or not self.tree.selection() or self.tree.selection()[0] in self.artwork:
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
        if not self.busy and self.tree.selection() and messagebox.askyesno(
                "Remove saved image?", "Delete this local image and its saved details? This cannot be undone.",
                parent=self.window, default="no"):
            try:
                library.remove(int(self.tree.selection()[0]))
                self.refresh()
            except library.LibraryError as exc:
                self.message.set(str(exc))
