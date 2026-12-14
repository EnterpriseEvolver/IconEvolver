"""Quick share for text-only creations."""
import queue
import threading
import tkinter as tk
from tkinter import filedialog, ttk
import webbrowser

from iconpress.clients.windows.itch_setup import SetupGuide

from iconpress.services import itch
from iconpress.services.editing import EditingError


class ShareWindow:
    def __init__(self, editor):
        self.editor = editor
        self.handle = editor.result.handle
        self.busy = False
        self.events = queue.Queue()
        win = self.window = tk.Toplevel(editor.window)
        win.title("Share on itch.io")
        win.transient(editor.window)
        win.grab_set()
        win.protocol("WM_DELETE_WINDOW", self.close)
        box = ttk.Frame(win, padding=18)
        box.pack(fill="both", expand=True)
        ttk.Label(box, text="Add to my icon collection", font=("Segoe UI", 15, "bold")).pack(anchor="w")
        credit, url, exe = itch.defaults()
        self.title = tk.StringVar(win)
        self.credit = tk.StringVar(win, credit)
        self.url = tk.StringVar(win, url)
        self.exe = tk.StringVar(win, exe)
        self.consent = tk.BooleanVar(win)
        self.include = tk.BooleanVar(win)
        self.keywords = tk.StringVar(win)
        self.status = tk.StringVar(win)
        self.controls = []

        def field(label, var, browse=False):
            line = ttk.Frame(box)
            line.pack(fill="x", pady=4)
            ttk.Label(line, text=label, width=18).pack(side="left")
            entry = ttk.Entry(line, textvariable=var, width=43)
            entry.pack(side="left", fill="x", expand=True)
            self.controls.append(entry)
            if browse:
                button = ttk.Button(line, text="Browse", command=self.browse)
                button.pack(side="left", padx=(4, 0))
                self.controls.append(button)
            return entry

        def note(text):
            ttk.Label(box, text=text, wraplength=520, justify="left").pack(anchor="w", pady=5)

        from PIL import Image, ImageTk
        from io import BytesIO
        with Image.open(BytesIO(editor.result.edited_png)) as image:
            image.thumbnail((110, 76))
            self.preview = ImageTk.PhotoImage(image, master=win)
        ttk.Label(box, image=self.preview, compound="left",
                  text="   AI-generated from text  •  " + editor.result.provider).pack(anchor="w", pady=4)
        field("Image title", self.title).focus_set()
        field("Public credit", self.credit)
        opt = ttk.Checkbutton(box, variable=self.include, command=self.toggle_keywords,
                              text="List in Community on this PC (requires project URL, no automatic submission)")
        opt.pack(anchor="w")
        self.controls.append(opt)
        self.tags = field("Keywords (commas)", self.keywords)
        self.toggle_keywords()
        note("Your PNG, title, credit and AI model go in the download. Your prompt stays private. "
             "Anyone can reuse or modify the artwork commercially without credit.")
        ttk.Separator(box).pack(fill="x", pady=6)
        ttk.Label(box, text="One-time setup", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        note("New to itch.io? Start with Guided setup. For manual uploads, save a ZIP. "
             "Use Butler to publish from IconPress.")
        links = ttk.Frame(box)
        links.pack(fill="x")
        self.setup = ttk.Button(links, text="Guided setup", style="Accent.TButton",
                                command=lambda: SetupGuide(win, self.url))
        self.setup.pack(side="left", padx=3)
        self.controls.append(self.setup)
        for label, link in (("itch.io dashboard", "https://itch.io/dashboard"),
                            ("Read CC0", "https://creativecommons.org/publicdomain/zero/1.0/")):
            ttk.Button(links, text=label, command=lambda u=link: webbrowser.open(u)).pack(side="left", padx=3)
        field("Project URL", self.url)
        field("Butler program", self.exe, True)
        note("Use https://artist.itch.io/my-icons. Publishing updates the whole collection from this PC. "
             "Your credit, project and Butler path are remembered locally after upload.")
        check = ttk.Checkbutton(box, variable=self.consent, text="I have permission to share this image and dedicate my rights under CC0.")
        check.pack(anchor="w", pady=5)
        self.controls.append(check)
        note("This dedication is permanent. Other people’s rights may still apply.")
        ttk.Label(box, textvariable=self.status, wraplength=520).pack(anchor="w", pady=4)
        actions = ttk.Frame(box)
        actions.pack(fill="x")
        self.send = ttk.Button(actions, text="Publish to itch.io", style="Accent.TButton", command=self.publish)
        self.send.pack(side="right")
        save = ttk.Button(actions, text="Save single ZIP...", command=lambda: self.publish(local=True))
        save.pack(side="left")
        self.controls.extend([save, self.send])
        self.visit = ttk.Button(actions, text="View project")
        ttk.Button(actions, text="Close", command=self.close).pack(side="left", padx=6)

    def toggle_keywords(self):
        self.tags.configure(state="normal" if self.include.get() else "disabled")

    def close(self):
        if not self.busy:
            self.window.destroy()

    def browse(self):
        path = filedialog.askopenfilename(parent=self.window, title="Choose your trusted Butler installation",
                                          filetypes=[("Butler", "butler.exe")])
        if path:
            self.exe.set(path)

    def publish(self, local=False):
        if self.busy:
            return
        editor = self.editor
        if not editor.valid() or not editor._current_result() or editor.result.handle != self.handle:
            self.status.set("Result changed. Reopen Share from the current image.")
            return
        title, credit, url, exe = (v.get().strip() for v in (self.title, self.credit, self.url, self.exe))
        consent = self.consent.get()
        keywords = self.keywords.get() if self.include.get() else None
        if not title or not credit or not consent:
            self.status.set("Add a title, your public credit and confirm the CC0 dedication.")
            return
        destination = None
        if local:
            destination = filedialog.asksaveasfilename(parent=self.window, defaultextension=".zip",
                                                        initialfile="IconPress-CC0.zip", filetypes=[("ZIP", "*.zip")])
            if not destination:
                return
        self.visit.pack_forget()
        if not local:
            try:
                owner, slug = itch.project(url).split("/")
            except itch.ShareError as exc:
                self.status.set(str(exc))
                return
            self.visit.configure(command=lambda: webbrowser.open(f"https://{owner}.itch.io/{slug}"))
        self.local = local
        self.busy = True
        for control in self.controls:
            control.configure(state="disabled")
        self.status.set("Preparing ZIP…" if local else "Updating your itch.io collection…")

        def work():
            try:
                message = editor.service.share_creation(self.handle, editor.preferences, title, credit, consent,
                    url=url, exe=exe, destination=destination, context_valid=editor.valid, community_keywords=keywords)
                if not local:
                    try:
                        itch.remember(credit, url, exe)
                    except OSError:
                        message += " Could not save settings."
                self.events.put((True, message))
            except (EditingError, itch.ShareError) as exc:
                self.events.put((False, str(exc)))
            except FileExistsError:
                self.events.put((False, "Choose a new ZIP filename. Existing files are preserved."))
            except Exception:
                self.events.put((False, "Could not confirm completion. Check disk space and the itch.io project."))

        threading.Thread(target=work, daemon=True).start()
        self.window.after(80, self.poll)

    def poll(self):
        try:
            success, message = self.events.get_nowait()
        except queue.Empty:
            self.window.after(80, self.poll)
            return
        self.busy = False
        for control in self.controls:
            control.configure(state="normal")
        if success:
            self.consent.set(False)
            self.include.set(False)
            self.keywords.set("")
            if not self.local:
                self.visit.pack(side="left", padx=6)
        self.toggle_keywords()
        self.status.set(message)
