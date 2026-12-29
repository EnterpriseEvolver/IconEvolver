"""Two-stage candidate research within Trademark Advisor."""

from iconevolver.clients.windows.activity import Activity
import tkinter as tk
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText
import webbrowser
from urllib.parse import urlencode

from iconevolver.services.name_research import (
    Candidate, DOMAIN_LOOKUPS, GUIDELINES, LOOKUP_NOTICE, NO_HITS, OFFICIAL_SEARCH, research_usage, screen_candidate,
)


class NameResearchWindow:
    def __init__(self, app, parent):
        self.app = app
        self.window = window = tk.Toplevel(parent)
        self.activity = Activity(window)
        window.title("IconEvolver – Trademark name research")
        window.transient(parent)
        window.geometry("940x720")
        window.minsize(680, 520)
        panel = ttk.Frame(window, padding=18)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="Research a proposed trademark", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(panel, text="Your AI provider receives the name and goods or services. " + LOOKUP_NOTICE
                  + " You still need a federal trademark search.",
                  wraplength=850, font=("Segoe UI", 11)).pack(anchor="w", pady=(6, 12))
        fields = ttk.Frame(panel)
        fields.pack(fill="x")
        fields.columnconfigure(1, weight=1)
        ttk.Label(fields, text="Proposed word or phrase", font=("Segoe UI", 11)).grid(row=0, column=0, sticky="w", padx=(0, 12), pady=4)
        self.name = ttk.Entry(fields, font=("Segoe UI", 12))
        self.name.grid(row=0, column=1, sticky="ew", pady=4)
        ttk.Label(fields, text="Goods or services", font=("Segoe UI", 11)).grid(row=1, column=0, sticky="w", padx=(0, 12), pady=4)
        self.goods = ttk.Entry(fields, font=("Segoe UI", 12))
        self.goods.grid(row=1, column=1, sticky="ew", pady=4)
        ttk.Label(fields, text="Example: downloadable software for creating and editing images", font=("Segoe UI", 10)).grid(row=2, column=1, sticky="w")
        actions = ttk.Frame(panel)
        actions.pack(fill="x", pady=8)
        from iconevolver.clients.windows.store_research_window import open_stores
        self.store_button = ttk.Button(panel, text="Search app stores…",
                                       command=lambda: open_stores(self, self.name.get()))
        self.store_button.pack(anchor="w", pady=(0, 6))
        self.start_button = ttk.Button(actions, text="Evaluate & search (AI)", style="Accent.TButton", command=self.start)
        self.start_button.pack(side="left")
        ttk.Button(actions, text="Search official USPTO records ↗", command=lambda: webbrowser.open(OFFICIAL_SEARCH)).pack(side="left", padx=8)
        ttk.Button(actions, text="Build naming shortlist…", command=self.open_shortlist).pack(side="left")
        self.status = tk.StringVar(value="Enter a candidate and its intended goods or services. The AI step uses your configured text provider and may incur charges.")
        ttk.Label(panel, textvariable=self.status, wraplength=850, font=("Segoe UI", 11)).pack(anchor="w", pady=(0, 8))
        self.output = ScrolledText(panel, font=("Segoe UI", 11), wrap="word", state="disabled", padx=12, pady=10, spacing3=5)
        self.output.pack(fill="both", expand=True)
        self.output.tag_configure("heading", font=("Segoe UI", 13, "bold"), foreground="#153246", spacing1=12)
        self.output.tag_configure("lead", font=("Segoe UI", 11, "bold"), foreground="#153246", spacing1=8)
        self.output.tag_configure("pass", font=("Segoe UI", 11, "bold"), foreground="#166534", spacing1=8)
        self.output.tag_configure("review", font=("Segoe UI", 11, "bold"), foreground="#9a4910", spacing1=8)
        self.link_count = 0
        self.name.focus_set()

    def open_shortlist(self):
        from iconevolver.clients.windows.naming_shortlist_window import NamingShortlistWindow
        return NamingShortlistWindow(self.app, self.window, self.goods.get(), self.name.get())

    def _busy(self, busy):
        self.activity.set(busy)
        state = "disabled" if busy else "normal"
        for widget in (self.name, self.goods, self.start_button):
            widget.configure(state=state)

    def _link(self, label, url):
        self.link_count += 1
        tag = f"link-{self.link_count}"
        self.output.tag_configure(tag, foreground="#116f77", underline=True)
        self.output.tag_bind(tag, "<Button-1>", lambda _, url=url: webbrowser.open(url))
        self.output.insert("end", label + "\n", tag)

    def _poll(self, future, callback):
        if future.done():
            callback(future)
        else:
            self.window.after(100, lambda: self._poll(future, callback))

    def start(self):
        try:
            candidate = Candidate(self.name.get(), self.goods.get())
            config = self.app.reasoning_config or self.app.default_intent
            key = self.app.intent_service.credentials.get(config.provider) if config else None
            if not key or not config:
                self.status.set("Configure a text AI provider and API key in the main window's AI settings.")
                return
            if key in candidate.name or key in candidate.goods:
                raise ValueError
        except Exception:
            self.status.set("Enter a word or phrase (up to 120 characters) and describe the goods or services (up to 500 characters). Check AI settings.")
            return
        if not messagebox.askyesno("Evaluate proposed trademark",
                                   f"Send the proposed name, intended goods or services and public USPTO guidance to {config.provider} ({config.model})? AI charges may apply. "
                                   + LOOKUP_NOTICE,
                                   parent=self.window, default="no"):
            return

        self._busy(True)
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        self.output.configure(state="disabled")
        self.activity.set(True, "Waiting for AI assessment…")
        self.status.set("Evaluating distinctiveness against USPTO guidance…")

        def assess():
            from iconevolver.providers.reasoning import create_chat
            return screen_candidate(candidate, create_chat(config, key, max_tokens=1024, low_latency=True))

        self._poll(self.app.executor.submit(assess), lambda future: self._screened(candidate, future))

    def _screened(self, candidate, future):
        try:
            screen = future.result()
        except Exception:
            self.status.set("AI evaluation failed. Check model access and the connection. No marketplace lookups were started.")
            self._busy(False)
            return
        self.output.configure(state="normal")
        self.output.insert("end", f"1. USPTO-guided assessment · {candidate.name}\n", "heading")
        self.output.insert("end", f"Goods or services: {candidate.goods}\n")
        self.output.insert("end", f"Preliminary category: {screen.category.capitalize()}\n", "pass" if screen.proceed else "review")
        self.output.insert("end", screen.explanation + "\n")
        for n, (url, _) in enumerate(GUIDELINES, 1):
            self._link(f"[{n}] {url}", url)
        self.output.insert("end", "This AI assessment addresses inherent distinctiveness only. It cannot establish legal eligibility or availability.\n")
        if screen.proceed:
            self.output.insert("end", "PASS — preliminary distinctiveness assessment. Public usage checks follow.\n", "pass")
            self.activity.set(True, "Checking public sources…")
            self.status.set("Checking GitHub, SourceForge and domain sources…")
            self._poll(self.app.executor.submit(research_usage, candidate), lambda result: self._researched(candidate, result))
        else:
            self.output.insert("end", "REVIEW — consider the suggested concerns before marketplace research.\n", "review")
            self._final_links(candidate)
            self.status.set("Preliminary assessment needs review. Marketplace checks were not run.")
            self._busy(False)
        self.output.configure(state="disabled")
        self.output.see("1.0")

    def _final_links(self, candidate):
        from iconevolver.clients.windows.federal_evidence import show_local_records
        show_local_records(self.output, self._link, candidate.name)
        self.output.insert("end", "Official and manual checks\n", "heading")
        self.output.insert("end", f"Search federal records for {candidate.name!r}, spelling and phonetic variants, and related goods/services. Review any live or earlier mark and actual marketplace use.\n")
        self._link("USPTO trademark search ↗", OFFICIAL_SEARCH)
        self._link("USPTO comprehensive clearance guidance ↗", GUIDELINES[2][0])
        for variant in candidate.variants():
            self._link(f"SourceForge directory search for {variant} ↗", "https://sourceforge.net/directory/?" + urlencode({"q": variant}))
        for suffix, url in DOMAIN_LOOKUPS.items():
            self._link(f".{suffix} registration lookup ↗", url)

    def _researched(self, candidate, future):
        self._busy(False)
        try:
            observations = future.result()
        except Exception:
            self.status.set("Marketplace checks could not complete. Review the official sources and try again.")
            return
        self.output.configure(state="normal")
        self.output.insert("end", "2. Public usage and domain evidence\n", "heading")
        for observation in observations:
            self.output.insert("end", f"{observation.source} · {observation.query} — {observation.status}\n", "pass" if observation.status in NO_HITS else "review")
            self.output.insert("end", f"{observation.detail}\nChecked {observation.observed_at}\n")
            self._link("Open source evidence ↗", observation.url)
        self.output.insert("end", "Repository names, domain registrations and DNS records are leads for identifying possible existing use. A match or no-hit does not decide trademark rights. Unknown or incomplete sources need further review.\n")
        self._final_links(candidate)
        self.output.configure(state="disabled")
        self.status.set(f"Completed {len(observations)} source checks. Review the evidence and perform the official federal search.")
