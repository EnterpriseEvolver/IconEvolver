"""Manage named ordered lists from the My Images browser."""

import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from iconevolver.services import image_library as library
from iconevolver.services.advisor import display


class ImageLists(ttk.LabelFrame):
    def __init__(self, parent, browser):
        super().__init__(parent, text="Image lists", padding=8)
        self.browser = browser
        self.key = None
        self.rows = []
        self.names = []

        toolbar = ttk.Frame(self)
        toolbar.pack(fill="x")
        self.list_choice = ttk.Combobox(toolbar, state="readonly", width=27)
        self.list_choice.pack(side="left", fill="x", expand=True)
        self.list_choice.bind("<<ComboboxSelected>>", self.select_list)
        self.new_button = ttk.Button(toolbar, text="New...", command=self.new_list)
        self.new_button.pack(side="left", padx=(4, 0))

        actions = ttk.Frame(self)
        actions.pack(fill="x", pady=(4, 6))
        self.rename_button = ttk.Button(actions, text="Rename...", command=self.rename)
        self.delete_button = ttk.Button(actions, text="Delete list...", command=self.delete)
        self.rename_button.pack(side="left")
        self.delete_button.pack(side="left", padx=4)

        table = ttk.Frame(self)
        table.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(table, columns=("position", "image"), show="headings", height=7, selectmode="browse")
        self.tree.heading("position", text="#", anchor="center")
        self.tree.column("position", width=36, stretch=False, anchor="center")
        self.tree.heading("image", text="Image in sequence", anchor="w")
        self.tree.column("image", width=235, minwidth=110)
        scroll = ttk.Scrollbar(table, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda _: self.update_actions())

        row = ttk.Frame(self)
        row.pack(fill="x", pady=4)
        self.add_button = ttk.Button(row, text="Add selected images", command=self.add)
        self.remove_button = ttk.Button(row, text="Remove", command=self.remove)
        self.add_button.pack(side="left")
        self.remove_button.pack(side="left", padx=4)
        row = ttk.Frame(self)
        row.pack(fill="x")
        self.up_button = ttk.Button(row, text="Move up", command=lambda: self.move(-1))
        self.down_button = ttk.Button(row, text="Move down", command=lambda: self.move(1))
        self.up_button.pack(side="left")
        self.down_button.pack(side="left", padx=4)
        self.collage_button = ttk.Button(row, text="Create collage...", style="Accent.TButton", command=self.collage)
        self.collage_button.pack(side="right")
        self.count = tk.StringVar(self)
        ttk.Label(self, textvariable=self.count).pack(anchor="w", pady=(6, 0))
        self.refresh_lists()

    def refresh_lists(self, key=None):
        try:
            self.names = library.image_lists()
            self.list_choice.configure(values=[name for _, name in self.names])
            wanted = self.key if key is None else key
            index = next((i for i, (item, _) in enumerate(self.names) if item == wanted), 0)
            if self.names:
                self.list_choice.current(index)
                self.key = self.names[index][0]
            else:
                self.list_choice.set("")
                self.key = None
            self.refresh_items()
        except library.LibraryError as exc:
            self.browser.message.set(str(exc))

    def select_list(self, _event=None):
        index = self.list_choice.current()
        self.key = self.names[index][0] if index >= 0 else None
        self.refresh_items()

    def refresh_items(self, selected=None):
        self.tree.delete(*self.tree.get_children())
        try:
            self.rows = library.list_items(self.key) if self.key is not None else []
        except library.LibraryError as exc:
            self.rows = []
            self.browser.message.set(str(exc))
        for index, (item, _, name) in enumerate(self.rows, start=1):
            self.tree.insert("", "end", iid=str(item), values=(index, display(name, 120)))
        if selected is not None and self.tree.exists(str(selected)):
            self.tree.selection_set(str(selected))
            self.tree.see(str(selected))
        self.count.set(f"{len(self.rows)} images in order" if self.key is not None else "Create a list to arrange saved images.")
        self.update_actions()

    def update_actions(self):
        selection = self.tree.selection()
        index = self.tree.index(selection[0]) if selection else -1
        has_list = self.key is not None
        busy = self.browser.busy
        self.list_choice.configure(state="disabled" if busy or not self.names else "readonly")
        for button, enabled in ((self.new_button, True), (self.rename_button, has_list),
                                (self.delete_button, has_list), (self.add_button, has_list and self.browser.tree.selection()),
                                (self.remove_button, selection), (self.up_button, index > 0),
                                (self.down_button, 0 <= index < len(self.rows) - 1),
                                (self.collage_button, len(self.rows) >= 2)):
            button.state(["!disabled" if enabled and not busy else "disabled"])

    def new_list(self):
        name = simpledialog.askstring("New image list", "List name", parent=self.browser.window)
        if name is not None:
            try:
                self.refresh_lists(library.create_list(name))
            except library.LibraryError as exc:
                self.browser.message.set(str(exc))

    def rename(self):
        if self.key is None:
            return
        name = simpledialog.askstring("Rename image list", "List name", initialvalue=self.list_choice.get(),
                                      parent=self.browser.window)
        if name is not None:
            try:
                library.rename_list(self.key, name)
                self.refresh_lists()
            except library.LibraryError as exc:
                self.browser.message.set(str(exc))

    def delete(self):
        if self.key is not None and messagebox.askyesno("Delete image list?", "Delete this list? The saved images will remain in My Images.",
                                                        parent=self.browser.window, default="no"):
            try:
                library.remove_list(self.key)
                self.refresh_lists()
            except library.LibraryError as exc:
                self.browser.message.set(str(exc))

    def add(self):
        if self.key is not None and self.browser.tree.selection():
            try:
                selection = set(self.browser.tree.selection())
                ordered = [int(item) for item in self.browser.tree.get_children() if item in selection]
                item = library.add_to_list(self.key, ordered)
                self.refresh_items(item)
            except library.LibraryError as exc:
                self.browser.message.set(str(exc))

    def remove(self):
        if self.key is not None and self.tree.selection():
            try:
                library.remove_from_list(self.key, int(self.tree.selection()[0]))
                self.refresh_items()
            except library.LibraryError as exc:
                self.browser.message.set(str(exc))

    def move(self, direction):
        if self.key is not None and self.tree.selection():
            item = int(self.tree.selection()[0])
            try:
                library.move_list_item(self.key, item, direction)
                self.refresh_items(item)
            except library.LibraryError as exc:
                self.browser.message.set(str(exc))

    def collage(self):
        if self.key is not None and len(self.rows) >= 2:
            if self.browser.app.session.preferences.intended_use == "brand":
                self.browser.message.set("Brand identity requires separate review. Collage editing is disabled.")
                return
            from iconevolver.clients.windows.collage_window import CollageWindow
            return CollageWindow(self.browser, self.key, self.list_choice.get(), len(self.rows))
