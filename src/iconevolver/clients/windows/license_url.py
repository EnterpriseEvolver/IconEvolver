"""Modal license reference entry. Network and model work run in the app executor."""

from iconevolver.clients.windows.activity import Activity
import tkinter as tk
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from iconevolver.services import license_url
from iconevolver.services.license_review import ReviewError


class LicenseDialog:
    def __init__(self, app):
        self.app = app
        self.closed = False
        window = self.window = tk.Toplevel(app.root)
        self.activity = Activity(window)
        window.title("Test license with AI")
        window.transient(app.root)
        window.protocol("WM_DELETE_WINDOW", self.close)
        frame = ttk.Frame(window, padding=18)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Test a license by URL", font=("Segoe UI", 15, "bold")).pack(anchor="w")
        ttk.Label(frame, text="Use a Wikimedia Commons file page (PNG or JPEG) or a Creative Commons "
                  "4.0 or CC0 1.0 license. A verified Commons file replaces the current results "
                  "and opens the usual AI check.", wraplength=570).pack(anchor="w", pady=(6, 10))
        self.entry = ttk.Entry(frame, width=74)
        self.entry.pack(fill="x")
        self.entry.bind("<Return>", lambda _: self.start())
        ttk.Label(frame, text="For other sites, leave the URL blank and paste the complete public terms. "
                  "Remove private information first. Standalone terms cannot approve an image.",
                  wraplength=570).pack(anchor="w", pady=(14, 6))
        self.text = ScrolledText(frame, height=6, width=66, wrap="word", font=("Segoe UI", 10))
        self.text.pack(fill="both", expand=True)
        self.status = ttk.Label(frame, text="No AI request is sent without confirmation.", wraplength=570)
        self.status.pack(anchor="w", pady=12)
        actions = ttk.Frame(frame)
        actions.pack(fill="x")
        ttk.Button(actions, text="Close", command=self.close).pack(side="right")
        self.run = ttk.Button(actions, text="Test license with AI...", style="Accent.TButton", command=self.start)
        self.run.pack(side="right", padx=8)
        window.bind("<Escape>", lambda _: self.close())
        window.grab_set()
        self.entry.focus_set()

    def close(self):
        self.closed = True
        self.window.destroy()

    def start(self):
        if self.run.instate(["disabled"]):
            return
        url = self.entry.get().strip(" ")
        pasted = self.text.get("1.0", "end-1c").strip()
        if bool(url) == bool(pasted):
            self.status.configure(text="Enter one URL or paste the license text.")
            return
        try:
            identity = license_url.resolve(url) if url else None
        except ReviewError as exc:
            self.status.configure(text=str(exc))
            return
        app = self.app
        prefs = app.session.preferences
        token = app.generation

        def valid():
            return not self.closed and not app.closed and token == app.generation and prefs is app.session.preferences

        commons = bool(identity and identity.startswith("commons:"))
        if commons:
            task = app.executor.submit(license_url.lookup, app.service, identity)
        else:
            config = app.reasoning_config or app.default_intent
            if not config:
                self.close()
                app.open_ai_settings()
                return
            source = "the official English legal text for " + identity if identity else "the pasted license text"
            if not messagebox.askyesno("Test license with AI",
                    f"Send {source} and your intended use ({prefs.intended_use}) to "
                    f"{config.provider} ({config.model})?\n\nCharges may apply. No image is sent.",
                    default="no", parent=self.window):
                return
            task = app.executor.submit(license_url.assess, app.intent_service, config, prefs.intended_use,
                                       uri=identity, pasted=pasted, confirmed=True, context_valid=valid)
        for widget in (self.run, self.entry, self.text):
            widget.configure(state="disabled")
        self.activity.set(True, "Verifying source…" if commons else "Waiting for AI…")
        self.status.configure(text="Verifying Commons file..." if commons else "Checking license terms...")

        def finish():
            if not task.done():
                self.window.after(80, finish)
                return
            self.activity.set(False)
            for widget in (self.run, self.entry, self.text):
                widget.configure(state="normal")
            try:
                if not valid():
                    raise ReviewError("Context changed. Test the license again.")
                result = task.result()
            except ReviewError as exc:
                self.status.configure(text=str(exc))
                return
            except Exception:
                self.status.configure(text="License check failed. Check the source and try again.")
                return
            if commons:
                self.close()
                app.open_license_file(result)
            else:
                self.status.configure(text=result.splitlines()[0])
                details = tk.Toplevel(self.window)
                details.title("AI license assessment")
                details.transient(self.window)
                report = ScrolledText(details, width=70, height=20, wrap="word", padx=14, pady=12,
                                      font=("Segoe UI", 10))
                report.pack(fill="both", expand=True)
                report.insert("1.0", result)
                report.configure(state="disabled")

                def dismiss(*_):
                    details.destroy()
                    self.window.grab_set()

                ttk.Button(details, text="Close", command=dismiss).pack(pady=8)
                details.protocol("WM_DELETE_WINDOW", dismiss)
                details.bind("<Escape>", dismiss)
                details.grab_set()
                report.focus_set()

        self.window.after(80, finish)
