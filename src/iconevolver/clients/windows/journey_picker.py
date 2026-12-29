"""Startup and Help entry points for common desktop tasks."""

import tkinter as tk
from tkinter import ttk

from iconevolver.compatibility import profile_root


def skip_path():
    return profile_root() / "skip-journey-picker.flag"


def skip_on_startup():
    try:
        return skip_path().is_file()
    except OSError:
        return False


class JourneyPicker:
    def __init__(self, app):
        self.app = app
        self.window = window = tk.Toplevel(app.root)
        window.withdraw()
        window.title("IconEvolver — Choose a journey")
        window.transient(app.root)
        window.resizable(False, False)
        frame = ttk.Frame(window, padding=(24, 18))
        frame.pack(fill="both", expand=True)
        header = ttk.Frame(frame)
        header.pack(fill="x", pady=(0, 12))
        if getattr(app, "window_icons", None):
            self.icon = min(app.window_icons, key=lambda icon: abs(icon.width() - 64))
            ttk.Label(header, image=self.icon).pack(side="left", padx=(0, 14))
        ttk.Label(header, text="Choose a journey", font=("Segoe UI", 20, "bold")).pack(anchor="w")
        ttk.Label(header, text="What would you like to do in IconEvolver?").pack(anchor="w")
        self.buttons = []
        for title, hint, command in (
            ("Name my app & find a logo", "Explore names, pick a favorite and find artwork.", app.open_brand_shortlist),
            ("Find an image I can reuse or modify", "Search public collections and review the license.", self.find_image),
            ("Create an image from scratch", "Describe a new image. AI generation may incur charges.", app.open_creator),
            ("Edit or export one of my images", "Open a file on this PC or choose saved artwork.", self.choose_image),
            ("Check a trademark", "Search USPTO records by name for free. No AI key needed.", app.open_name_research),
        ):
            button = ttk.Button(frame, text=title, style="Accent.TButton",
                                command=lambda action=command: self.choose(action))
            button.pack(fill="x", pady=(5, 0))
            self.buttons.append(button)
            ttk.Label(frame, text=hint).pack(anchor="center", pady=(2, 6))
        ttk.Separator(frame).pack(fill="x", pady=9)
        self.skip = tk.BooleanVar(window, value=skip_on_startup())
        ttk.Checkbutton(frame, text="Skip this screen next time", variable=self.skip).pack(anchor="w")
        self.off_trail = ttk.Button(frame, text="Off trail — I'm advanced!", command=self.close)
        self.off_trail.pack(fill="x", pady=(8, 4))
        ttk.Label(frame, text="Reopen from Help I Want To… → Choose a journey.").pack()
        window.protocol("WM_DELETE_WINDOW", self.close)
        window.bind("<Escape>", lambda _: self.close())
        window.update_idletasks()
        x = max(0, (window.winfo_screenwidth() - window.winfo_reqwidth()) // 2)
        y = max(0, (window.winfo_screenheight() - window.winfo_reqheight()) // 2)
        window.geometry(f"+{x}+{y}")
        window.deiconify()
        window.grab_set()
        self.buttons[0].focus_set()

    def close(self):
        try:
            path = skip_path()
            if self.skip.get():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            else:
                path.unlink(missing_ok=True)
        except OSError:
            self.app.status.set("Could not save your startup preference. Check your local profile folder.")
        self.window.destroy()

    def choose(self, action):
        self.close()
        action()

    def find_image(self):
        self.app.query_entry.focus_set()
        self.app.query_entry.selection_range(0, "end")
        self.app.status.set("Describe the image, review your intended use, then click Find & modify.")

    def choose_image(self):
        window = tk.Toplevel(self.app.root)
        window.title("Edit or export an image")
        window.transient(self.app.root)
        panel = ttk.Frame(window, padding=18)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="Where is your image?", font=("Segoe UI", 14, "bold")).pack(anchor="w", pady=(0, 8))

        def open_image(action):
            window.destroy()
            action()

        for label, action in (("Open an image file…", self.app.import_image),
                              ("My images", self.app.open_library),
                              ("Export a saved project…", self.app.choose_saved),
                              ("Back to journeys", self.app.choose_journey)):
            ttk.Button(panel, text=label, command=lambda callback=action: open_image(callback)).pack(fill="x", pady=3)
        window.bind("<Escape>", lambda _: window.destroy())
        window.grab_set()
