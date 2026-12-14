"""Choose local output sizes without regenerating the edit."""

from datetime import datetime, timezone
from io import BytesIO
import os
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk
from uuid import uuid4

from PIL import Image, ImageTk

from iconpress.services.export import teams_background, TEAMS_FILE


def choose_formats(parent, publish, preview=None):
    dialog = tk.Toplevel(parent)
    dialog.title("Export for Windows and Teams")
    dialog.transient(parent)
    panel = ttk.Frame(dialog, padding=18)
    panel.pack(fill="both", expand=True)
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
              "Source verification requires an internet connection.").pack(anchor="w", pady=6)
    def save():
        folder = filedialog.askdirectory(parent=dialog, title="Where should the new export folder go?", mustexist=True)
        if not folder:
            return
        name = "IconPress-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:8]
        mode = layout.get()
        dialog.destroy()
        publish(Path(folder) / name, teams=None if mode == "none" else mode)
    ttk.Button(panel, text="Choose folder and export...", command=save, style="Accent.TButton").pack(anchor="e")
    dialog.grab_set()
    return dialog


def show_saved(parent, folder):
    dialog = tk.Toplevel(parent)
    dialog.title("Your files are ready")
    panel = ttk.Frame(dialog, padding=18)
    panel.pack(fill="both", expand=True)
    ttk.Label(panel, text="Windows shortcut  /  icon.ico", font=("Segoe UI", 12, "bold")).pack(anchor="w")
    ttk.Label(panel, text="Right-click the shortcut. Choose Properties > Shortcut > Change Icon > Browse.\n"
              "Select icon.ico and keep it in this folder.").pack(anchor="w", pady=6)
    if (folder / TEAMS_FILE).is_file():
        ttk.Label(panel, text="Teams meeting  /  " + TEAMS_FILE, font=("Segoe UI", 12, "bold")).pack(anchor="w")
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
