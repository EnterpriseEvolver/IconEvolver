"""Review source terms and save a brand asset from the current editor result."""

import tkinter as tk
import webbrowser
from tkinter import ttk

from iconevolver.clients.windows.export_options import choose_destination
from iconevolver.services.editing import EditingError


class BrandWindow:
    def __init__(self, editor):
        self.editor = editor
        self.handle = editor.result.handle
        self.checked = False
        self.closed = False
        window = self.window = tk.Toplevel(editor.window)
        window.title("IconEvolver - Save as Brand Asset")
        window.transient(editor.window)
        window.protocol("WM_DELETE_WINDOW", self.close)
        panel = ttk.Frame(window, padding=18)
        panel.pack(fill="both", expand=True)
        self.mark = tk.StringVar(window)
        self.owner = tk.StringVar(window)
        self.add_tm = tk.BooleanVar(window)
        for label, variable in (("Brand name", self.mark), ("Owner's legal name", self.owner)):
            ttk.Label(panel, text=label).pack(anchor="w")
            ttk.Entry(panel, textvariable=variable, width=52).pack(fill="x", pady=(2, 8))
            variable.trace_add("write", self.update_save)
        ttk.Label(panel, text="Includes a trademark notice and a separate USPTO JPG. Community sharing is blocked for this artwork on this PC.",
                  wraplength=480).pack(anchor="w", pady=(0, 8))
        self.check_button = ttk.Button(panel, text="Check source terms", command=self.check_source)
        self.check_button.pack(anchor="w")
        ttk.Button(panel, text="USPTO filing instructions (official)",
                   command=lambda: webbrowser.open("https://www.uspto.gov/trademarks/apply/base-application-requirements")).pack(anchor="w", pady=(8, 0))
        self.status = tk.StringVar(window, "Check the source terms before exporting. Review trademark conflicts separately.")
        ttk.Label(panel, textvariable=self.status, wraplength=480).pack(anchor="w", pady=8)
        ttk.Checkbutton(panel, text="I claim this mark. Add ™ to the icon files and notice.",
                        variable=self.add_tm).pack(anchor="w")
        buttons = ttk.Frame(panel)
        buttons.pack(fill="x", pady=(10, 0))
        self.save_button = ttk.Button(buttons, text="Choose folder and save...", command=self.save, state="disabled")
        self.save_button.pack(side="left")
        ttk.Button(buttons, text="Cancel", command=self.close).pack(side="right")
        window.grab_set()

    def update_save(self, *_):
        ready = self.checked and self.mark.get().strip() and self.owner.get().strip()
        self.save_button.configure(state="normal" if ready else "disabled")

    def check_source(self):
        self.checked = False
        self.update_save()
        self.check_button.configure(state="disabled")
        self.status.set("Checking the source terms...")
        future = self.editor.parent.executor.submit(self.editor.service.check_brand_source, self.handle,
                                                     self.editor.preferences, context_valid=self.editor.valid)

        def poll():
            if self.closed:
                return
            if not future.done():
                self.window.after(50, poll)
                return
            try:
                result = future.result()
            except EditingError as exc:
                self.status.set(str(exc))
            except Exception:
                self.status.set("Could not verify the source terms. Check your connection and retry.")
            else:
                self.checked = True
                self.status.set(result + " Trademark clearance requires a separate review.")
            self.check_button.configure(state="normal")
            self.update_save()
        self.window.after(50, poll)

    def save(self):
        if not self.checked or not self.editor.valid() or not self.editor._current_result():
            return
        destination = choose_destination(self.window)
        if destination:
            mark, owner, tm = self.mark.get().strip(), self.owner.get().strip(), self.add_tm.get()
            self.close()
            self.editor.export_brand_to(destination, owner=owner, mark=mark, add_tm=tm)

    def close(self):
        self.closed = True
        self.window.destroy()
