"""Private file workflow. Only local styles and an internal export are available."""

from io import BytesIO
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk

from PIL import Image, ImageTk

from iconpress.clients.windows.export_options import choose_destination, show_saved
from iconpress.services.internal_image import InternalEditor, InternalError, Options, STATEMENT, STYLES


def choose_image(app):
    if app.busy or app.editing_active:
        return
    if app.session.preferences.intended_use == "brand":
        app.status.set("Brand identity requires separate review. Editing is disabled.")
        return
    path = filedialog.askopenfilename(
        parent=app.root, title="Import an image for private or internal use",
        filetypes=[("PNG or JPEG", "*.png *.jpg *.jpeg"), ("All files", "*.*")])
    if path:
        return InternalWindow(app, Path(path))


class InternalWindow:
    def __init__(self, app, path):
        self.app = app
        self.editor = None
        self.busy = False
        self.closed = False
        self.applied = None
        win = self.window = tk.Toplevel(app.root)
        win.title("IconPress  /  Import image")
        win.transient(app.root)
        win.protocol("WM_DELETE_WINDOW", self.close)
        win.grab_set()
        panel = ttk.Frame(win, padding=20)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="Private image editor", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(panel, text="Local processing only. No AI upload, sharing or fees. Your original file stays unchanged.").pack(
            anchor="w", pady=(2, 12))
        row = ttk.Frame(panel)
        row.pack(fill="x")
        self.images = []
        for title in ("Original", "Edited icon"):
            column = ttk.LabelFrame(row, text=title, padding=6)
            column.pack(side="left", padx=4)
            area = tk.Frame(column, width=330, height=240, bg="#d6e4eb")
            area.pack()
            area.pack_propagate(False)
            label = tk.Label(area, text="Loading..." if not self.images else "Apply changes to preview",
                             bg="#d6e4eb", fg="#284153")
            label.pack(fill="both", expand=True)
            self.images.append(label)
        self.details = tk.StringVar(win)
        ttk.Label(panel, textvariable=self.details, wraplength=680).pack(anchor="w", pady=6)
        fields = ttk.Frame(panel)
        fields.pack(fill="x")
        for i in (0, 1):
            fields.columnconfigure(i, weight=1, uniform="fields")
        self.owner = tk.StringVar(win)
        self.reference = tk.StringVar(win)
        self.confirmed = tk.BooleanVar(win)
        self.controls = []
        for i, (name, var) in enumerate((("Owner or organization", self.owner),
                                         ("Permission reference (optional)", self.reference))):
            ttk.Label(fields, text=name).grid(row=0, column=i, sticky="w")
            entry = ttk.Entry(fields, textvariable=var)
            entry.grid(row=1, column=i, sticky="ew", padx=(0, 10), pady=3)
            self.controls.append(entry)
        self.consent = ttk.Checkbutton(panel, text=STATEMENT, variable=self.confirmed)
        self.consent.pack(anchor="w", pady=5)
        self.controls.append(self.consent)
        choices = ttk.Frame(panel)
        choices.pack(fill="x", pady=5)
        self.style = tk.StringVar(win, STYLES[0])
        self.rotation = tk.StringVar(win, "0")
        self.grayscale = tk.BooleanVar(win)
        for name, var, values, width in (("Style", self.style, STYLES, 18),
                                         ("Rotate clockwise", self.rotation, ("0", "90", "180", "270"), 5)):
            ttk.Label(choices, text=name).pack(side="left")
            box = ttk.Combobox(choices, textvariable=var, values=values, width=width, state="readonly")
            box.pack(side="left", padx=(6, 16))
            self.controls.append(box)
        gray = ttk.Checkbutton(choices, text="Grayscale", variable=self.grayscale)
        gray.pack(side="left")
        self.controls.append(gray)
        ttk.Label(panel, text="Exports a 1024 px PNG, Windows ICO and your permission record. "
                  "No public license is issued. Keep the folder internal.", wraplength=680).pack(anchor="w", pady=5)
        self.message = tk.StringVar(win, "Checking image...")
        ttk.Label(panel, textvariable=self.message, wraplength=680, foreground="#0b5753").pack(anchor="w", pady=5)
        buttons = ttk.Frame(panel)
        buttons.pack(fill="x")
        self.apply_button = ttk.Button(buttons, text="Apply changes", command=self.apply)
        self.apply_button.pack(side="left")
        self.save_button = ttk.Button(buttons, text="Save internal copy...", style="Accent.TButton", command=self.save)
        self.save_button.pack(side="left", padx=8)
        self.done = ttk.Button(buttons, text="Close", command=self.close)
        self.done.pack(side="right")
        for var in (self.owner, self.reference, self.confirmed, self.style, self.rotation, self.grayscale):
            var.trace_add("write", self._changed)
        prefs = app.session.preferences
        self._run(lambda: InternalEditor(path, prefs, app.service.policy_loader), self._loaded)

    def _show(self, index, png):
        with Image.open(BytesIO(png)) as image:
            image.thumbnail((330, 240), Image.Resampling.LANCZOS)
            label = self.images[index]
            label.photo = ImageTk.PhotoImage(image, master=self.window)
            label.configure(image=label.photo, text="")

    def _loaded(self, editor):
        self.editor = editor
        self._show(0, editor.preview)
        self.details.set(f"{editor.size[0]} x {editor.size[1]} pixels. Fit preserves the whole image. "
                         "Other styles crop the center.")
        self.message.set("Enter the owner and confirm your permission to enable editing.")
        self.controls[0].focus_set()

    def _inputs(self):
        return (self.owner.get(), self.reference.get(), self.confirmed.get(),
                Options(self.style.get(), int(self.rotation.get()), self.grayscale.get()))

    def _changed(self, *_):
        if self.applied is not None:
            self.applied = None
            self.images[1].configure(image="", text="Apply changes to preview")
            self.images[1].photo = None
            self.message.set("Apply the updated settings before saving.")
        self._controls()

    def _controls(self):
        ready = self.editor is not None and not self.busy
        for widget in self.controls:
            widget.state(["!disabled" if ready else "disabled"])
        self.apply_button.state(["!disabled" if ready and self.confirmed.get() and self.owner.get().strip() else "disabled"])
        self.save_button.state(["!disabled" if ready and self.applied is not None else "disabled"])
        self.done.state(["disabled" if self.busy else "!disabled"])

    def _run(self, task, success):
        self.busy = True
        self._controls()
        future = self.app.executor.submit(task)

        def poll():
            if self.closed:
                return
            if not future.done():
                self.window.after(50, poll)
                return
            self.busy = False
            try:
                value = future.result()
            except InternalError as exc:
                self.message.set(str(exc))
                if not self.editor:
                    self.images[0].configure(text="Image unavailable")
            except Exception:
                self.message.set("Could not complete this operation. Check the file or destination and try again.")
            else:
                success(value)
            if not self.closed:
                self._controls()
        self.window.after(50, poll)

    def apply(self):
        if self.busy or not self.editor:
            return
        self._changed()
        inputs = self._inputs()
        self.message.set("Applying changes on this PC...")

        def show(png):
            if inputs == self._inputs():
                self._show(1, png)
                self.applied = inputs
                self.message.set("Review the icon before saving.")
        self._run(lambda: self.editor.apply(*inputs), show)

    def save(self):
        if self.busy or not self.applied or self.applied != self._inputs():
            return
        destination = choose_destination(self.window)
        if not destination:
            return
        self.message.set("Saving a new internal folder...")

        def saved(folder):
            self.message.set("Saved the internal copy.")
            self.close()
            show_saved(self.app.root, folder)
        self._run(lambda: self.editor.export(destination, context_valid=lambda: not self.app.closed), saved)

    def close(self):
        if not self.busy and not self.closed:
            self.closed = True
            self.editor = None
            self.window.destroy()
