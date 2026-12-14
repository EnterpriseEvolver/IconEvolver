"""Quick share for text-only creations."""
from hashlib import sha256
from pathlib import Path
import queue
import re
import threading
import tkinter as tk
from tkinter import filedialog, ttk
import webbrowser

from iconpress.clients.windows.itch_setup import SetupGuide

from iconpress.services import itch
from iconpress.services.editing import EditingError


# Only public, generic visual terms can be inferred automatically. Never copy
# arbitrary prompt text, names, numbers or instructions into public fields.
VISUAL_WORDS = frozenset("""
animal animals bird birds dog dogs puppy cat cats kitten fish bear panda horse fox wolf
rabbit lion tiger turtle dragon robot astronaut detective wizard knight pirate superhero
cartoon comic illustration drawing painting watercolor sketch pixel art retro vintage
funny silly whimsical cute happy sad sleepy smiling dancing flying running jumping playing
poker cards handstand guitar piano book hat glasses magnifying glass space moon stars sun
blue green yellow red black white orange purple pink golden sky forest mountain mountains
ocean beach snow garden flower tree city street castle house car train airplane ship rocket
coffee tea apple banana cake pizza computer camera music heart icon logo abstract
""".split())


def suggested_title(prompt, image_id):
    words = re.findall(r"[^\W_]+", prompt.casefold())
    safe = [w for w in words if w in VISUAL_WORDS]
    return " ".join(list(dict.fromkeys(safe))[:6]).title() or "IconPress " + image_id


class ShareWindow:
    def __init__(self, editor):
        self.editor = editor
        self.handle = editor.result.handle
        self.license_text = editor.service.creation_license(self.handle, editor.preferences, editor.valid)
        self.busy = False
        self.events = queue.Queue()
        win = self.window = tk.Toplevel(editor.window)
        win.title("Share on itch.io")
        win.transient(editor.window)
        win.grab_set()
        win.protocol("WM_DELETE_WINDOW", self.close)
        box = self.form = ttk.Frame(win, padding=14)
        box.pack(fill="both", expand=True)
        wrap = max(520, win.winfo_pixels("5.4i"))
        self.projects = itch.projects()
        url = next(iter(self.projects), "")
        self.image_id = sha256(editor.result.edited_png).hexdigest()[:8]
        self.title = tk.StringVar(win, suggested_title(editor.prompt.get(), self.image_id))
        self.credit = tk.StringVar(win, self.projects.get(url, ""))
        self.last_credit = self.credit.get()
        self.url = tk.StringVar(win, url)
        self.exe = tk.StringVar(win, itch.find_butler())
        self.manual = tk.BooleanVar(win, False)
        self.consent = tk.BooleanVar(win)
        self.include = tk.BooleanVar(win, True)
        self.last_tags = itch.keywords(self.title.get())
        self.keywords = tk.StringVar(win, self.last_tags)
        self.status = tk.StringVar(win)
        self.controls = []

        def field(label, var, action=None):
            line = ttk.Frame(box)
            line.pack(fill="x", pady=4)
            ttk.Label(line, text=label, width=18).pack(side="left")
            if var is self.url:
                entry = ttk.Combobox(line, textvariable=var, values=list(self.projects), width=33)
            else:
                entry = ttk.Entry(line, textvariable=var, width=32)
            entry.pack(side="left", fill="x", expand=True)
            self.controls.append(entry)
            if action:
                button = ttk.Button(line, text=action[0], command=action[1])
                button.pack(side="left", padx=(4, 0))
                self.controls.append(button)
            return entry

        def note(text):
            ttk.Label(box, text=text, wraplength=wrap, justify="left").pack(anchor="w", pady=2)

        from PIL import Image, ImageTk
        from io import BytesIO
        with Image.open(BytesIO(editor.result.edited_png)) as image:
            image.thumbnail((84, 56))
            self.preview = ImageTk.PhotoImage(image, master=win)
        header = ttk.Frame(box)
        header.pack(fill="x", pady=(0, 4))
        ttk.Label(header, image=self.preview).pack(side="left", padx=(0, 12))
        ttk.Label(header, text="Share your artwork", font=("Segoe UI", 14, "bold")).pack(anchor="w")
        ttk.Label(header, text="AI-generated from text with " + editor.result.provider).pack(anchor="w")
        route = ttk.Frame(box)
        route.pack(fill="x", pady=6)
        for value, label in ((True, "Share with people on itch.io"), (False, "Save ZIP only")):
            option = ttk.Radiobutton(route, text=label, variable=self.include, value=value)
            option.pack(side="left", padx=(0, 16))
            self.controls.append(option)
        title_field = field("Image title", self.title)
        title_field.focus_set()
        title_field.select_range(0, "end")
        self.title.trace_add("write", self.title_changed)
        self.picker = field("itch.io project", self.url, ("Remember", self.remember_project))
        self.project_row = self.picker.master
        self.url.trace_add("write", self.project_changed)
        self.picker.bind("<<ComboboxSelected>>", self.select_project)
        field("Public name / alias", self.credit)
        self.tags = field("Search keywords", self.keywords)
        note("Review suggested prompt words before sharing. Keywords help you search on this PC.")
        ttk.Separator(box).pack(fill="x", pady=5)
        self.upload_hint = tk.StringVar(win)
        ttk.Label(box, textvariable=self.upload_hint, wraplength=wrap, justify="left").pack(anchor="w", pady=4)
        links = ttk.Frame(box)
        links.pack(fill="x")
        self.setup = ttk.Button(links, text="Project help", command=self.project_help)
        self.setup.pack(side="left")
        self.controls.append(self.setup)
        self.tool_button = ttk.Button(links, text="Direct upload setup", command=self.upload_setup)
        self.tool_button.pack(side="left", padx=4)
        self.controls.append(self.tool_button)
        self.manual_choice = ttk.Checkbutton(links, text="Upload in browser", variable=self.manual)
        self.manual.trace_add("write", self.update_uploader)
        self.controls.append(self.manual_choice)
        ttk.Separator(box).pack(fill="x", pady=5)
        license_bar = ttk.Frame(box)
        license_bar.pack(fill="x")
        ttk.Label(license_bar, text="Proposed license for this image", font=("Segoe UI", 11, "bold")).pack(side="left")
        self.copy = ttk.Button(license_bar, text="Copy license", command=self.copy_license)
        self.copy.pack(side="right")
        self.controls.append(self.copy)
        note(self.license_text)
        check = ttk.Checkbutton(box, variable=self.consent, text="I can share this image and permanently dedicate my rights under CC0.")
        check.pack(anchor="w", pady=5)
        self.controls.append(check)
        ttk.Label(box, textvariable=self.status, wraplength=wrap).pack(anchor="w", pady=4)
        actions = ttk.Frame(box)
        actions.pack(fill="x")
        self.send = ttk.Button(actions, style="Accent.TButton", command=self.proceed)
        self.send.pack(side="right")
        self.controls.append(self.send)
        self.exe.trace_add("write", self.update_uploader)
        self.include.trace_add("write", self.update_uploader)
        self.update_uploader()
        for value in (self.title, self.credit, self.keywords, self.include, self.exe, self.manual):
            value.trace_add("write", lambda *_: self.consent.set(False))
        ttk.Button(actions, text="Cancel", command=self.close).pack(side="left")

    def proceed(self):
        if self.direct_upload:
            if not itch.valid_tool(self.exe.get()):
                self.consent.set(False)
                self.update_uploader()
                self.status.set("Uploader unavailable. Review the browser upload steps.")
                return
            self.publish()
        else:
            self.publish(local=True)

    def open_dashboard(self):
        try:
            if webbrowser.open("https://itch.io/dashboard"):
                return
        except (OSError, webbrowser.Error):
            pass
        self.status.set("Open https://itch.io/dashboard in your browser.")

    def title_changed(self, *_):
        if self.keywords.get() == self.last_tags:
            self.last_tags = itch.keywords(self.title.get())
            self.keywords.set(self.last_tags)

    def project_changed(self, *_):
        self.consent.set(False)
        self.status.set("")
        if self.credit.get() and self.credit.get() != self.last_credit:
            return
        try:
            url = itch.project_url(self.url.get())
            self.last_credit = self.projects.get(url, itch.project(url).split("/")[0][:60])
        except itch.ShareError:
            self.last_credit = ""
        self.credit.set(self.last_credit)

    def select_project(self, *_):
        if self.url.get() in self.projects:
            self.last_credit = self.projects[self.url.get()]
            self.credit.set(self.last_credit)

    def remember_project(self):
        try:
            url = itch.project_url(self.url.get())
            key = self.editor.service.credentials.get(self.editor.result.provider)
            if key and (key in self.credit.get() or key in url):
                self.status.set("Remove the API key from the sharing fields.")
                return
            itch.remember(self.credit.get(), url, self.exe.get())
            self.projects = itch.projects()
            self.picker.configure(values=list(self.projects))
            self.url.set(url)
            self.select_project()
            self.status.set("Project and public name saved on this PC.")
        except itch.ShareError as exc:
            self.status.set(str(exc))
        except ValueError:
            self.status.set("Enter a public name of 1 to 60 characters.")
        except OSError:
            self.status.set("Could not save the project on this PC.")

    def open_setup(self):
        return SetupGuide(self.window, self.url, self.exe)

    def project_help(self):
        guide = self.open_setup()
        guide.tabs.select(2)

    def upload_setup(self):
        guide = self.open_setup()
        guide.tabs.select(3)

    def update_uploader(self, *_):
        sharing = self.include.get()
        for widget in (*self.project_row.winfo_children()[1:], self.tags, self.tool_button, self.manual_choice, self.setup):
            widget.configure(state="normal" if sharing else "disabled")
        self.status.set("")
        ready = itch.valid_tool(self.exe.get())
        if ready and sharing:
            self.manual_choice.pack(side="left")
        else:
            self.manual_choice.pack_forget()
        if not sharing:
            action = "Save ZIP only..."
            hint = "Local copy only. No website opens, nothing is uploaded and no Community entry is created."
        elif ready and not self.manual.get():
            action = "Upload collection to itch.io"
            hint = ("Butler will upload the whole collection to the selected project. "
                    "On a public project, people may see the update immediately. Check visibility afterward.")
        else:
            action = "Save ZIP & open itch.io..."
            hint = ("1. Save the ZIP here.   2. Upload it in your itch.io dashboard.   3. Check Public and Save. "
                    "Saving a ZIP alone does not upload it.")
        self.direct_upload = sharing and ready and not self.manual.get()
        self.send.configure(text=action)
        self.upload_hint.set(hint)

    def copy_license(self):
        editor = self.editor
        if not editor._current_result() or editor.result.handle != self.handle:
            self.status.set("Result changed. Reopen Share from the current image.")
            return
        try:
            notice = editor.service.creation_license(self.handle, editor.preferences, editor.valid)
            self.window.clipboard_clear()
            self.window.clipboard_append(notice)
            self.status.set("License copied. Paste it in the itch.io description.")
        except EditingError as exc:
            self.status.set(str(exc))
        except tk.TclError:
            self.status.set("Clipboard unavailable. Try again.")

    def close(self):
        if not self.busy:
            self.window.destroy()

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
        if not self.include.get():
            url = ""
        if self.include.get() and not url:
            self.status.set("Choose a project or paste its public URL. Use Project help to create one.")
            return
        if not title or not credit:
            self.status.set("Enter an image title and public name, such as your itch.io username.")
            return
        if not consent:
            self.status.set("Review CC0 and tick the permission box to continue.")
            return
        if not local or keywords is not None:
            try:
                url = itch.project_url(url)
            except itch.ShareError as exc:
                self.status.set(str(exc))
                return
        destination = None
        if local:
            destination = filedialog.asksaveasfilename(parent=self.window, defaultextension=".zip",
                                                        initialfile=(re.sub(r"[^a-zA-Z0-9]+", "-", title).strip("-")[:45] or "IconPress")
                                                        + f"-{self.image_id}-CC0.zip", filetypes=[("ZIP", "*.zip")])
            if not destination:
                return
        self.destination, self.target = destination, url
        self.busy = True
        for control in self.controls:
            control.configure(state="disabled")
        self.status.set("Preparing ZIP…" if local else "Updating your itch.io collection…")

        def work():
            try:
                message = editor.service.share_creation(self.handle, editor.preferences, title, credit, consent,
                    url=url, exe=exe, destination=destination, context_valid=editor.valid, community_keywords=keywords)
                if url:
                    try:
                        itch.remember(credit, url, exe)
                    except (itch.ShareError, ValueError):
                        message += " Project address was not saved."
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
        if not success:
            self.consent.set(False)
            self.update_uploader()
            self.status.set(message)
            return
        self.consent.set(False)
        self.show_result(message)

    def show_result(self, message):
        self.status.set("")
        self.form.pack_forget()
        win = self.window
        panel = ttk.Frame(win, padding=20)
        panel.pack(fill="both", expand=True)
        wrap = max(480, win.winfo_pixels("5i"))

        def line(text, heading=False):
            ttk.Label(panel, text=text, wraplength=wrap, justify="left",
                      font=("Segoe UI", 14 if heading else 10, "bold" if heading else "normal")
                      ).pack(anchor="w", pady=5)

        heading = "ZIP saved on this PC" if self.destination else "Upload accepted by itch.io"
        if self.destination and self.target:
            heading = "ZIP saved. Upload still needed."
        self.heading = heading
        line(heading, True)
        line(message)
        if self.target:
            line("Project: " + self.target)
        if self.destination:
            line(str(self.destination))
            ttk.Button(panel, text="Copy ZIP path", command=self.copy_path).pack(anchor="w")
        if self.target:
            if self.destination:
                line("1. In the dashboard, click Edit on this project. Under Uploads, choose Upload files.")
                line("2. Paste the ZIP path in the file picker. Choose Graphical assets and wait for Success.")
            else:
                line("Wait for processing. Verify that the new download appears on the project page.")
            line("Review the description, CC0 and AI disclosure. To share, select Public and Save. "
                 "Check the download from a signed-out browser. IconPress cannot verify visibility.")
            if "Listed in Community" in message:
                line("To propose this for the shared IconPress catalog, use Save listing for review in Community.")
        ttk.Label(panel, textvariable=self.status, wraplength=wrap, justify="left").pack(anchor="w", pady=8)
        buttons = ttk.Frame(panel)
        buttons.pack(fill="x")
        if self.target:
            ttk.Button(buttons, text="Open dashboard", style="Accent.TButton",
                       command=self.open_dashboard).pack(side="left")
            ttk.Button(buttons, text="View project", command=lambda: webbrowser.open(self.target)).pack(side="left", padx=5)
            ttk.Button(buttons, text="Copy license", command=self.copy_license).pack(side="left")
        ttk.Button(buttons, text="Done", command=self.close).pack(side="right")
        if self.destination and self.target:
            self.open_dashboard()

    def copy_path(self):
        try:
            self.window.clipboard_clear()
            self.window.clipboard_append(str(Path(self.destination)))
            self.status.set("ZIP path copied. Paste it in the itch.io file picker.")
        except tk.TclError:
            self.status.set("Clipboard unavailable. Use the path shown above.")
