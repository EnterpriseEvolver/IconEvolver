"""Optional single-name store checks, independent of AI and trademark results."""
import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText
import webbrowser

from iconevolver.services import store_research as stores


class StoreResearchWindow:
    def __init__(self, app, parent, name):
        self.app = app
        self.window = window = tk.Toplevel(parent)
        window.title("Search app stores")
        window.transient(parent)
        window.geometry("760x560")
        panel = ttk.Frame(window, padding=16)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text=name, wraplength=690, font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(panel, text="Each search sends this name to the store you choose. Your app description stays here. "
                  "Apple searches US listings. Microsoft uses WinGet and may receive your region. Google Play opens "
                  "in your browser for manual review. Store results do not establish trademark rights.",
                  wraplength=685).pack(anchor="w", pady=10)
        actions = ttk.Frame(panel)
        actions.pack(fill="x")
        self.buttons = []
        for label, search in (("Microsoft Store", stores.microsoft), ("Apple App Store", stores.apple)):
            button = ttk.Button(actions, text=label, command=lambda s=search, l=label: self.search(l, s))
            button.pack(side="left", padx=(0, 6))
            self.buttons.append(button)
        ttk.Button(actions, text="Google Play ↗", command=lambda: self.open(stores.play_url(name))).pack(side="left")
        self.name = name
        self.notice = tk.StringVar(window, value="No store searches yet. Results are not saved to your shortlist.")
        ttk.Label(panel, textvariable=self.notice, wraplength=690).pack(anchor="w", pady=10)
        self.results = ScrolledText(panel, wrap="word", state="disabled", padx=10, pady=8)
        self.results.pack(fill="both", expand=True)
        self.results.tag_configure("heading", font=("Segoe UI", 11, "bold"))
        self.links = 0
        window.bind("<Escape>", lambda _: window.destroy())

    def open(self, url):
        try:
            if webbrowser.open(url):
                self.notice.set("Opened for manual review. Check the listing and publisher.")
                return
        except (OSError, webbrowser.Error):
            pass
        self.notice.set("Could not open the store. Check your browser or Store settings.")

    def link(self, label, url):
        self.links += 1
        tag = f"store-{self.links}"
        self.results.tag_configure(tag, foreground="#116f77", underline=True)
        self.results.tag_bind(tag, "<Button-1>", lambda _: self.open(url))
        self.results.insert("end", label + " ↗\n", tag)

    def search(self, label, search):
        for button in self.buttons:
            button.configure(state="disabled")
        self.notice.set(f"Searching {label}…")
        job = self.app.executor.submit(search, self.name)

        def finish():
            if not job.done():
                self.window.after(100, finish)
                return
            for button in self.buttons:
                button.configure(state="normal")
            self.results.configure(state="normal")
            self.results.insert("end", label + "\n", "heading")
            try:
                hits = job.result()
            except Exception:
                if search is stores.microsoft:
                    self.results.insert("end", "WinGet could not verify listings. Store terms may require your approval.\n")
                else:
                    self.results.insert("end", "Apple search incomplete. Try again later or review the App Store manually.\n")
            else:
                if not hits:
                    self.results.insert("end", "No listings returned for this query. Try a spelling variant.\n")
                for hit in hits:
                    self.link(hit.title + (f" — {hit.publisher}" if hit.publisher else ""), hit.url)
            if search is stores.microsoft:
                self.link("Review in Microsoft Store", stores.microsoft_url(self.name))
            self.results.insert("end", "\n")
            self.results.configure(state="disabled")
            self.results.see("end")
            self.notice.set("Review the listings below. Search results can vary by region and device.")

        self.window.after(100, finish)


def open_stores(owner, name):
    try:
        chosen = stores.store_term(name)
    except ValueError:
        owner.status.set("Enter or select one proposed name to search the stores.")
        return
    return StoreResearchWindow(owner.app, owner.window, chosen)
