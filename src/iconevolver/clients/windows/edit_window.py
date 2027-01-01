"""Explicit paid edit action, side-by-side results and guarded export."""

from io import BytesIO
import json
import re
import queue
import threading
import webbrowser
from iconevolver.clients.windows.activity import Activity
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from tkinter.scrolledtext import ScrolledText

from PIL import Image, ImageTk

from iconevolver.clients.windows.export_options import (
    choose_community_zip, choose_destination, choose_formats, community_saved_message, review_community_details, show_saved,
)
from iconevolver.clients.windows.provider_setup import GOOGLE_IMAGE_MODELS, OPENAI_IMAGE_MODELS, SETUP
from iconevolver.credentials.store import CredentialError
from iconevolver.domain.editing import ImageEditConfig, LOCAL_PRESETS
from iconevolver.services.advisor import display
from iconevolver.services.community_pack import draft_title, suggested_keywords
from iconevolver.services.editing import EditingError
from iconevolver.services.image_library import LibraryError
from iconevolver.services.raster import preview_png


class EditWindow:
    def __init__(self, parent, record, preferences, *, original_photo=None, draft=None):
        self.parent, self.record, self.preferences = parent, record, preferences
        self.draft = draft
        self.refreshing = False
        self.creating = record is None and draft is None
        self.service = parent.edit_service
        self.window = tk.Toplevel(parent.root)
        self.activity = Activity(self.window)
        self.window.title("IconEvolver - Create from scratch" if self.creating else "IconEvolver - Edit and export")
        self.window.geometry("1020x740")
        self.window.minsize(900, 660)
        self.revoked = threading.Event()
        self.closed = False
        self.busy = False
        self.result = None
        self.saved_name = ""
        self.diagnostic = None
        self._completed_prompt = None
        self._completed_model = None
        self.photos = []
        self.events = queue.Queue()
        self.provider = tk.StringVar(value="Google")
        self.model = tk.StringVar(value=parent.image_model or GOOGLE_IMAGE_MODELS[0])
        plan = parent.search_plan
        self.search_terms = (parent.searched_text, plan.style if plan else "") if record is not None else ()
        suggested = plan.edit_prompt if plan else ""
        if self.creating:
            query = parent.query.get().strip()
            if parent.intent_result and parent.intent_result.intent.search_terms == query:
                query = parent.original_description or query
            suggested = (f"Create an original square image of {query}." if len(query) < 950 else query) if query else ""
        self.prompt = tk.StringVar(value=suggested if self.creating else suggested or "Create a clean square application icon. Preserve the main subject.")
        self.message = tk.StringVar(value="Review the prompt and model before editing. No request has been sent.")
        self.metadata = tk.StringVar(value="No generated result.")
        frame = ttk.Frame(self.window, padding=16)
        frame.pack(fill="both", expand=True)
        title = "Create from scratch" if self.creating else display(draft.name if draft else record.asset.title, 140)
        ttk.Label(frame, text=title, font=("Segoe UI", 15, "bold")).pack(anchor="w")
        self.guide = tk.StringVar()
        ttk.Label(frame, textvariable=self.guide, wraplength=850).pack(fill="x", pady=8)
        model_row = ttk.Frame(frame)
        model_row.pack(fill="x")
        ttk.Label(model_row, text="Generate with" if self.creating else "Edit with").pack(side="left", padx=(0, 8))
        self.provider_box = ttk.Combobox(model_row, textvariable=self.provider, values=("Google", "OpenAI") if self.creating else ("Local", "Google", "OpenAI"),
                                        state="readonly", width=12)
        self.provider_box.pack(side="left", padx=(0, 16))
        self.model_label = ttk.Label(model_row)
        self.model_label.pack(side="left", padx=(0, 8))
        self.model_box = ttk.Combobox(model_row, textvariable=self.model, values=GOOGLE_IMAGE_MODELS, state="normal", width=46)
        self.model_box.pack(side="left", fill="x", expand=True)
        self.prompt_panel = ttk.Frame(frame)
        self.prompt_panel.pack(fill="x")
        source_label = "saved image" if draft else "verified original"
        ttk.Label(self.prompt_panel, text="Describe the new image" if self.creating else
                  f"Describe the change. Each edit starts from the {source_label}.").pack(anchor="w", pady=(10, 4))
        self.prompt_entry = ttk.Entry(self.prompt_panel, textvariable=self.prompt)
        self.prompt_entry.pack(fill="x")
        actions = self.actions = ttk.Frame(frame)
        actions.pack(fill="x", pady=12)
        self.generate_button = ttk.Button(actions, text="Edit with Google (paid)", command=self.generate)
        self.generate_button.pack(side="left", padx=(0, 8))
        self.key_button = ttk.Button(actions, text="Set up key", command=self.setup_key)
        self.key_button.pack(side="left")
        self.details_button = ttk.Button(actions, text="Error details", command=self.show_diagnostic, state="disabled")
        self.details_button.pack(side="left", padx=(8, 0))
        self.google_costs = ttk.Frame(actions)
        for label, field in (("Google spend & cap", "spend"), ("Prepaid balance", "billing")):
            ttk.Button(self.google_costs, text=label,
                       command=lambda key=field: webbrowser.open(SETUP["google"][key])).pack(side="left", padx=4)
        save = ttk.Frame(frame)
        save.pack(fill="x", pady=(0, 8))
        self.export_button = ttk.Button(save, text="Save all...", style="Accent.TButton",
                                        command=self.quick_save, state="disabled")
        self.export_button.pack(side="left")
        self.brand_button = ttk.Button(save, text="Save as Brand Asset...", command=self.choose_brand_export, state="disabled")
        self.brand_button.pack(side="left", padx=(6, 0))
        ttk.Label(save, text="Image, Windows icon and Teams background").pack(
            side="left", padx=10)
        self.options_button = ttk.Button(save, text="Teams options...", command=self.choose_export, state="disabled")
        self.options_button.pack(side="right")
        if self.creating:
            self.share_button = ttk.Button(save, text="Share on itch.io...", state="disabled",
                                           style="Accent.TButton", command=self.share)
            self.share_button.pack(side="right", padx=6)
        self.community_portal = parent.community_settings.portal if parent.community_settings else ""
        self.library_button = ttk.Button(actions, text="Save to My Images...", state="disabled", command=self.save_to_library)
        self.library_button.pack(side="left", padx=8)
        self.community_button = ttk.Button(actions, text="Save to Community...", state="disabled",
                                           command=self.save_to_community)
        self.community_button.pack(side="left")
        comparison = ttk.Frame(frame)
        comparison.pack(fill="both", expand=True)
        self.image_labels = []
        for column, title in enumerate(("Input", "Generated image") if self.creating else
                                       (source_label.capitalize(), "Edited result")):
            panel = ttk.LabelFrame(comparison, text=title, padding=8)
            panel.grid(row=0, column=column, sticky="nsew", padx=5)
            label = ttk.Label(panel, text="No image loaded", anchor="center")
            label.pack(fill="both", expand=True)
            self.image_labels.append(label)
            comparison.columnconfigure(column, weight=1)
        comparison.rowconfigure(0, weight=1)
        ttk.Label(frame, textvariable=self.metadata, wraplength=970).pack(fill="x", pady=(8, 0))
        ttk.Label(frame, textvariable=self.message, wraplength=970).pack(fill="x", pady=8)
        ttk.Label(frame, text="Generated image. Rights and AI safety screening have not been verified." if self.creating else "Artwork retains its applicable source terms. AI screening: not screened. Review the result before distribution.", wraplength=970).pack(fill="x")
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.provider.trace_add("write", self._provider_changed)
        self.prompt.trace_add("write", self._inputs_changed)
        self.model.trace_add("write", self._inputs_changed)
        self.provider.set("Google" if self.creating or (not draft and plan and plan.style) else "Local")
        if self.creating:
            self.image_labels[0].configure(text="Text only. No source image will be sent.")
        elif original_photo is not None:
            self.image_labels[0].configure(image=original_photo, text="")
            self.photos.append(original_photo)
        else:
            self.image_labels[0].configure(text="Loading saved image..." if draft else "Verifying and loading the original...")
            self.parent.executor.submit(self._load_original, record)
        self._after_id = self.window.after(80, self._poll)

    def _load_original(self, record):
        if self.revoked.is_set():
            return
        try:
            original = preview_png(self.draft.source) if self.draft else self.parent.service.preview(record, self.preferences)
        except Exception:
            original = None
        self.events.put(("original-preview", original))

    def _show_photo(self, label, png):
        if isinstance(png, Image.Image):
            photo = ImageTk.PhotoImage(png, master=self.window)
        else:
            with Image.open(BytesIO(png)) as image:
                photo = ImageTk.PhotoImage(image, master=self.window)
        self.photos.append(photo)
        label.configure(image=photo, text="")

    def _provider_changed(self, *_):
        google = self.provider.get() == "Google"
        local = self.provider.get() == "Local"
        if google:
            self.google_costs.pack(side="right")
        else:
            self.google_costs.pack_forget()
        if local:
            choices = LOCAL_PRESETS
            self.prompt_panel.pack_forget()
            self.guide.set("1. Choose a style.   2. Apply it on this PC for free.   3. Review and export. "
                           "For custom instructions, switch to Google or OpenAI.")
        else:
            choices = GOOGLE_IMAGE_MODELS if google else OPENAI_IMAGE_MODELS
            self.prompt_panel.pack(fill="x", before=self.actions)
            self.guide.set(f"1. Set up or reuse your {self.provider.get()} key.   2. Describe the change.   "
                           f"3. The paid button sends the {'saved image' if self.draft else 'original'} "
                           "and instructions to this provider. Check billing first.")
        if not self.result:
            self.image_labels[1].configure(text="Choose a style and click Apply style." if local else "Waiting for a paid edit.")
        self.model_label.configure(text="Style" if local else "Image model")
        self.key_button.configure(state="disabled" if local else "normal")
        self.model_box.configure(values=choices, state="readonly" if local else "normal")
        self.model.set((self.parent.image_model or choices[0]) if google else choices[0])
        self.generate_button.configure(text="Apply style (free)" if local else f"Edit with {self.provider.get()} (paid)")
        if self.creating:
            self.guide.set("Review the prompt and choose a provider. Generate sends only text and may incur charges. "
                           "There is no verified source license. Review provider terms and the output before use.")
            self.generate_button.configure(text=f"Generate with {self.provider.get()} (paid)")
            if not self.result:
                self.image_labels[1].configure(text="No generated image yet.")
        self.diagnostic = None
        self.details_button.configure(state="disabled")
        if not self.result and self.valid():
            self.message.set("Center crop to 1024 x 1024. No key or AI upload. Source checks require internet." if local
                             else "Use Set up key or reuse an existing key for this provider. No request sent.")

    def setup_key(self):
        name = self.provider.get()
        provider = name.lower()
        dialog = tk.Toplevel(self.window)
        dialog.title(f"Set up {name} image editing")
        dialog.transient(self.window)
        panel = ttk.Frame(dialog, padding=16)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text=f"1. Create a {name} API key and check API billing. Chat subscriptions alone do "
                  "not establish API access. Skip setup if you already configured this provider in IconEvolver.",
                  wraplength=460).pack(fill="x")
        links = ttk.Frame(panel)
        links.pack(fill="x", pady=10)
        for label, field in (("Get API key", "signup"), ("Check billing", "billing"), ("Pricing", "pricing")):
            ttk.Button(links, text=label, command=lambda f=field: webbrowser.open(SETUP[provider][f])).pack(side="left")
        ttk.Label(panel, text=f"2. Paste your {name} key. This also sets the key for {name} text requests.").pack(anchor="w")
        entry = ttk.Entry(panel, show="*", width=55)
        entry.pack(fill="x", pady=6)
        remember = tk.BooleanVar(dialog, False)
        ttk.Checkbutton(panel, text="Save in Windows Credential Manager", variable=remember).pack(anchor="w")
        status = ttk.Label(panel, text="Session only by default. Saving sends no API request.", wraplength=460)
        status.pack(anchor="w", pady=6)

        def apply_key():
            try:
                self.service.credentials.set(provider, entry.get().strip(), remember=remember.get())
            except CredentialError as exc:
                status.configure(text=str(exc))
                return
            entry.delete(0, "end")
            dialog.destroy()
            self.message.set(f"{name} key configured. Access has not been tested.")

        ttk.Button(panel, text="Use key", command=apply_key).pack(anchor="e")
        dialog.grab_set()
        entry.focus_set()
        return dialog

    def _current_result(self):
        return (self.result is not None and self.result.provider == self.provider.get().lower()
                and (self.provider.get() == "Local" or self.prompt.get().strip() == self._completed_prompt)
                and self.model.get().strip() == self._completed_model)

    def _inputs_changed(self, *_):
        if self.busy:
            self.invalidate("Edit instructions/model changed during work. Close and reopen the editor.")
        elif self.result:
            self._save_state("normal" if self._current_result() and self.valid() else "disabled")
            self.message.set("Prompt or model changed. Run again to apply changes or restore the previous values to export.")

    def _set_busy(self, busy):
        self.activity.set(busy)
        self.busy = busy
        self.parent.editing_active = busy
        self.parent._busy_controls(self.parent.busy)
        if not self.parent.closed:
            self.parent.render()
        self.generate_button.configure(state="normal" if not busy and self.valid() else "disabled")
        self._save_state("normal" if self._current_result() and not busy and self.valid() else "disabled")
        self.provider_box.configure(state="disabled" if busy else "readonly")
        self.key_button.configure(state="disabled" if busy or self.provider.get() == "Local" else "normal")
        self.prompt_entry.configure(state="disabled" if busy else "normal")
        self.model_box.configure(state="disabled" if busy else "readonly" if self.provider.get() == "Local" else "normal")

    def set_refreshing(self, pending):
        if self.closed or self.revoked.is_set() or self.refreshing == pending:
            return
        self.refreshing = pending
        if not self.busy:
            self.generate_button.configure(state="disabled" if pending else "normal")
            self._save_state("normal" if not pending and self._current_result() else "disabled")
            self.message.set("Refreshing license verification..." if pending else "License verification refreshed.")

    def valid(self):
        return not self.revoked.is_set() and not self.refreshing

    def invalidate(self, reason):
        self.revoked.set()
        if not self.closed:
            self.message.set(reason)
            self.generate_button.configure(state="disabled")
            self._save_state("disabled")
            if not self.creating:
                original = self.image_labels[0]
                if original["image"] and self.photos:
                    self.photos.pop(0)
                original.configure(image="", text="Reopen the editor to verify the original.")

    def generate(self):
        if self.busy or not self.valid():
            return
        try:
            config = ImageEditConfig(self.provider.get().lower(), self.model.get().strip())
        except ValueError:
            self.message.set("Select or enter a valid image-model ID.")
            return
        prompt = config.model if config.provider == "local" else self.prompt.get().strip()
        if not 1 <= len(prompt) <= 1000:
            self.message.set("Enter a prompt of 1-1000 characters.")
            return
        if self.result:
            self.service.discard(self.result.handle)
        self.result = None
        self.saved_name = ""
        self.diagnostic = None
        self.details_button.configure(state="disabled")
        self._pending_prompt, self._pending_model = prompt, config.model
        # Keep the verified original visible during a request and after a rejection.
        self.photos = [] if self.creating else self.photos[:1]
        self.image_labels[1].configure(image="", text="Generating image..." if self.creating else "Waiting for a verified result")
        self.metadata.set("No generated result yet.")
        self._set_busy(True)
        if config.provider != "local":
            self.activity.set(True, "Waiting for AI image…")
        self.message.set("Requesting one image from text..." if self.creating else "Verifying the original and applying the style on this PC..." if config.provider == "local" else "Rechecking source and eligibility, then requesting one image from the selected provider. Closing or changing preferences blocks later export.")
        def work():
            try:
                if self.creating:
                    result = self.service.create(self.preferences, prompt, config, context_valid=self.valid)
                elif self.draft:
                    result = self.service.revise(self.draft, self.preferences, prompt, config, context_valid=self.valid)
                else:
                    result = self.service.generate(self.record, self.preferences, prompt, config, context_valid=self.valid)
                self.events.put(("generated", result))
            except Exception as exc:
                message = exc if isinstance(exc, (EditingError, LibraryError)) else "Image editing did not complete; no result was accepted."
                self.events.put(("error", message))
        self.parent.executor.submit(work)

    def _save_state(self, state):
        self.export_button.configure(state=state)
        self.options_button.configure(state=state)
        self.brand_button.configure(state=state)
        reserved = False
        if state == "normal" and self.result:
            try:
                reserved = self.service.brand_reserved(self.result.handle)
            except LibraryError:
                reserved = True
        if self.creating:
            self.share_button.configure(state="disabled" if reserved else state)
        eligible = (state == "normal" and self.result and self.service.community_candidate(self.result.handle))
        self.library_button.configure(state="normal" if eligible else "disabled")
        self.community_button.configure(state="normal" if eligible and not reserved else "disabled")

    def share(self):
        if self.creating and self._current_result() and self.valid() and not self.busy:
            from iconevolver.clients.windows.itch_window import ShareWindow
            try:
                return ShareWindow(self)
            except EditingError as exc:
                self.message.set(str(exc))

    def save_to_community(self):
        if (not self._current_result() or not self.valid() or self.busy
                or not self.service.community_candidate(self.result.handle)):
            return
        title, keywords = self.community_suggestions()
        details = review_community_details(self.window, title, keywords)
        if not details:
            return
        path = choose_community_zip(self.window, details["title"])
        if not path:
            return
        handle = self.result.handle
        self._set_busy(True)
        self.message.set("Preparing the CC0 ZIP and checking source provenance...")

        def work():
            try:
                saved = self.service.export_community(handle, self.preferences, path, consent=True,
                                                      details=details, context_valid=self.valid)
                self.events.put(("community-exported", (saved, details)))
            except Exception as exc:
                message = str(exc) if isinstance(exc, EditingError) else "Could not save the Community ZIP."
                self.events.put(("error", message))

        self.parent.executor.submit(work)

    def save_to_library(self):
        if not self._current_result() or not self.valid() or self.busy:
            return
        suggested, keywords = self.community_suggestions()
        if self.draft:
            suggested += " (revision)"
        name = simpledialog.askstring("Save to My Images", "Name this image", initialvalue=suggested, parent=self.window)
        if not name or not name.strip():
            return
        handle = self.result.handle
        self._set_busy(True)
        self.message.set("Saving the image and its provenance to My Images...")

        def work():
            try:
                self.service.save_community_image(handle, self.preferences, name.strip(), keywords=keywords,
                                                  context_valid=self.valid)
                self.events.put(("library-saved", name.strip()))
            except Exception as exc:
                message = str(exc) if isinstance(exc, (EditingError, LibraryError)) else "Could not save to My Images."
                self.events.put(("error", message))
        self.parent.executor.submit(work)

    def artwork_title(self, length):
        return display(self.draft.name if self.draft else self.record.asset.title or "Commons edit", length)

    def community_suggestions(self):
        if self.creating:
            description = re.sub(r"^(?:create an original square image of|create an image of|generate an image of)\s+",
                                 "", self._completed_prompt or "", flags=re.I).rstrip(".")
            initial = description or "Generated image"
        else:
            initial = self.artwork_title(100)
        title = draft_title(self.saved_name or initial)
        keywords = suggested_keywords(title, *self.search_terms,
                                      self._completed_prompt or "" if self.creating else "")
        return title, keywords or ("artwork",)

    def quick_save(self):
        if not self._current_result() or self.busy or not self.valid():
            return
        destination = choose_destination(self.window)
        if destination:
            self.export_to(destination, teams="fit")

    def choose_export(self):
        if not self._current_result() or self.busy or not self.valid():
            return
        return choose_formats(self.window, self.export_to, self.result.edited_png, generated=self.creating)

    def choose_brand_export(self):
        if self._current_result() and not self.busy and self.valid():
            from iconevolver.clients.windows.brand_window import BrandWindow
            return BrandWindow(self)

    def export_brand_to(self, destination, *, owner, mark, add_tm):
        if not self._current_result() or self.busy or not self.valid():
            return
        handle = self.result.handle
        self._set_busy(True)
        self.message.set("Saving the brand asset and trademark notice...")

        def work():
            try:
                path = self.service.export_brand(handle, self.preferences, destination, owner=owner, mark=mark,
                                                 add_tm=add_tm, context_valid=self.valid)
                self.events.put(("brand-exported", path))
            except (EditingError, LibraryError) as exc:
                self.events.put(("error", str(exc)))
            except Exception:
                self.events.put(("error", "Could not save the brand asset. Check the source and destination."))
        self.parent.executor.submit(work)

    def export_to(self, destination, *, teams=None):
        if not self._current_result() or self.busy or not self.valid():
            return
        handle = self.result.handle
        self._set_busy(True)
        self.message.set("Checking export and preparing a new folder...")
        def work():
            try:
                path = self.service.export(handle, self.preferences, destination, teams=teams, context_valid=self.valid)
                self.events.put(("exported", path))
            except Exception as exc:
                message = str(exc) if isinstance(exc, EditingError) else "Export did not complete; no new complete bundle was published."
                self.events.put(("error", message))
        self.parent.executor.submit(work)

    def _poll(self):
        if self.closed:
            return
        while not self.events.empty():
            kind, value = self.events.get_nowait()
            if kind == "original-preview":
                if not self.revoked.is_set() and not self.photos:
                    if value is None:
                        self.image_labels[0].configure(text="Original preview unavailable. Reopen the editor to retry.")
                    else:
                        self._show_photo(self.image_labels[0], value)
                continue
            self._set_busy(False)
            if not self.valid():
                if kind == "generated":
                    self.service.discard(value.handle)
                self.message.set("Context changed; this result cannot be used. Close and reopen the editor.")
                continue
            if kind == "generated":
                self.result = value
                self._completed_prompt, self._completed_model = self._pending_prompt, self._pending_model
                self.photos.clear()
                for label, data in zip(self.image_labels, (value.original_png, value.edited_png)):
                    if data:
                        self._show_photo(label, data)
                self.metadata.set(f"Local edit: {value.requested_model} (1024 x 1024)" if value.provider == "local" else f"Provider: {value.provider}. Requested model: {value.requested_model}. Reported model: {value.reported_model or 'not reported'}.")
                self.message.set("Image generated. Review the output and provider terms before sharing." if self.creating else "Image edit completed. Review both images; export rechecks the source and current eligibility.")
                self._save_state("normal")
            elif kind == "community-exported":
                saved, details = value
                self.message.set(community_saved_message(saved, self.community_portal, details))
            elif kind == "library-saved":
                self.saved_name = value
                self.message.set("Revision saved as a new entry in My Images." if self.draft else
                                 "Saved to My Images. Select Copy to Community there when you’re ready to make a ZIP.")
            elif kind == "brand-exported":
                self.message.set(f"Brand asset saved to {value}. Community sharing is disabled for this artwork on this PC.")
            elif kind == "exported":
                self.message.set("Export complete: " + str(value))
                show_saved(self.window, value)
            else:
                if self.result is None:
                    action = "Generation" if self.creating else "Edit"
                    self.image_labels[1].configure(image="", text=f"{action} failed. See the message below.")
                self.message.set(str(value))
                if isinstance(value, EditingError) and value.diagnostic:
                    self.diagnostic = value.diagnostic
                    self.details_button.configure(state="normal")
        if not self.closed:
            self._after_id = self.window.after(80, self._poll)

    def show_diagnostic(self):
        if not self.diagnostic:
            return
        window = tk.Toplevel(self.window)
        window.title("IconEvolver - Masked provider error details")
        window.geometry("900x600")
        ttk.Label(window, text="Actual selected provider error fields; prompt/image data omitted. Review before sharing.", padding=10).pack(anchor="w")
        report = json.dumps(self.diagnostic, indent=2, ensure_ascii=True)
        text = ScrolledText(window, wrap="word")
        text.pack(fill="both", expand=True, padx=10, pady=5)
        text.insert("1.0", report)
        text.configure(state="disabled")
        def copy():
            window.clipboard_clear()
            window.clipboard_append(report)
        ttk.Button(window, text="Copy masked report", command=copy).pack(anchor="w", padx=10, pady=10)
        return window

    def close(self):
        self.invalidate("Editor closed.")
        self.closed = True
        self.window.after_cancel(self._after_id)
        if self.result:
            self.service.discard(self.result.handle)
        self.photos.clear()
        if self.busy:
            self.parent.editing_active = False
            self.parent._busy_controls(self.parent.busy)
            if not self.parent.closed:
                self.parent.render()
        self.window.destroy()
