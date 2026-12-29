"""Two-stage candidate research within Trademark Advisor."""

from iconevolver.clients.windows.activity import Activity
import tkinter as tk
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText
import webbrowser
from urllib.parse import urlencode

from iconevolver.services.name_research import (
    Candidate, DOMAIN_LOOKUPS, GUIDELINES, LOOKUP_NOTICE, OFFICIAL_SEARCH, research_usage, screen_candidate,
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
        ttk.Label(panel, text="Press Enter or choose Check USPTO to send only the normalized name to IconEvolver on Azure. "
                  "Free, no AI. This checks exact wording only and cannot establish clearance.",
                  wraplength=850, font=("Segoe UI", 11)).pack(anchor="w", pady=(6, 12))
        fields = ttk.Frame(panel)
        fields.pack(fill="x")
        fields.columnconfigure(1, weight=1)
        ttk.Label(fields, text="Proposed word or phrase", font=("Segoe UI", 11)).grid(row=0, column=0, sticky="w", padx=(0, 12), pady=4)
        self.name = ttk.Entry(fields, font=("Segoe UI", 12))
        self.name.grid(row=0, column=1, sticky="ew", pady=4)
        self.federal_button = ttk.Button(fields, text="Check USPTO (free)", style="Accent.TButton", command=self.check_federal)
        self.federal_button.grid(row=0, column=2, padx=(8, 0))
        self.name.bind("<Return>", self._submit_name)
        self.name.bind("<KP_Enter>", self._submit_name)
        ttk.Label(fields, text="Goods or services (AI only)", font=("Segoe UI", 11)).grid(row=1, column=0, sticky="w", padx=(0, 12), pady=4)
        self.goods = ttk.Entry(fields, font=("Segoe UI", 12))
        self.goods.grid(row=1, column=1, sticky="ew", pady=4)
        self.start_button = ttk.Button(fields, text="Evaluate with AI…", command=self.start)
        self.start_button.grid(row=1, column=2, sticky="ew", padx=(8, 0))
        ttk.Label(fields, text="Optional AI assessment shares both fields with your provider and may incur charges.",
                  wraplength=600).grid(row=2, column=1, columnspan=2, sticky="w")
        actions = ttk.Frame(panel)
        actions.pack(fill="x", pady=8)
        from iconevolver.clients.windows.store_research_window import open_stores
        ttk.Button(actions, text="USPTO website ↗", command=lambda: webbrowser.open(OFFICIAL_SEARCH)).pack(side="left")
        ttk.Button(actions, text="Build naming shortlist…", command=self.open_shortlist).pack(side="left", padx=8)
        self.store_button = ttk.Button(actions, text="Search app stores…",
                                       command=lambda: open_stores(self, self.name.get()))
        self.store_button.pack(side="left")
        self.status = tk.StringVar(value="Enter a name to check registered, pending and closed records.")
        ttk.Label(panel, textvariable=self.status, wraplength=850, font=("Segoe UI", 11)).pack(anchor="w", pady=(0, 8))
        self.output = ScrolledText(panel, font=("Segoe UI", 11), wrap="word", state="disabled", padx=12, pady=10, spacing3=5)
        self.output.pack(fill="both", expand=True)
        self.output.tag_configure("heading", font=("Segoe UI", 13, "bold"), foreground="#153246", spacing1=12)
        self.output.tag_configure("lead", font=("Segoe UI", 11, "bold"), foreground="#153246", spacing1=8)
        self.output.tag_configure("pass", font=("Segoe UI", 11, "bold"), foreground="#166534", spacing1=8)
        self.output.tag_configure("review", font=("Segoe UI", 11, "bold"), foreground="#9a4910", spacing1=8)
        self.output.tag_configure("match", foreground="#b91c1c", font=("Segoe UI", 11, "bold"))
        self.link_count = 0
        self.window.after_idle(self.name.focus_set)

    def open_shortlist(self):
        from iconevolver.clients.windows.naming_shortlist_window import NamingShortlistWindow
        return NamingShortlistWindow(self.app, self.window, self.goods.get(), self.name.get())

    def _busy(self, busy):
        self.activity.set(busy)
        state = "disabled" if busy else "normal"
        for widget in (self.name, self.goods, self.start_button, self.federal_button):
            widget.configure(state=state)

    def _link(self, label, url, *, at="end", suffix="\n"):
        self.link_count += 1
        tag = f"link-{self.link_count}"
        self.output.tag_configure(tag, foreground="#116f77", underline=True)
        self.output.tag_bind(tag, "<Button-1>", lambda _, url=url: webbrowser.open(url))
        self.output.insert(at, label + suffix, tag)

    def _poll(self, future, callback):
        if future.done():
            callback(future)
        else:
            self.window.after(100, lambda: self._poll(future, callback))

    def _submit_name(self, event):
        self.federal_button.invoke()
        return "break"

    def check_federal(self):
        from iconevolver.domain.intent import bounded_text
        try:
            name = bounded_text(self.name.get(), 120)
        except ValueError:
            self.status.set("Enter a proposed name of up to 120 characters.")
            return
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        self.output.configure(state="disabled")
        self._start_federal(name, review=False)

    def _start_federal(self, name, *, review):
        from iconevolver.services.name_research import federal_check
        self._busy(True)
        self.activity.set(True, "Checking USPTO records…")
        self.status.set("Checking federal wording…")
        self._poll(self.app.executor.submit(federal_check, name),
                   lambda future: self._federal_done(future, review))

    def _federal_done(self, future, review):
        from iconevolver.clients.windows.federal_evidence import show_evidence
        self._busy(False)
        self.output.configure(state="normal")
        self.output.mark_set("insert", "1.0")
        self.output.insert("insert", "Federal wording check\n", "heading")
        try:
            observation = future.result()
        except Exception:
            self.status.set("Federal check unavailable. Search official USPTO records manually.")
        else:
            show_evidence(self.output, self._link, observation, at="insert")
            prefix = "AI review required. " if review else ""
            self.status.set(f"{prefix}USPTO: {observation.status}. Marketplace checks skipped.")
        self.name.selection_range(0, "end")
        self.name.focus_set()
        self.output.configure(state="disabled")
        self.output.see("1.0")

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
            self.status.set("Checking USPTO, GitHub, SourceForge and domains…")
            self._poll(self.app.executor.submit(research_usage, candidate), lambda result: self._researched(candidate, result))
        else:
            self.output.insert("end", "REVIEW — consider the suggested concerns before marketplace research.\n", "review")
            self._start_federal(candidate.name, review=True)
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
        from iconevolver.clients.windows.federal_evidence import show_evidence
        self.output.mark_set("insert", "1.0")
        for observation in observations:
            if observation.source == "USPTO exact wording":
                show_evidence(self.output, self._link, observation, at="insert")
        self.output.insert("end", "2. Marketplace evidence\n", "heading")
        for observation in observations:
            if observation.source == "USPTO exact wording":
                continue
            show_evidence(self.output, self._link, observation)
        self.output.insert("end", "Repository names, domain registrations and DNS records are leads for identifying possible existing use. A match or no-hit does not decide trademark rights. Unknown or incomplete sources need further review.\n")
        self._final_links(candidate)
        self.output.configure(state="disabled")
        self.output.yview_moveto(0)
        self.status.set(f"Completed {len(observations)} source checks. Review the evidence and perform the official federal search.")
