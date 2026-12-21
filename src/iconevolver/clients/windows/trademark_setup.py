"""Local masked entry and optional Windows Credential Manager persistence."""

import tkinter as tk
from tkinter import ttk
from threading import Thread
from queue import Queue, Empty

from iconevolver.providers.pinecone_trademark import TrademarkIndex, PineconeError

SERVICE = "IconEvolver.trademark"


def saved_key():
    try:
        from keyring.backends.Windows import WinVaultKeyring
        return WinVaultKeyring().get_password(SERVICE, "pinecone")
    except Exception:
        return None


def open_setup(parent=None):
    root = tk.Toplevel(parent) if parent else tk.Tk()
    root.title("IconEvolver Trademark Advisor - Pinecone setup")
    root.geometry("680x270")
    frame = ttk.Frame(root, padding=20)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text="Connect to Pinecone", font=("Segoe UI", 18, "bold")).pack(anchor="w")
    ttk.Label(frame, text="Paste your project API key from the Pinecone console.", wraplength=620).pack(anchor="w", pady=8)
    value = tk.StringVar()
    field = ttk.Entry(frame, textvariable=value, show="*")
    field.pack(fill="x")
    remember = tk.BooleanVar(value=False)
    ttk.Checkbutton(frame, text="Save key in Windows Credential Manager after successful test", variable=remember).pack(anchor="w", pady=10)
    status = tk.StringVar(value="Test connection checks project/index access; it does not create an index.")
    results = Queue()

    def check():
        key = value.get().strip()
        save = remember.get()
        button.configure(state="disabled")
        status.set("Testing project access...")

        def worker():
            try:
                info = TrademarkIndex(key).check()
                message = "Pinecone key accepted. Index " + ("exists." if info else "has not been created.")
                if save:
                    try:
                        from keyring.backends.Windows import WinVaultKeyring
                        WinVaultKeyring().set_password(SERVICE, "pinecone", key)
                        message += " Key saved in Windows Credential Manager."
                    except Exception:
                        message += " Key could not be saved in Windows Credential Manager."
            except PineconeError as exc:
                message = str(exc)
            except Exception:
                message = "Connection failed. Check the key and try again."
            results.put(message)

        Thread(target=worker, daemon=True).start()

    def poll():
        try:
            status.set(results.get_nowait())
            button.configure(state="normal")
        except Empty:
            pass
        root.after(100, poll)

    button = ttk.Button(frame, text="Test connection", command=check)
    button.pack(anchor="w")
    ttk.Label(frame, textvariable=status, wraplength=620).pack(anchor="w", pady=12)
    root.after(100, poll)
    field.focus_set()
    if parent is None:
        root.mainloop()
