"""Browse local image drafts and prepare Community ZIPs."""

from datetime import datetime
from io import BytesIO
import tkinter as tk
from tkinter import messagebox, ttk

from PIL import Image, ImageTk

from iconevolver.clients.windows.export_options import choose_community_zip, community_saved_message, review_community_details
from iconevolver.clients.windows.internal_window import InternalWindow
from iconevolver.clients.windows.image_lists import ImageLists
from iconevolver.services import image_library as library
from iconevolver.services.advisor import display
from iconevolver.services.editing import EditingError


class LibraryWindow:
    def __init__(self, app):
        self.app = app
        self.offset = 0
        self.busy = False
        self.artwork = set()
        self.brand_assets = set()
        win = self.window = tk.Toplevel(app.root)
        win.title("IconEvolver  /  My images")
        win.transient(app.root)
        win.grab_set()
        win.protocol("WM_DELETE_WINDOW", self.close)
        panel = ttk.Frame(win, padding=16)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="My images", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(panel, text="Edit saved artwork, arrange image lists, create a collage, or make a Community ZIP.").pack(anchor="w")
        content = ttk.Frame(panel)
        content.pack(fill="both", expand=True, pady=10)
        frame = ttk.Frame(content)
        frame.pack(side="left", fill="both", expand=True)
        ttk.Style(win).configure("Draft.Treeview", rowheight=64)
        tree = self.tree = ttk.Treeview(frame, columns=("kind", "saved"), height=6, selectmode="extended",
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
        tree.bind("<Double-1>", lambda e: self.edit() if tree.identify_row(e.y) else None)
        tree.bind("<Return>", lambda e: self.edit())
        tree.bind("<<TreeviewSelect>>", lambda e: self.update_selection())
        self.message = tk.StringVar(win)
        ttk.Label(panel, textvariable=self.message, wraplength=610).pack(anchor="w", pady=(0, 8))
        self.lists = ImageLists(content, self)
        self.lists.pack(side="right", fill="both", padx=(10, 0))
        row = ttk.Frame(panel)
        row.pack(fill="x")
        self.resume_button = ttk.Button(row, text="Resume editing", style="Accent.TButton", command=self.resume)
        self.edit_button = ttk.Button(row, text="Edit", command=self.edit)
        self.copy_button = ttk.Button(row, text="Copy to Community...", command=self.copy_to_community)
        self.remove_button = ttk.Button(row, text="Remove...", command=self.remove)
        self.previous = ttk.Button(row, text="Previous", command=lambda: self.refresh(-library.PAGE_SIZE))
        self.next = ttk.Button(row, text="Next", command=lambda: self.refresh(library.PAGE_SIZE))
        for button in (self.edit_button, self.resume_button, self.copy_button, self.remove_button, self.previous, self.next):
            button.pack(side="left", padx=3)
        self.close_button = ttk.Button(row, text="Close", command=self.close)
        self.close_button.pack(side="right")
        self.refresh()

    def refresh(self, delta=0):
        self.offset = max(0, self.offset + delta)
        self.tree.delete(*self.tree.get_children())
        self.photos = []
        self.artwork.clear()
        self.brand_assets.clear()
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
            if community_artwork == -1:
                self.brand_assets.add(str(key))
            elif community_artwork:
                self.artwork.add(str(key))
            kind = "Brand asset" if community_artwork == -1 else "Community artwork" if community_artwork else "Private draft"
            self.tree.insert("", "end", iid=str(key), text=display(str(name), 120), image=photo, values=(kind, stamp))
        if rows:
            self.tree.selection_set(str(rows[0][0]))
        self.has_next = len(rows) > library.PAGE_SIZE
        self.lists.refresh_items()
        self.update_selection()

    def update_selection(self):
        selection = self.tree.selection()
        single = len(selection) == 1
        artwork = single and selection[0] in self.artwork
        brand = single and selection[0] in self.brand_assets
        if brand and not self.busy:
            self.message.set(library.BRAND_SHARING_BLOCKED)
        for button, enabled in ((self.resume_button, single and not artwork and not brand),
                                (self.edit_button, single),
                                (self.copy_button, single and not brand),
                                (self.remove_button, single), (self.close_button, True),
                                (self.previous, self.offset), (self.next, self.has_next)):
            button.state(["!disabled" if enabled and not self.busy else "disabled"])
        self.lists.update_actions()

    def copy_to_community(self):
        selection = self.tree.selection()
        if self.busy or len(selection) != 1:
            return
        item = selection[0]
        if item in self.brand_assets:
            self.message.set(library.BRAND_SHARING_BLOCKED)
            return
        if item not in self.artwork:
            self.message.set("Private drafts lack Community provenance. Save a text-only creation or a verified Commons CC0 edit to My Images.")
            return
        try:
            title, keywords = self.app.edit_service.library_community_suggestions(int(item))
        except (EditingError, library.LibraryError) as exc:
            self.message.set(str(exc))
            return
        details = review_community_details(self.window, title, keywords)
        if not details:
            return
        path = choose_community_zip(self.window, details["title"])
        if not path:
            return
        self.busy = True
        self.update_selection()
        self.message.set("Checking provenance and preparing the Community ZIP...")
        future = self.app.executor.submit(self.app.edit_service.export_library_community, int(item), path,
                                          consent=True, details=details, context_valid=lambda: not self.app.closed)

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
                origin = self.app.community_settings.portal if self.app.community_settings else ""
                self.message.set(community_saved_message(saved, origin, details))
        self.window.after(50, poll)

    def close(self):
        if not self.busy:
            self.window.destroy()

    def edit(self):
        selection = self.tree.selection()
        if self.busy or len(selection) != 1:
            return
        if self.app.session.preferences.intended_use == "brand":
            self.message.set("Brand identity requires separate review. Editing is disabled.")
            return
        try:
            draft, provenance = library.load_for_edit(int(selection[0]))
        except library.LibraryError as exc:
            self.message.set(str(exc))
            return
        if provenance is None:
            self.window.destroy()
            return InternalWindow(self.app, draft)
        editor = self.app.open_library_editor(draft)
        if editor is None:
            self.message.set("Save any work you want to keep and close the open editor first.")
            return
        self.window.destroy()
        return editor

    def resume(self):
        if self.busy or len(self.tree.selection()) != 1 or self.tree.selection()[0] in (self.artwork | self.brand_assets):
            return
        return self.edit()

    def remove(self):
        if not self.busy and len(self.tree.selection()) == 1 and messagebox.askyesno(
                "Remove saved image?", "Delete this local image, its saved details and its entries in image lists? This cannot be undone.",
                parent=self.window, default="no"):
            try:
                library.remove(int(self.tree.selection()[0]))
                self.refresh()
            except library.LibraryError as exc:
                self.message.set(str(exc))
