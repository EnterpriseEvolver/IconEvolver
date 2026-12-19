"""Preview and export print collages from a saved image list."""

from io import BytesIO
import os
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk

from iconevolver.clients.windows.export_options import choose_destination
from iconevolver.services import collage, image_library
from iconevolver.services.advisor import display


class CollageWindow:
    def __init__(self, browser, list_id, name, count):
        self.browser, self.app = browser, browser.app
        self.list_id, self.name, self.count = list_id, name, count
        self.busy = self.closed = False
        self.result = self.saved_folder = None
        self.window = win = tk.Toplevel(browser.window)
        win.title("IconEvolver / Create collage")
        win.transient(browser.window)
        win.grab_set()
        win.protocol("WM_DELETE_WINDOW", self.close)

        panel = ttk.Frame(win, padding=14)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="Create collage", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(panel, text=f"{display(name, 100)} · {count} images in list order").pack(anchor="w", pady=(0, 8))
        workspace = ttk.Frame(panel)
        workspace.pack(fill="both", expand=True)
        settings = ttk.Frame(workspace)
        settings.pack(side="left", fill="y", padx=(0, 12))

        self.target = tk.StringVar(win, "Photo / frame 4 × 6")
        self.width = tk.StringVar(win, "4")
        self.height = tk.StringVar(win, "6")
        patterns = [name for name, pattern in collage.PATTERNS.items() if len(pattern.cells) <= count]
        self.pattern = tk.StringVar(win, "4 – 2 × 2 grid" if count >= 4 else patterns[0])
        self.spacing = tk.StringVar(win, "0.1 inch")
        self.fit = tk.StringVar(win, collage.FITTING[0])
        self.start = tk.StringVar(win, "1")
        self.confirmed = tk.BooleanVar(win)
        self.controls = []

        self._choice(settings, "Print target", self.target, list(collage.TARGETS))
        ttk.Label(settings, text="Print dimensions (inches)").pack(anchor="w", pady=(8, 2))
        dimensions = ttk.Frame(settings)
        dimensions.pack(fill="x")
        for label, variable in (("Width", self.width), ("Height", self.height)):
            ttk.Label(dimensions, text=label).pack(side="left")
            entry = ttk.Entry(dimensions, width=6, textvariable=variable)
            entry.pack(side="left", padx=(3, 10))
            self.controls.append((entry, "normal"))
        swap = ttk.Button(settings, text="Swap portrait / landscape", command=self.swap)
        swap.pack(anchor="w", pady=(4, 8))
        self.controls.append((swap, "normal"))
        self._choice(settings, "Layout pattern", self.pattern, patterns)
        self._choice(settings, "Image fit", self.fit, collage.FITTING)
        self._choice(settings, "White border and spacing", self.spacing, list(collage.SPACING))
        ttk.Label(settings, text="Start at image number").pack(anchor="w", pady=(8, 2))
        self.start_box = ttk.Spinbox(settings, from_=1, to=count, textvariable=self.start, width=6)
        self.start_box.pack(anchor="w")
        self.controls.append((self.start_box, "normal"))
        self.details = tk.StringVar(win)
        ttk.Label(settings, textvariable=self.details, wraplength=260).pack(anchor="w", pady=8)

        preview_frame = ttk.LabelFrame(workspace, text="Print preview", padding=6)
        preview_frame.pack(side="right", fill="both", expand=True)
        self.canvas = tk.Canvas(preview_frame, width=650, height=350, background="#d6e4eb", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _: self.draw())
        ttk.Label(preview_frame, text="Dimensions are the flat artwork area. Check your printer’s bleed and mug template.",
                  wraplength=640).pack(anchor="w", pady=6)
        check = ttk.Checkbutton(panel, text=collage.PERMISSION, variable=self.confirmed)
        check.pack(anchor="w", pady=(6, 0))
        self.controls.append((check, "normal"))
        self.message = tk.StringVar(win, "Arrange images in the list, choose a layout and confirm your permission.")
        ttk.Label(panel, textvariable=self.message, wraplength=840).pack(anchor="w", pady=6)
        row = ttk.Frame(panel)
        row.pack(fill="x")
        self.preview_button = ttk.Button(row, text="Preview collage", command=self.preview)
        self.preview_button.pack(side="left")
        self.export_button = ttk.Button(row, text="Export PNG + JPEG...", style="Accent.TButton", command=self.save)
        self.export_button.pack(side="left", padx=6)
        self.folder_button = ttk.Button(row, text="Open export folder", command=self.open_folder)
        self.folder_button.pack(side="left")
        self.close_button = ttk.Button(row, text="Close", command=self.close)
        self.close_button.pack(side="right")

        self.target.trace_add("write", self.target_changed)
        for variable in (self.width, self.height, self.pattern, self.spacing, self.fit, self.start, self.confirmed):
            variable.trace_add("write", self.changed)
        self.changed()

    def _choice(self, frame, label, variable, values):
        ttk.Label(frame, text=label).pack(anchor="w", pady=(6, 2))
        widget = ttk.Combobox(frame, textvariable=variable, values=values, width=29, state="readonly")
        widget.pack(fill="x")
        self.controls.append((widget, "readonly"))

    def target_changed(self, *_):
        width, height = collage.TARGETS[self.target.get()]
        self.width.set(width)
        self.height.set(height)

    def swap(self):
        width, height = self.height.get(), self.width.get()
        self.width.set(width)
        self.height.set(height)

    def inputs(self):
        pattern = collage.PATTERNS[self.pattern.get()]
        start = int(self.start.get())
        last = start + len(pattern.cells) - 1
        if start < 1 or last > self.count:
            raise collage.CollageError("Choose a starting image that fits the selected pattern.")
        size = collage.print_size(self.width.get(), self.height.get())
        boxes = collage.rectangles(size, pattern, collage.SPACING[self.spacing.get()])
        return start, last, size, boxes

    def changed(self, *_):
        if self.busy:
            return
        self.result = None
        self.start_box.configure(to=max(1, self.count - len(collage.PATTERNS[self.pattern.get()].cells) + 1))
        try:
            start, last, size, _ = self.inputs()
            self.details.set(f"Images {start}–{last} of {self.count}\n{size[0]:,} × {size[1]:,} px at {collage.DPI} DPI")
            self.message.set("Preview the layout when ready." if self.confirmed.get() else "Confirm permission to create the print collage.")
        except (ValueError, collage.CollageError) as exc:
            self.details.set(str(exc) if isinstance(exc, collage.CollageError) else "Enter a valid starting image number.")
            self.message.set("Check the print dimensions and starting image.")
        self.draw()
        self.update_actions()

    def draw(self):
        self.canvas.delete("all")
        if self.result is not None:
            with Image.open(BytesIO(self.result.preview)) as image:
                self.photo = ImageTk.PhotoImage(image, master=self.window)
            self.canvas.create_image(self.canvas.winfo_width() // 2, self.canvas.winfo_height() // 2, image=self.photo)
            return
        try:
            start, _, size, boxes = self.inputs()
        except (ValueError, collage.CollageError):
            return
        width, height = max(100, self.canvas.winfo_width()), max(100, self.canvas.winfo_height())
        scale = min((width - 30) / size[0], (height - 30) / size[1])
        x = (width - scale * size[0]) / 2
        y = (height - scale * size[1]) / 2
        self.canvas.create_rectangle(x, y, x + scale * size[0], y + scale * size[1], fill="white", outline="")
        for index, box in enumerate(boxes, start=start):
            x0, y0, x1, y1 = (x + box[0] * scale, y + box[1] * scale, x + box[2] * scale, y + box[3] * scale)
            self.canvas.create_rectangle(x0, y0, x1, y1, fill="#47758a", outline="white")
            self.canvas.create_text((x0 + x1) / 2, (y0 + y1) / 2, text=str(index), fill="white", font=("Segoe UI", 15, "bold"))

    def update_actions(self):
        for control, state in self.controls:
            control.configure(state="disabled" if self.busy else state)
        try:
            self.inputs()
            valid = True
        except (ValueError, collage.CollageError):
            valid = False
        for button, enabled in ((self.preview_button, valid and self.confirmed.get()),
                                (self.export_button, self.result is not None and self.confirmed.get()),
                                (self.folder_button, self.saved_folder is not None), (self.close_button, True)):
            button.state(["!disabled" if enabled and not self.busy else "disabled"])

    def _run(self, work, completed):
        self.busy = True
        self.update_actions()
        future = self.app.executor.submit(work)

        def poll():
            if not future.done():
                self.window.after(50, poll)
                return
            self.busy = False
            try:
                completed(future.result())
            except (collage.CollageError, image_library.LibraryError, ValueError) as exc:
                self.message.set(str(exc))
            except Exception:
                self.message.set("Could not complete the collage. Check your images and available storage.")
            self.update_actions()
        self.window.after(50, poll)

    def preview(self):
        if self.busy or not self.confirmed.get():
            return
        try:
            start, _, _, _ = self.inputs()
        except (ValueError, collage.CollageError):
            return
        self.result = None
        self.draw()
        args = (self.list_id, self.name, start, self.target.get(), self.width.get(), self.height.get(),
                self.pattern.get(), self.spacing.get(), self.fit.get())
        self.message.set("Preparing the 300 DPI collage...")

        def completed(result):
            self.result = result
            self.draw()
            self.message.set(f"Preview ready. {result.upscaled} images need enlargement and may print less sharply."
                             if result.upscaled else "Preview ready. Export the PNG and JPEG when you're happy with the layout.")
        self._run(lambda: collage.render(*args, confirmed=True), completed)

    def save(self):
        if self.busy or self.result is None or not self.confirmed.get():
            return
        destination = choose_destination(self.window)
        if not destination:
            return
        result = self.result
        self.message.set("Saving the print files and source provenance...")

        def completed(folder):
            self.saved_folder = folder
            self.message.set(f"Saved collage.png, collage.jpg and provenance in {folder}")
        self._run(lambda: collage.export(result, destination, confirmed=True,
                                          context_valid=lambda: not self.closed and not self.app.closed), completed)

    def open_folder(self):
        if self.saved_folder is not None:
            try:
                os.startfile(self.saved_folder)
            except OSError:
                self.message.set(f"Open this folder in File Explorer: {self.saved_folder}")

    def close(self):
        if not self.busy:
            self.closed = True
            self.result = None
            self.window.destroy()
            self.browser.window.grab_set()
