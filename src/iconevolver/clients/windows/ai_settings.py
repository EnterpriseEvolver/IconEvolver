"""Masked local setup; SDKs and network operations remain outside the UI."""

import tkinter as tk
from tkinter import ttk
import webbrowser

from iconevolver.credentials.store import CredentialError, valid_key
from iconevolver.domain.intent import PROVIDERS, ReasoningConfig
from iconevolver.services.intent import IntentError
from iconevolver.clients.windows.provider_setup import SETUP, STEPS, TEXT_MODELS, GOOGLE_IMAGE_MODELS, setup_step

GUIDES = {"google": "https://ai.google.dev/gemini-api/docs/api-key",
          "openai": "https://platform.openai.com/docs/quickstart",
          "anthropic": "https://platform.claude.com/docs/en/api/getting-started"}


def show_settings(app):
    window = tk.Toplevel(app.root)
    window.title("IconEvolver - AI setup and keys")
    window.transient(app.root)
    window.resizable(True, True)
    panel = ttk.Frame(window, padding=20)
    panel.pack(fill="both", expand=True)
    provider = tk.StringVar(value=app.reasoning_config.provider if app.reasoning_config else "google")
    model = tk.StringVar(value=app.reasoning_config.model if app.reasoning_config else TEXT_MODELS[provider.get()][0])
    image_model = tk.StringVar(value=getattr(app, "image_model", "") or GOOGLE_IMAGE_MODELS[0])
    key = tk.StringVar()
    google_key = tk.StringVar()
    remember_google = tk.BooleanVar(value=False)
    remember = tk.BooleanVar(value=False)
    message = tk.StringVar(value="Enter a model ID available to your account. Applying settings makes no API call.")
    ttk.Label(panel, text="Provider").grid(row=0, column=0, sticky="w", pady=6)
    ttk.Combobox(panel, textvariable=provider, values=PROVIDERS, state="readonly", width=22).grid(row=0, column=1, sticky="w")
    ttk.Label(panel, text="Intent model ID").grid(row=1, column=0, sticky="w", pady=6)
    model_box = ttk.Combobox(panel, textvariable=model, values=TEXT_MODELS[provider.get()], state="normal", width=47)
    model_box.grid(row=1, column=1)
    ttk.Label(panel, text="API key").grid(row=2, column=0, sticky="w", pady=6)
    ttk.Entry(panel, textvariable=key, show="*", width=48).grid(row=2, column=1)
    ttk.Label(panel, text="Leave key blank to use an existing session, environment or Windows key.", wraplength=480).grid(row=3, column=0, columnspan=2, pady=6)
    ttk.Checkbutton(panel, text="Save this key in Windows Credential Manager", variable=remember).grid(row=4, column=0, columnspan=2, sticky="w")
    ttk.Label(panel, text="The AI button sends your description to the selected provider and may incur charges.\nNo images are sent. Provider/model availability depends on your account.", wraplength=480).grid(row=5, column=0, columnspan=2, pady=10)
    ttk.Label(panel, textvariable=message, wraplength=480).grid(row=6, column=0, columnspan=2, pady=8)
    guide = ttk.LabelFrame(panel, text="Guided setup - start here if you need a key", padding=14)
    guide.grid(row=0, column=2, rowspan=10, sticky="nsew", padx=(20, 0))
    heading, body = tk.StringVar(), tk.StringVar()
    step = 0
    ttk.Label(guide, textvariable=heading, font=("Segoe UI", 12, "bold"), wraplength=400).pack(anchor="w", pady=(0, 10))
    ttk.Label(guide, textvariable=body, wraplength=400, justify="left").pack(fill="x")
    links = ttk.Frame(guide)
    links.pack(fill="x", pady=12)
    navigation = ttk.Frame(guide)
    navigation.pack(fill="x", pady=(8, 0))
    def render_guide():
        heading.set(SETUP[provider.get()]["name"] + " - " + STEPS[step])
        copy, actions = setup_step(provider.get(), step)
        body.set(copy)
        for child in links.winfo_children():
            child.destroy()
        for label, url in actions:
            ttk.Button(links, text=label, command=lambda target=url: webbrowser.open(target)).pack(anchor="w", pady=3)
        back.configure(state="normal" if step else "disabled")
        next_button.configure(state="normal" if step < len(STEPS) - 1 else "disabled")
    def navigate(offset):
        nonlocal step
        step = max(0, min(len(STEPS) - 1, step + offset))
        render_guide()
    back = ttk.Button(navigation, text="Back", command=lambda: navigate(-1))
    back.pack(side="left")
    next_button = ttk.Button(navigation, text="Next step", command=lambda: navigate(1))
    next_button.pack(side="right")
    ttk.Label(guide, text="Links open official pages in your browser. Sign-in, key creation and billing choices are yours.\nGuidance checked Dec 13, 2026; check provider pages for changes.", wraplength=400).pack(fill="x", pady=(12, 0))
    def changed(*_):
        nonlocal step
        key.set("")
        google_key.set("")
        remember_google.set(False)
        model_box.configure(values=TEXT_MODELS[provider.get()])
        model.set(TEXT_MODELS[provider.get()][0])
        remember.set(False)
        step = 0
        render_guide()
    provider.trace_add("write", changed)
    def apply():
        try:
            planned_image = ReasoningConfig("google", image_model.get().strip()).model
            primary, image_key = key.get().strip(), google_key.get().strip()
            if image_key:
                valid_key(image_key)
            if provider.get() == "google" and primary and image_key and primary != image_key:
                raise IntentError("Use the same Google key in both fields, or fill only one Google key field.")
            if any(secret and secret in planned_image for secret in (primary, image_key)):
                raise IntentError("Keep the API key in the masked key field, separate from model IDs.")
            if provider.get() == "google":
                primary = primary or image_key
            config = app.intent_service.configure(provider.get(), model.get().strip(), primary,
                remember=remember.get() or (provider.get() == "google" and remember_google.get()))
            if image_key and provider.get() != "google":
                app.intent_service.credentials.set("google", image_key, remember=remember_google.get())
        except (IntentError, CredentialError, ValueError) as exc:
            key.set("")
            google_key.set("")
            message.set(str(exc))
            return
        app.reasoning_config = config
        app.update_intent_label()
        app.image_model = planned_image
        key.set("")
        google_key.set("")
        app.status.set(f"AI configured: {config.provider} / {config.model}. Use the AI button to send your description.")
        window.destroy()
    def forget():
        key.set("")
        try:
            app.intent_service.credentials.forget(provider.get())
            message.set("Saved/session key removed. Environment keys must be removed separately.")
        except CredentialError as exc:
            message.set(str(exc))
    ttk.Button(panel, text="Apply settings", command=apply).grid(row=7, column=0, pady=8)
    ttk.Button(panel, text="Forget saved key", command=forget).grid(row=7, column=1, sticky="w")
    ttk.Button(panel, text="Provider setup guide", command=lambda: webbrowser.open(GUIDES[provider.get()])).grid(row=8, column=0, sticky="w", pady=6)
    from iconevolver.clients.windows.privacy_window import show_privacy
    ttk.Button(panel, text="Privacy and data use", command=lambda: show_privacy(window)).grid(row=8, column=1, sticky="w", pady=6)
    image_settings = ttk.LabelFrame(panel, text="Google image editing", padding=10)
    image_settings.grid(row=9, column=0, columnspan=2, sticky="ew", pady=(12, 0))
    ttk.Combobox(image_settings, textvariable=image_model, values=GOOGLE_IMAGE_MODELS, state="normal", width=55).pack(fill="x")
    ttk.Label(image_settings, text="Choose Google or OpenAI in the editor. Use Set up key there for image editing alone. Applying settings makes no image call.", wraplength=480).pack(fill="x", pady=(6, 0))
    ttk.Label(image_settings, text="Google image API key (blank reuses your existing Google key)", wraplength=480).pack(anchor="w", pady=(6, 2))
    ttk.Entry(image_settings, textvariable=google_key, show="*", width=55).pack(fill="x")
    ttk.Checkbutton(image_settings, text="Save Google key in Windows Credential Manager", variable=remember_google).pack(anchor="w", pady=4)
    costs = ttk.Frame(image_settings)
    costs.pack(fill="x")
    ttk.Button(costs, text="Spend & cap", command=lambda: webbrowser.open(SETUP["google"]["spend"])).pack(side="left")
    ttk.Button(costs, text="Prepaid balance", command=lambda: webbrowser.open(SETUP["google"]["billing"])).pack(side="left")
    ttk.Button(costs, text="Models and pricing", command=lambda: webbrowser.open("https://ai.google.dev/gemini-api/docs/image-generation")).pack(side="left")
    render_guide()
    window.update_idletasks()
    width, height = window.winfo_reqwidth(), window.winfo_reqheight()
    x = max(0, min(app.root.winfo_rootx() + (app.root.winfo_width() - width) // 2,
                   window.winfo_screenwidth() - width))
    y = max(0, min(app.root.winfo_rooty() + (app.root.winfo_height() - height) // 2,
                   window.winfo_screenheight() - height))
    window.geometry(f"+{x}+{y}")
    window.protocol("WM_DELETE_WINDOW", lambda: (key.set(""), google_key.set(""), window.destroy()))
    return window
