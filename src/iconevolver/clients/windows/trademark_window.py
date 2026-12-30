"""Desktop research dialog for the curated USPTO trademark RAG index."""

import os
import re
from iconevolver.clients.windows.activity import Activity
import tkinter as tk
import webbrowser
from iconevolver.services.name_research import USPTO_SEARCH_INFO
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText
from iconevolver.clients.windows.trademark_format import answer_lines, format_passage
from iconevolver.domain.intent import bounded_text
from iconevolver.journeys import USPTO_CHECKLIST_URL, uspto_checklist_pdf
from iconevolver.providers.hosted_trademark import HostedTrademarkIndex
from iconevolver.services.trademark_advisor import answer_question
from iconevolver.services.trademark_corpus import SOURCE_URLS
from iconevolver.services.trademark_retrieval import RetrievalError


class TrademarkDialog:
    def __init__(self, app):
        self.app = app
        self.window = window = tk.Toplevel(app.root)
        self.activity = Activity(window)
        window.title("IconEvolver - Trademark Advisor")
        window.geometry("940x700")
        window.transient(app.root)
        frame = ttk.Frame(window, padding=18)
        frame.pack(fill="both", expand=True)
        header = ttk.Frame(frame)
        header.pack(fill="x")
        ttk.Label(header, text="US Trademark Advisor", font=("Segoe UI", 18, "bold")).pack(side="left")
        ttk.Style(window).configure("Trademark.TButton", font=("Segoe UI", 11))
        self.live_checklist_button = ttk.Button(header, text="Live USPTO version ↗",
                                                style="Trademark.TButton", command=self.open_live_checklist)
        self.live_checklist_button.pack(side="right")
        self.checklist_button = ttk.Button(header, text="Open pre-filing checklist (PDF) ↗",
                                           style="Trademark.TButton", command=self.open_checklist)
        self.checklist_button.pack(side="right", padx=6)
        ttk.Label(frame, text="Checklist published by the U.S. Patent and Trademark Office (USPTO). Bundled copy retrieved December 18, 2026.",
                  wraplength=860, font=("Segoe UI", 10)).pack(anchor="w", pady=(6, 0))
        ttk.Label(frame, text="Research filing and clearance guidance from official USPTO pages. Current trademark availability requires separate clearance research.", wraplength=860, font=("Segoe UI", 11)).pack(anchor="w", pady=(6, 14))
        ttk.Label(frame, text="Your trademark question", font=("Segoe UI", 11)).pack(anchor="w")
        self.question = ttk.Entry(frame, font=("Segoe UI", 11))
        self.question.insert(0, "What should I know before registering a software name and logo?")
        self.question.pack(fill="x", pady=6)
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=6)
        self.search = ttk.Button(row, text="Find official guidance", style="Trademark.TButton", command=lambda: self.start(False))
        self.search.pack(side="left")
        self.ask = ttk.Button(row, text="Ask AI (charges may apply)", style="Trademark.TButton", command=lambda: self.start(True))
        self.ask.pack(side="left", padx=6)
        self.refresh = ttk.Button(row, text="Refresh allowance", style="Trademark.TButton", command=self.refresh_allowance)
        self.refresh.pack(side="right")
        self.name_research = ttk.Button(row, text="Research a name…", style="Trademark.TButton", command=self.open_name_research)
        self.name_research.pack(side="left", padx=(0, 6))
        shortcuts = ttk.Frame(frame)
        shortcuts.pack(fill="x", pady=(0, 4))
        ttk.Button(shortcuts, text="Build naming shortlist…", style="Trademark.TButton", command=self.open_naming_shortlist).pack(side="left")
        self.official_search = ttk.Button(shortcuts, text="Search USPTO trademarks ↗",
                                          style="Trademark.TButton", command=self.open_official_search)
        self.official_search.pack(side="left", padx=6)
        self.allowance_text = tk.StringVar(value="Checking shared daily trademark allowance…")
        ttk.Label(frame, textvariable=self.allowance_text, font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(4, 0))
        self.status = tk.StringVar(value="Official guidance uses IconEvolver's hosted search service. AI answers also use your configured AI provider.")
        ttk.Label(frame, textvariable=self.status, wraplength=860, font=("Segoe UI", 11)).pack(anchor="w", pady=6)
        self.output = ScrolledText(frame, wrap="word", font=("Segoe UI", 11), state="disabled",
                                   padx=12, pady=10, spacing1=2, spacing3=5)
        self.output.pack(fill="both", expand=True)
        self.output.tag_configure("heading", font=("Segoe UI", 13, "bold"), foreground="#153246", spacing1=10, spacing3=6)
        self.output.tag_configure("bold", font=("Segoe UI", 11, "bold"))
        self.output.tag_configure("bullet", lmargin1=12, lmargin2=25)
        self.output.tag_configure("source", font=("Segoe UI", 12, "bold"), foreground="#153246", spacing1=10)
        self.refresh_allowance()

    def open_checklist(self):
        try:
            os.startfile(str(uspto_checklist_pdf()))
        except (OSError, AttributeError):
            messagebox.showerror("USPTO checklist", "Could not open the bundled checklist. Check the complete IconEvolver installation and your PDF viewer.", parent=self.window)

    def open_name_research(self):
        from iconevolver.clients.windows.name_research_window import NameResearchWindow
        return NameResearchWindow(self.app, self.window)

    def open_naming_shortlist(self):
        from iconevolver.clients.windows.naming_shortlist_window import NamingShortlistWindow
        return NamingShortlistWindow(self.app, self.window)

    def open_official_search(self):
        try:
            if webbrowser.open(USPTO_SEARCH_INFO):
                return
        except (OSError, webbrowser.Error):
            pass
        messagebox.showerror("USPTO trademark search", "Open this address in your browser:\n" + USPTO_SEARCH_INFO,
                             parent=self.window)

    def open_live_checklist(self):
        try:
            if webbrowser.open(USPTO_CHECKLIST_URL):
                return
        except (OSError, webbrowser.Error):
            pass
        messagebox.showerror("USPTO checklist", "Could not open the USPTO website in your browser.", parent=self.window)

    def show_allowance(self, allowance):
        if allowance is None:
            self.allowance_text.set("Shared daily trademark allowance unavailable. Refresh to check again.")
            return
        remaining, limit = allowance["remaining"], allowance["limit"]
        network = allowance.get("network")
        if network:
            self.allowance_text.set(
                f"This network: {min(network['remaining'], remaining)}/{network['limit']} available  |  "
                f"Shared: {remaining * 100 // limit}% left ({remaining}/{limit})  |  Resets at midnight UTC")
            return
        self.allowance_text.set(f"Shared daily trademark allowance: {remaining * 100 // limit}% left ({remaining}/{limit} searches) · resets midnight UTC")

    def set_busy(self, busy):
        self.activity.set(busy)
        state = "disabled" if busy else "normal"
        for button in (self.search, self.ask, self.refresh):
            button.configure(state=state)

    def refresh_allowance(self):
        self.set_busy(True)
        self.allowance_text.set("Checking shared daily trademark allowance…")
        future = self.app.executor.submit(HostedTrademarkIndex().refresh_allowance)

        def finish():
            if not future.done():
                self.window.after(100, finish)
                return
            self.set_busy(False)
            try:
                self.show_allowance(future.result())
            except Exception:
                self.show_allowance(None)

        self.window.after(100, finish)

    def _insert_answer(self, answer, count):
        self.output.insert("end", "AI answer\n", "heading")
        for line, tag in answer_lines(answer):
            for part in re.split(r"(\*\*[^*\n]+\*\*)", line):
                tags = (tag, "bold") if part.startswith("**") and part.endswith("**") else (tag,)
                if "bold" in tags:
                    part = part[2:-2]
                # Only citation numbers in the AI answer link into the retrieved evidence.
                for piece in re.split(r"(\[\d+(?:\s*,\s*\d+)*\])", part):
                    if not re.fullmatch(r"\[\d+(?:\s*,\s*\d+)*\]", piece):
                        self.output.insert("end", piece, tags)
                        continue
                    for token in re.split(r"(\d+)", piece):
                        if token.isdigit() and 1 <= int(token) <= count:
                            self.output.insert("end", token, (*tags, f"citation-{int(token)}"))
                        else:
                            self.output.insert("end", token, tags)
            self.output.insert("end", "\n", tag)

    def render_result(self, answer, passages):
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        for n, passage in enumerate(passages, 1):
            cite_tag = f"citation-{n}"
            self.output.tag_configure(cite_tag, foreground="#116F77", underline=True)
            self.output.tag_bind(cite_tag, "<Button-1>", lambda _, n=n: self.output.see(f"source-{n}"))
        if answer:
            self._insert_answer(answer, len(passages))
        self.output.insert("end", "Retrieved USPTO passages\n", "heading")
        if not passages:
            self.output.insert("end", "No official guidance was retrieved.\n")
        for n, passage in enumerate(passages, 1):
            url = passage["source_url"]
            self.output.mark_set(f"source-{n}", "end-1c")
            self.output.mark_gravity(f"source-{n}", "left")
            title = url.rsplit("/", 1)[-1].replace("-", " ").capitalize()
            self.output.insert("end", f"Source [{n}] · {title}\n", "source")
            url_tag = f"url-{n}"
            self.output.tag_configure(url_tag, foreground="#116F77", underline=True)
            if url in SOURCE_URLS:
                self.output.tag_bind(url_tag, "<Button-1>", lambda _, url=url: webbrowser.open(url))
            self.output.insert("end", url + "\n", url_tag)
            for paragraph in format_passage(passage.get("chunk_text", "")[:4000]):
                self.output.insert("end", paragraph + "\n", "bullet" if paragraph.startswith("• ") else "body")
            self.output.insert("end", "\n")
        self.output.configure(state="disabled")
        self.output.see("1.0")

    def start(self, use_ai):
        try:
            question = bounded_text(self.question.get(), 2000)
            index = HostedTrademarkIndex()
            config = self.app.reasoning_config or self.app.default_intent
            ai_key = self.app.intent_service.credentials.get(config.provider) if use_ai and config else None
            if use_ai and (not config or not ai_key):
                self.status.set("Configure your text provider and key in the main window's AI settings.")
                return
            if ai_key and ai_key in question:
                raise ValueError
        except Exception:
            self.status.set("Check the question and credential configuration.")
            return
        if use_ai and not messagebox.askyesno("Ask Trademark Advisor", f"Send your question and retrieved USPTO text to {config.provider} ({config.model})? Charges may apply.", parent=self.window, default="no"):
            return

        def work():
            if use_ai:
                from iconevolver.providers.reasoning import create_chat
                return answer_question(question, index, create_chat(config, ai_key, max_tokens=4096, low_latency=True))
            return "", [record for record in index.retrieve(question) if record.get("source_url") in SOURCE_URLS]

        self.set_busy(True)
        self.allowance_text.set("Updating shared daily trademark allowance…")
        self.activity.set(True, "Retrieving guidance and waiting for AI…" if use_ai else "Retrieving guidance…")
        self.status.set("Retrieving official guidance...")
        future = self.app.executor.submit(work)

        def finish():
            if not future.done():
                self.window.after(100, finish)
                return
            self.set_busy(False)
            self.show_allowance(index.allowance)
            try:
                answer, passages = future.result()
                self.render_result(answer, passages)
                self.status.set(f"Retrieved {len(passages)} passages.")
            except RetrievalError as exc:
                self.status.set(str(exc))
            except Exception:
                self.status.set("Trademark research failed. Check model access, key and connection.")

        self.window.after(100, finish)
