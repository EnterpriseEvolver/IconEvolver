"""User-driven setup. Account details and verification stay in the browser."""
import tkinter as tk
from tkinter import ttk
import webbrowser

from iconpress.services import itch


class SetupGuide:
    def __init__(self, parent, project_url=None):
        self.parent = parent
        self.project_url = project_url
        win = self.window = tk.Toplevel(parent)
        win.title("Set up itch.io sharing")
        win.transient(parent)
        win.protocol("WM_DELETE_WINDOW", self.close)
        win.bind("<Escape>", lambda _: self.close())
        box = ttk.Frame(win, padding=18)
        box.pack(fill="both", expand=True)
        ttk.Label(box, text="Share on itch.io", font=("Segoe UI", 17, "bold")).pack(anchor="w")
        ttk.Label(box, text="Only publishing requires an account. You can browse or save a ZIP anytime.").pack(
            anchor="w", pady=(2, 12))
        tabs = self.tabs = ttk.Notebook(box)
        tabs.pack(fill="both", expand=True)

        def page(label):
            frame = ttk.Frame(tabs, padding=14)
            tabs.add(frame, text=label)
            return frame

        def note(frame, text):
            ttk.Label(frame, text=text, wraplength=490, justify="left").pack(anchor="w", pady=(0, 10))

        def link(frame, label, url):
            button = ttk.Button(frame, text=label, command=lambda: self.open(url))
            button.pack(anchor="w", pady=(0, 10))
            return button

        account = page("1  Account")
        note(account, "Choose a public username. On itch.io, enter your email and password and select "
             "the option to distribute content. Review the terms before registering.")
        self.register = link(account, "Register on itch.io", "https://itch.io/register")
        note(account, "Already registered? Sign in if needed. If your email is verified, skip to Project.")
        link(account, "Sign in", "https://itch.io/login")
        note(account, "Complete any human checks in your regular browser. Keep this guide open. "
             "IconPress never needs your password, email link or verification code.")
        ttk.Button(account, text="Human checks repeating?", command=lambda: tabs.select(1)).pack(anchor="w")

        verify = page("2  Verify email")
        note(verify, "Open the message from itch.io and follow its verification link before uploading. "
             "If it is missing, check spam and confirm the email address in your itch.io account.")
        note(verify, "If the browser keeps asking whether you are human, use an updated browser with "
             "JavaScript and cookies enabled for itch.io. Stay in the same browser profile. "
             "If the problem continues, contact itch.io support.")
        link(verify, "Contact itch.io support", "https://itch.io/support")
        note(verify, "Return here when ready. These steps are a guide. IconPress cannot see your account status.")

        project = page("3  Project")
        note(project, "From your dashboard, create a project or open an existing asset pack. "
             "For a new pack, choose Game assets, No payments and Draft. Add a title and cover.")
        link(project, "Open dashboard", "https://itch.io/dashboard")
        note(project, "Disclose AI graphics and describe the artwork and CC0 terms. Save the draft. "
             "Use View page to find the project address. Leave out any private sharing key.")
        self.address = tk.StringVar(win, project_url.get() if project_url is not None else "")
        if project_url is not None:
            note(project, "Optional project URL for your sharing form (https://artist.itch.io/my-icons)")
            ttk.Entry(project, textvariable=self.address).pack(fill="x")
            ttk.Button(project, text="Use this project", command=self.use_project).pack(anchor="w", pady=6)
        else:
            note(project, "Keep the project URL for the Share on itch.io form in Create from scratch.")

        upload = page("4  Upload")
        note(upload, "First time? In Create from scratch, open Share on itch.io and choose Save single ZIP. "
             "Upload the ZIP to your draft as Graphical assets. This route requires no Butler installation.")
        note(upload, "For repeat uploads, install Butler from itch.io and run butler login once in its folder. "
             "Approve access in your browser. Choose butler.exe and enter the project URL in the sharing form.")
        link(upload, "Butler installation guide", "https://itch.io/docs/butler/installing")
        note(upload, "Review the download, public credit and permanent CC0 dedication. When ready, "
             "select Public and Save on itch.io. Uploading alone does not publish a draft.")
        link(upload, "Open dashboard", "https://itch.io/dashboard")

        self.status = tk.StringVar(win)
        ttk.Label(box, textvariable=self.status, wraplength=500).pack(anchor="w", pady=5)
        actions = ttk.Frame(box)
        actions.pack(fill="x")
        ttk.Button(actions, text="Close guide", command=self.close).pack(side="left")
        self.next = ttk.Button(actions, text="Next", command=self.advance, style="Accent.TButton")
        self.next.pack(side="right")
        tabs.bind("<<NotebookTabChanged>>", self.changed)
        win.grab_set()

    def open(self, url):
        try:
            opened = webbrowser.open(url)
        except (OSError, webbrowser.Error):
            opened = False
        self.status.set("Return here after the browser step." if opened else "Open in your browser: " + url)

    def changed(self, *_):
        self.status.set("")
        self.next.configure(text="Finish" if self.tabs.index("current") == 3 else "Next")

    def advance(self):
        current = self.tabs.index("current")
        if current == 3:
            self.close()
        else:
            self.tabs.select(current + 1)

    def use_project(self):
        try:
            artist, slug = itch.project(self.address.get()).split("/")
        except itch.ShareError as exc:
            self.status.set(str(exc))
            return
        self.project_url.set(f"https://{artist}.itch.io/{slug}")
        self.tabs.select(3)

    def close(self):
        self.window.destroy()
        self.parent.grab_set()
