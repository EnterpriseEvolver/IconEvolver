"""Private file workflow. Local editing and explicitly authorized AI requests."""

from io import BytesIO
from pathlib import Path
import tkinter as tk
from iconevolver.clients.windows.activity import Activity
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from iconevolver.clients.windows.export_options import choose_destination, show_saved
from iconevolver.clients.windows.provider_setup import GOOGLE_IMAGE_MODELS, OPENAI_IMAGE_MODELS
from iconevolver.domain.editing import ImageEditConfig
from iconevolver.domain.intent import bounded_text
from iconevolver.services.image_library import LibraryError
from iconevolver.services.internal_image import InternalEditor, InternalError, Options, STATEMENT, STYLES


def choose_image(app):
    if app.busy or app.editing_active:
        return
    if app.session.preferences.intended_use == "brand":
        app.footer_error("Brand identity requires separate review. Editing is disabled.", "Image import")
        return
    path = filedialog.askopenfilename(
        parent=app.root, title="Import an image for private or internal use",
        filetypes=[("PNG or JPEG", "*.png *.jpg *.jpeg"), ("All files", "*.*")])
    if path:
        return InternalWindow(app, Path(path))


class InternalWindow:
    def __init__(self, app, path, parent=None):
        self.parent = parent
        self.app = app
        self.editor = None
        self.busy = False
        self.closed = False
        self.applied = None
        win = self.window = tk.Toplevel(app.root)
        self.activity = Activity(win)
        win.title("IconEvolver  /  Import image")
        win.transient(parent.window if parent else app.root)
        win.protocol("WM_DELETE_WINDOW", self.close)
        win.grab_set()
        panel = ttk.Frame(win, padding=12)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="Private image editor", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(panel, text="Enter the owner and confirm permission, then click Apply changes. "
                  "AI edit becomes available for the preview and asks before each paid upload.",
                  wraplength=680).pack(anchor="w", pady=(2, 4))
        row = ttk.Frame(panel)
        row.pack(fill="x")
        self.images = []
        for title in ("Original", "Edited icon"):
            column = ttk.LabelFrame(row, text=title, padding=6)
            column.pack(side="left", padx=4)
            area = tk.Frame(column, width=330, height=174, bg="#d6e4eb")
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
        self.consent.pack(anchor="w", pady=3)
        self.controls.append(self.consent)
        choices = ttk.Frame(panel)
        choices.pack(fill="x", pady=3)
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
        reset = ttk.Button(choices, text="Reset", command=lambda: self.set_options(Options()))
        reset.pack(side="right")
        self.controls.append(reset)
        sliders = ttk.Frame(panel)
        sliders.pack(fill="x")
        self.adjustments = {}
        for index, (key, title, low, high) in enumerate((
                ("zoom", "Zoom", 100, 300), ("horizontal", "Horizontal", 0, 100),
                ("vertical", "Vertical", 0, 100), ("brightness", "Brightness", 0, 200),
                ("contrast", "Contrast", 0, 200))):
            row, col = divmod(index, 3)
            var = self.adjustments[key] = tk.IntVar(win, getattr(Options(), key))
            ttk.Label(sliders, text=title).grid(row=row, column=col*3, sticky="w")
            scale = tk.Scale(sliders, variable=var, orient="horizontal", from_=low, to=high,
                             showvalue=False, highlightthickness=0, length=122, sliderlength=18)
            scale.grid(row=row, column=col*3+1, padx=4, sticky="ew")
            ttk.Label(sliders, textvariable=var, width=4).grid(row=row, column=col*3+2)
            self.controls.append(scale)
        ttk.Label(panel, text="Save draft keeps a local copy including metadata and settings. "
                  "Save internal copy exports PNG, ICO and a permission record. No public license is issued.",
                  wraplength=680).pack(anchor="w", pady=3)
        self.message = tk.StringVar(win, "Checking image...")
        ttk.Label(panel, textvariable=self.message, wraplength=680, foreground="#0b5753").pack(anchor="w", pady=3)
        buttons = ttk.Frame(panel)
        buttons.pack(fill="x")
        self.apply_button = ttk.Button(buttons, text="Apply changes", command=self.apply)
        self.apply_button.pack(side="left")
        self.ai_button = ttk.Button(buttons, text="AI edit...", command=self.ai_dialog)
        self.ai_button.pack(side="left", padx=8)
        self.draft_button = ttk.Button(buttons, text="Save draft", command=self.save_draft)
        self.draft_button.pack(side="left")
        self.save_button = ttk.Button(buttons, text="Save internal copy...", style="Accent.TButton", command=self.save)
        self.save_button.pack(side="left", padx=8)
        self.done = ttk.Button(buttons, text="Close", command=self.close)
        self.done.pack(side="right")
        for var in (self.owner, self.reference, self.confirmed, self.style, self.rotation, self.grayscale, *self.adjustments.values()):
            var.trace_add("write", self._changed)
        prefs = app.session.preferences
        if isinstance(path, InternalEditor):
            self._loaded(path)
            self.confirmed.set(True)
            self.message.set(f"AI result from {path.ai.provider} ({path.ai.reported_model or 'model not reported'}). "
                             "Apply changes to preview or save a new draft.")
        else:
            self._run(lambda: InternalEditor(path, prefs, app.service.policy_loader), self._loaded)

    def _show(self, index, png):
        with Image.open(BytesIO(png)) as image:
            image.thumbnail((330, 174), Image.Resampling.LANCZOS)
            label = self.images[index]
            label.photo = ImageTk.PhotoImage(image, master=self.window)
            label.configure(image=label.photo, text="")

    def _loaded(self, editor):
        self.editor = editor
        self._show(0, editor.preview)
        self.window.title("IconEvolver  /  " + editor.name[:80])
        details = f"{editor.size[0]} x {editor.size[1]} pixels. Zoom to crop. Horizontal and vertical move the crop within the image."
        if editor.source_container == "MPO":
            details += " This JPEG contains multiple pictures. The primary photograph was selected."
        self.details.set(details)
        owner, reference, options = editor.settings
        self.owner.set(owner)
        self.reference.set(reference)
        self.confirmed.set(False)
        self.set_options(options)
        self.draft_button.configure(text="Update draft" if editor.draft_key else "Save draft")
        self.message.set("Enter the owner and confirm permission, then click Apply changes to enable AI edit.")
        self.controls[0].focus_set()

    def set_options(self, options):
        self.style.set(options.style)
        self.rotation.set(str(options.rotation))
        self.grayscale.set(options.grayscale)
        for key, var in self.adjustments.items():
            var.set(getattr(options, key))

    def _inputs(self):
        return (self.owner.get(), self.reference.get(), self.confirmed.get(),
                Options(self.style.get(), int(self.rotation.get()), self.grayscale.get(),
                        **{key: var.get() for key, var in self.adjustments.items()}))

    def _changed(self, *_):
        if self.applied is not None:
            self.applied = None
            self.images[1].configure(image="", text="Apply changes to preview")
            self.images[1].photo = None
        if self.editor and not self.busy:
            self.message.set("Click Apply changes to preview your edits and enable AI edit."
                             if self.confirmed.get() and self.owner.get().strip()
                             else "Enter the owner and confirm permission, then click Apply changes to enable AI edit.")
        self._controls()

    def _controls(self):
        ready = self.editor is not None and not self.busy
        for widget in self.controls:
            if isinstance(widget, tk.Scale):
                widget.configure(state="normal" if ready else "disabled")
            else:
                widget.state(["!disabled" if ready else "disabled"])
        self.draft_button.state(["!disabled" if ready else "disabled"])
        self.ai_button.state(["!disabled" if ready and self.applied is not None else "disabled"])
        self.apply_button.state(["!disabled" if ready and self.confirmed.get() and self.owner.get().strip() else "disabled"])
        self.save_button.state(["!disabled" if ready and self.applied is not None else "disabled"])
        self.done.state(["disabled" if self.busy else "!disabled"])

    def _run(self, task, success, *, message='Working…'):
        self.activity.set(True, message)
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
            self.activity.set(False)
            try:
                value = future.result()
            except (InternalError, LibraryError) as exc:
                self.message.set(str(exc))
                if not self.editor:
                    self.images[0].configure(text="Image unavailable")
                    messagebox.showerror("Image import failed", str(exc), parent=self.window)
            except Exception:
                message = "Could not complete this operation. Check the file or destination and try again."
                self.message.set(message)
                if not self.editor:
                    self.images[0].configure(text="Image unavailable")
                    messagebox.showerror("Image import failed", message, parent=self.window)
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

    def save_draft(self):
        if self.busy or not self.editor:
            return
        owner, ref, _, options = self._inputs()

        def saved(key):
            self.draft_button.configure(text="Update draft")
            self.message.set("Saved on this PC. Open My images to resume editing.")
        self._run(lambda: self.editor.save_draft(owner, ref, options), saved)

    def ai_dialog(self):
        if self.busy or not self.applied or self.applied != self._inputs():
            return
        dialog = tk.Toplevel(self.window)
        dialog.transient(self.window)
        dialog.title("AI edit  /  Private image")
        dialog.grab_set()
        panel = ttk.Frame(dialog, padding=16)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="Edit the right-hand preview with AI", font=("Segoe UI", 14, "bold")).pack(anchor="w")
        ttk.Label(panel, text="Only the edited icon and prompt go to the selected provider. "
                  "The result opens separately. Your current edit stays open.",
                  wraplength=490).pack(anchor="w", pady=6)
        row = ttk.Frame(panel)
        row.pack(fill="x")
        provider = ttk.Combobox(row, values=("Google", "OpenAI"), state="readonly", width=10)
        provider.current(0)
        provider.pack(side="left")
        model = ttk.Combobox(row, values=GOOGLE_IMAGE_MODELS, width=37)
        model.set(self.app.image_model or GOOGLE_IMAGE_MODELS[0])
        model.pack(side="left", padx=8)

        def switch(event):
            model.configure(values=GOOGLE_IMAGE_MODELS if provider.current() == 0 else OPENAI_IMAGE_MODELS)
            model.current(0)
        provider.bind("<<ComboboxSelected>>", switch)
        ttk.Label(panel, text="Describe the change. Avoid secrets and sensitive details.").pack(anchor="w", pady=(10, 3))
        prompt = ttk.Entry(panel, width=70)
        prompt.pack(fill="x")
        prompt.focus_set()
        status = ttk.Label(panel, text="Review company policy and provider terms before uploading.")
        status.pack(anchor="w", pady=8)

        def close():
            dialog.destroy()
            self.window.grab_set()

        def submit():
            try:
                config = ImageEditConfig(provider.get().lower(), model.get().strip())
                text = bounded_text(prompt.get(), 1000)
            except ValueError:
                status.configure(text="Choose a valid model and enter a prompt of 1 to 1000 characters.")
                return
            consent = messagebox.askyesno("Authorize one paid upload?",
                f"Do you have permission to send the edited preview and prompt to {provider.get()} "
                f"({config.model}) for this request? Charges may apply.\n\nChoose Yes to upload now.",
                parent=dialog, default="no")
            if consent:
                close()
                self.request_ai(text, config, consent)

        dialog.protocol("WM_DELETE_WINDOW", close)
        ttk.Button(panel, text="Review upload...", command=submit, style="Accent.TButton").pack(side="left")
        ttk.Button(panel, text="Cancel", command=close).pack(side="right")

    def request_ai(self, prompt, config, consent):
        if not consent or self.busy or not self.applied or self.applied != self._inputs():
            return
        self.message.set("Requesting one AI edit...")

        def received(editor):
            self.message.set("AI result opened separately. Your current edit is unchanged.")
            InternalWindow(self.app, editor, parent=self)

        self._run(lambda: self.editor.edit_with_ai(self.app.edit_service, prompt, config,
                  upload_confirmed=consent, context_valid=lambda: not self.app.closed and not self.closed), received,
                  message='Waiting for AI image edit…')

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
            if self.parent and not self.parent.closed:
                self.parent.window.grab_set()
