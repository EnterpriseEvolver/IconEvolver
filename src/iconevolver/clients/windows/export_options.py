"""Choose local output sizes without regenerating the edit."""

from datetime import datetime, timezone
from io import BytesIO
import os
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from uuid import uuid4
import webbrowser

from PIL import Image, ImageTk

from iconevolver.services.community import community_draft_url
from iconevolver.services.community_pack import NOTICE, draft_details, draft_filename_matches, title_slug
from iconevolver.services.export import teams_background, TEAMS_FILE


class CommunityDetails(simpledialog.Dialog):
    def __init__(self, parent, title, keywords):
        self.suggestion = title, keywords
        super().__init__(parent, title="Review public Community details")

    def body(self, parent):
        ttk.Label(parent, text="These fields will be included in the public ZIP.").grid(sticky="w", padx=6, pady=4)
        self.entries = []
        for label, value in zip(("Image title", "Keywords, separated by commas"), self.suggestion):
            ttk.Label(parent, text=label).grid(sticky="w", padx=6)
            entry = ttk.Entry(parent, width=62)
            entry.insert(0, value)
            entry.grid(sticky="ew", padx=6, pady=(0, 7))
            self.entries.append(entry)
        self.error = ttk.Label(parent, wraplength=420)
        self.error.grid(sticky="w", padx=6)
        return self.entries[0]

    def validate(self):
        title, tags = (entry.get() for entry in self.entries)
        try:
            self.result = draft_details(title, (tag.strip() for tag in tags.split(",") if tag.strip()))
        except ValueError as exc:
            self.error.configure(text=str(exc))
            return False
        return True


def review_community_details(parent, title, keywords):
    return CommunityDetails(parent, title, ", ".join(keywords)).result


def choose_community_zip(parent, name):
    accepted = messagebox.askyesno("Release artwork under CC0 1.0", NOTICE + "\n\n"
                                   "Do you have the rights to share this artwork, and do you accept CC0?",
                                   parent=parent, default="no")
    if not accepted:
        return None
    slug = title_slug(name)
    path = filedialog.asksaveasfilename(parent=parent, title="Save Community ZIP",
                                        initialfile=f"{slug}-{uuid4().hex[:8]}.zip", defaultextension=".zip",
                                        filetypes=[("ZIP archive", "*.zip")])
    if path and not draft_filename_matches(name, Path(path).name):
        messagebox.showerror("Choose a Community ZIP filename",
                             f"Keep {slug} in the ZIP filename and use letters, numbers, spaces, dots, underscores or hyphens.",
                             parent=parent)
        return None
    return path


def community_saved_message(path, origin, draft):
    message = f"Saved {path.name}. Upload it to a free public itch.io project, then post it in the Community portal."
    if origin and webbrowser.open(community_draft_url(origin, path.name, draft["title"], keywords=draft["keywords"])):
        return f"Saved {path.name}. The Community form is prefilled. Upload the ZIP to itch.io, then review and post."
    return message


def choose_destination(parent):
    folder = filedialog.askdirectory(parent=parent, title="Choose where to save a new IconEvolver folder", mustexist=True)
    if not folder:
        return None
    name = "IconEvolver-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:8]
    return Path(folder) / name


def choose_formats(parent, publish, preview=None, *, generated=False):
    dialog = tk.Toplevel(parent)
    dialog.title("Export for Windows and Teams")
    dialog.transient(parent)
    panel = ttk.Frame(dialog, padding=18)
    panel.pack(fill="both", expand=True)
    ttk.Label(panel, text="Full-size image", font=("Segoe UI", 13, "bold")).pack(anchor="w")
    ttk.Label(panel, text="Includes the full image as received, without resizing or cropping.").pack(anchor="w", pady=(4, 14))
    ttk.Label(panel, text="Windows shortcut", font=("Segoe UI", 13, "bold")).pack(anchor="w")
    ttk.Label(panel, text="Always included. Windows picks the right size from icon.ico.\n"
              "Keep the folder in a permanent location.").pack(anchor="w", pady=(4, 14))
    ttk.Label(panel, text="Teams meeting background", font=("Segoe UI", 13, "bold")).pack(anchor="w")
    ttk.Label(panel, text="Optional 1920 x 1080 PNG. No AI request or additional charge.").pack(anchor="w", pady=4)
    layout = tk.StringVar(dialog, "fit")
    sample = ttk.Label(panel)
    def refresh():
        if preview is None or layout.get() == "none":
            sample.configure(image="")
            return
        with Image.open(BytesIO(preview)) as image:
            rendered = teams_background(image.convert("RGBA"), layout.get(), (400, 225))
            sample.photo = ImageTk.PhotoImage(rendered, master=dialog)
            sample.configure(image=sample.photo)
    for value, label in (("fit", "Keep the whole image with blurred edges"),
                         ("crop", "Fill the frame with a center crop"), ("none", "Skip Teams background")):
        ttk.Radiobutton(panel, text=label, variable=layout, value=value, command=refresh).pack(anchor="w", pady=2)
    sample.pack(pady=6)
    refresh()
    ttk.Label(panel, text="A new folder will include your images, license notices and edit history.\n"
              + ("No further AI request." if generated else "Source verification requires an internet connection.")).pack(anchor="w", pady=6)
    def save():
        destination = choose_destination(dialog)
        if not destination:
            return
        mode = layout.get()
        dialog.destroy()
        publish(destination, teams=None if mode == "none" else mode)
    ttk.Button(panel, text="Choose folder and export...", command=save, style="Accent.TButton").pack(anchor="e")
    dialog.grab_set()
    return dialog


def show_saved(parent, folder, *, original_only=False):
    dialog = tk.Toplevel(parent)
    dialog.title("Your files are ready")
    panel = ttk.Frame(dialog, padding=18)
    panel.pack(fill="both", expand=True)
    def file_row(label, name):
        row = ttk.Frame(panel)
        row.pack(fill="x", pady=(4, 0))
        ttk.Label(row, text=f"{label}  /  {name}", font=("Segoe UI", 12, "bold")).pack(side="left")
        def copy():
            dialog.clipboard_clear()
            dialog.clipboard_append(str(folder / name))
            for button in buttons:
                button.configure(text="Copy path")
            copy_button.configure(text="Copied")
        copy_button = ttk.Button(row, text="Copy path", command=copy)
        copy_button.pack(side="right", padx=(14, 0))
        buttons.append(copy_button)

    buttons = []
    for stem, label in (("generated", "Full-size image"), ("edited", "Full-size result"), ("original", "Original")):
        if original_only and stem == "edited":
            continue
        for extension in (".png", ".jpg"):
            name = stem + extension
            if (folder / name).is_file():
                file_row(label, name)
    if (folder / "INTERNAL_USE.txt").is_file():
        file_row("Internal icon", "icon.png")
        file_row("Permission record", "INTERNAL_USE.txt")
    file_row("Windows shortcut", "icon.ico")
    ttk.Label(panel, text="Right-click the shortcut. Choose Properties > Shortcut > Change Icon > Browse.\n"
              "Select icon.ico and keep it in this folder.").pack(anchor="w", pady=6)
    if (folder / TEAMS_FILE).is_file():
        file_row("Teams background", TEAMS_FILE)
        ttk.Label(panel, text="In Video effects, choose Add new and select the background PNG.").pack(anchor="w", pady=6)
    ttk.Label(panel, text=str(folder), wraplength=500).pack(anchor="w", pady=8)
    def open_folder():
        try:
            os.startfile(str(folder), "explore")
        except OSError:
            button.configure(text="Open the folder using the path above", state="disabled")
    button = ttk.Button(panel, text="Open export folder", command=open_folder)
    button.pack(anchor="e")
    return dialog
