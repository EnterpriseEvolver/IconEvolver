"""An offline privacy notice, available before a search or AI request."""

import tkinter as tk
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText
import webbrowser

from iconevolver.privacy import SUPPORT_URL, privacy_text


def show_privacy(parent):
    try:
        notice = privacy_text()
    except (OSError, UnicodeError, ValueError):
        messagebox.showerror("Privacy notice unavailable",
                             "The local privacy notice is missing or unreadable. Restore the complete app package.",
                             parent=parent)
        return None
    window = tk.Toplevel(parent)
    window.title("IconEvolver - Privacy and support")
    window.transient(parent)
    window.geometry("900x650")
    window.minsize(600, 380)
    panel = ttk.Frame(window, padding=16)
    panel.pack(fill="both", expand=True)
    panel.columnconfigure(0, weight=1)
    panel.rowconfigure(1, weight=1)
    ttk.Label(panel, text="Privacy and support", font=("Segoe UI", 16, "bold")).grid(
        row=0, column=0, sticky="w", pady=(0, 10))
    text = ScrolledText(panel, height=8, wrap="word", font=("Segoe UI", 11), padx=12, pady=12)
    text.grid(row=1, column=0, sticky="nsew")
    text.insert("1.0", notice)
    text.configure(state="disabled")
    footer = ttk.Label(panel, text="Reading this notice makes no network request. Support issues are public; keep sensitive details private.",
                       wraplength=820)
    footer.grid(row=2, column=0, sticky="ew", pady=10)
    actions = ttk.Frame(panel)
    actions.grid(row=3, column=0, sticky="ew")
    ttk.Button(actions, text="Open support page", command=lambda: webbrowser.open(SUPPORT_URL)).pack(side="left")
    ttk.Button(actions, text="Close", command=window.destroy).pack(side="right")
    panel.bind("<Configure>", lambda event: footer.configure(wraplength=max(200, event.width - 32)))
    window.bind("<Escape>", lambda _: window.destroy())
    return window
