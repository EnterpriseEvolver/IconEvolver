"""Opt-in actual Tk widget tests; HTTP/media mocked. ICONPRESS_TEST_TK=1."""

from dataclasses import replace
import os
import threading
import time
from unittest.mock import MagicMock

import pytest

from test_advisor import record  # shared synthetic raster/evidence fixture
from iconpress.services.advisor import AdvisorError, AdvisorResults, AdvisorService
from iconpress.domain.verification import utcnow

pytestmark = pytest.mark.skipif(os.environ.get("ICONPRESS_TEST_TK") != "1", reason="Set ICONPRESS_TEST_TK=1 with a working desktop Tk runtime")


@pytest.fixture(scope="module")
def tk_root():
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
    yield root
    root.destroy()


@pytest.fixture
def app(record, tk_root):
    import tkinter as tk
    from iconpress.clients.windows.app import AdvisorApp
    root = tk.Toplevel(tk_root)
    root.withdraw()
    service = AdvisorService()
    service.search = MagicMock(return_value=AdvisorResults("synthetic", (record[0],), 1, 0, utcnow().isoformat()))
    service.preview = MagicMock(return_value=record[1])
    instance = AdvisorApp(root, service)
    yield instance
    instance.close()


def finish(app, predicate):
    deadline = time.monotonic() + 5
    while not predicate() and time.monotonic() < deadline:
        app.root.update()
        time.sleep(.01)
    assert predicate(), "UI worker did not finish in five seconds"
    app.root.update()


def test_image_terms_and_optional_export_context(app):
    assert app.terms_box.current() == 0
    assert str(app.terms_box["state"]) == "readonly"
    assert not app.advanced.grid_info()
    app.search()
    finish(app, lambda: not app.busy)
    for index, credit, share, hint in [(1, True, False, "BY 4.0"), (2, True, True, "BY-SA"),
                                      (0, False, False, "CC0 only")]:
        app.terms_box.current(index)
        prefs = app.session.preferences
        assert (prefs.accepts_credit, prefs.accepts_share_alike) == (credit, share)
        assert hint in app.terms_hint.get()
    summary = app.summary.get()
    app.advanced_button.invoke()
    assert app.advanced.grid_info()
    app.software.set("MIT")
    app.advanced_button.invoke()
    assert not app.advanced.grid_info()
    assert app.session.preferences.software_license_label == "MIT"
    assert app.summary.get() == summary
    app.service.search.assert_called_once()


def test_preferences_filters_preview_and_evidence(app):
    assert app.search_button["text"] == "Find & modify"
    app.search_button.invoke()
    assert app.editor_window is None
    finish(app, lambda: not app.busy)
    assert "1 evaluated" in app.summary.get() and "1 blocked" in app.summary.get()
    assert app.tree.get_children() == ()  # eligible default
    assert "All results" in app.result_message.get()
    app.filter.set("All results")
    assert len(app.tree.get_children()) == 1
    assert "ATTRIBUTION_DECLINED" in app.details["Decision & obligations"].get("1.0", "end")
    app.terms_box.current(2)
    assert "1 policy eligible" in app.summary.get()
    assert "Snapshot SHA-256" in app.details["Source evidence"].get("1.0", "end")
    app.load_preview()
    finish(app, lambda: not app.preview_busy)
    assert app.preview_photo is not None and len(app.thumbnails) == 1
    app.use.set("Brand identity")
    assert "1 review required" in app.summary.get()
    assert str(app.preview_button["state"]) == "disabled"
    app.service.search.assert_called_once()


def test_empty_failure_clear_previous_rows(app):
    app.filter.set("All results")
    app.search()
    finish(app, lambda: not app.busy)
    app.service.search.return_value = replace(app.session.results, records=(), returned_count=0)
    app.search()
    assert app.session.results is None and app.tree.get_children() == ()
    finish(app, lambda: not app.busy)
    assert "No results found" in app.result_message.get()
    app.service.search.side_effect = AdvisorError("Openverse timed out; retry the search.")
    app.search()
    finish(app, lambda: not app.busy)
    assert "timed out" in app.status.get() and "0 evaluated" in app.summary.get()
    assert app.tree.get_children() == ()


def test_validation_background_work_and_late_events(app):
    app.limit.set("99")
    app.search()
    app.service.search.assert_not_called()
    assert "1 to 20" in app.status.get()
    app.limit.set("1")
    main_thread = threading.get_ident()
    seen = []
    result = app.service.search.return_value
    app.service.search.side_effect = lambda *args, **kwargs: (seen.append(threading.get_ident()), result)[1]
    app.search()
    finish(app, lambda: not app.busy)
    assert seen and seen[0] != main_thread
    before = app.status.get()
    app.events.put((app.generation - 1, "error", "stale worker failure"))
    app._poll()
    assert app.status.get() == before


def test_preview_failure_is_visible_and_retryable(app):
    app.terms_box.current(2)
    app.search()
    finish(app, lambda: not app.busy)
    app.service.preview.side_effect = ValueError("untrusted response")
    app.load_preview()
    finish(app, lambda: not app.preview_busy)
    assert "Preview unavailable" in app.preview_message.get()
    assert "untrusted response" not in app.preview_message.get()
    assert str(app.preview_button["state"]) == "normal"


def test_preference_change_during_preview_does_not_display_late_image(app, record):
    app.terms_box.current(2)
    app.filter.set("All results")
    app.search()
    finish(app, lambda: not app.busy)
    app.terms_box.current(0)
    app.events.put((app.generation, "preview", (0, record[1])))
    app._poll()
    app.root.update()
    assert app.preview_photo is None and not app.photos
    assert "Preview was not displayed" in app.preview_message.get()


def test_image_link_works_for_blocked_review_and_unverified_results(app, record, monkeypatch):
    from iconpress.clients.windows import app as ui
    opened = []
    monkeypatch.setattr(ui.webbrowser, "open", opened.append)
    app.filter.set("All results")
    app.search()
    finish(app, lambda: not app.busy)
    assert "1 blocked" in app.summary.get()
    assert str(app.source_button["state"]) == "normal"
    app.source_button.invoke()
    assert opened[-1] == "https://commons.wikimedia.org/w/index.php?curid=123"
    app.terms_box.current(2)
    app.use.set("Brand identity")
    assert "1 review required" in app.summary.get()
    assert str(app.source_button["state"]) == "normal"
    assert str(app.preview_button["state"]) == "disabled"
    app.source_button.invoke()
    item = replace(record[0], evidence=None, asset=replace(record[0].asset,
                   discovery_id="12345678-1234-4234-8234-123456789abc", source="flickr"))
    app.session.results = replace(app.session.results, records=(item,))
    app.render()
    assert str(app.source_button["state"]) == "normal"
    app.source_button.invoke()
    assert opened[-1] == "https://openverse.org/image/12345678-1234-4234-8234-123456789abc/"
    app.service.preview.assert_not_called()
    assert ui.image_page(replace(item, asset=replace(item.asset, discovery_id="https://evil.invalid"))) is None
    app.session.results = None
    app.render()
    assert str(app.source_button["state"]) == "disabled"


def test_ai_interpretation_is_reviewed_before_search_and_preserves_preferences(app):
    app.review_box.invoke()
    from iconpress.domain.intent import IntentResult, ReasoningConfig, SearchIntent
    app.reasoning_config = ReasoningConfig("google", "synthetic-model")
    app.intent_service.parse = MagicMock(return_value=IntentResult(
        SearchIntent("red panda", "make an icon", "commercial"), "google", "synthetic-model", "synthetic-reported"))
    app.query.set("Find a red panda for my commercial app")
    app.interpret_button.invoke()
    assert str(app.search_button["state"]) == "disabled"
    finish(app, lambda: not app.busy)
    assert app.query.get() == "red panda"
    assert "synthetic-reported" in app.intent_message.get()
    assert app.terms_box.current() == 0 and app.use.get() == "Private use"
    app.service.search.assert_not_called()
    app.search()
    finish(app, lambda: not app.busy)
    app.service.search.assert_called_once_with("red panda", 10, "wikimedia", app.service.search.call_args.args[3], editing_preferences=app.session.preferences)


def test_ai_failure_and_late_result_do_not_replace_description(app):
    import threading
    from iconpress.domain.intent import IntentResult, ReasoningConfig, SearchIntent
    from iconpress.services.intent import IntentError
    app.reasoning_config = ReasoningConfig("openai", "synthetic-model")
    app.query.set("find a cat")
    app.intent_service.parse = MagicMock(side_effect=IntentError("AI failed; use keyword search."))
    app.interpret()
    finish(app, lambda: not app.busy)
    assert app.query.get() == "find a cat" and "AI failed" in app.status.get()
    app.service.search.assert_not_called()
    release = threading.Event()
    entered = threading.Event()
    def parse(*args):
        entered.set()
        release.wait(3)
        return IntentResult(SearchIntent("cat", "", "unspecified"), "openai", "synthetic-model", None)
    app.intent_service.parse = parse
    app.interpret()
    assert entered.wait(2)
    app.query.set("find a tree")
    release.set()
    finish(app, lambda: not app.busy)
    assert app.query.get() == "find a tree" and "ignored" in app.status.get()


def test_ai_settings_masks_key_and_clears_it_on_provider_switch(app):
    from tkinter import ttk
    window = app.open_ai_settings()
    panel = window.winfo_children()[0]
    widgets = panel.winfo_children()
    model = next(w for w in widgets if isinstance(w, ttk.Combobox) and str(w["state"]) == "normal")
    key = next(w for w in widgets if isinstance(w, ttk.Entry) and not isinstance(w, ttk.Combobox))
    assert str(key["show"]) == "*"
    model.set("synthetic-model")
    key.insert(0, "synthetic-key")
    provider = next(w for w in widgets if isinstance(w, ttk.Combobox))
    provider.set("anthropic")
    assert key.get() == "" and model.get() == "claude-haiku-5-5"
    window.destroy()


def test_guided_setup_navigates_and_uses_only_selected_provider_links(app, monkeypatch):
    from tkinter import ttk
    from iconpress.clients.windows import ai_settings
    from iconpress.clients.windows.provider_setup import SETUP
    opened = []
    monkeypatch.setattr(ai_settings.webbrowser, "open", opened.append)
    window = app.open_ai_settings()
    panel = window.winfo_children()[0]
    guide = next(w for w in panel.winfo_children() if isinstance(w, ttk.LabelFrame))
    def descendants(parent):
        return [child for w in parent.winfo_children() for child in [w, *descendants(w)]]
    def button(label):
        return next(w for w in descendants(guide) if isinstance(w, ttk.Button) and w.cget("text") == label)
    def copy():
        return " ".join(str(w.getvar(w.cget("textvariable"))) for w in descendants(guide)
                        if isinstance(w, ttk.Label) and w.cget("textvariable"))
    assert "Google Gemini" in copy() and "Free tier" in copy()
    assert opened == []
    assert str(button("Back")["state"]) == "disabled"
    button("Next step").invoke()
    assert "Create your key" in copy()
    button("Open sign-in / API keys").invoke()
    assert opened == [SETUP["google"]["signup"]]
    button("Next step").invoke()
    assert "exact API model ID" in copy()
    button("Next step").invoke()
    assert "does not validate access" in copy()
    assert str(button("Next step")["state"]) == "disabled"
    provider = next(w for w in panel.winfo_children() if isinstance(w, ttk.Combobox))
    provider.set("openai")
    assert "ChatGPT Plus" in copy() and "activate" in copy()
    button("Free tier / subscription benefits").invoke()
    assert opened[-1] == SETUP["openai"]["benefits"]
    provider.set("anthropic")
    assert "Claude Pro" in copy() and "linking" in copy()
    assert app.reasoning_config is None
    window.destroy()


def test_model_dropdowns_allow_custom_ids_and_keep_image_choice_out_of_intent(app):
    from tkinter import ttk
    from iconpress.clients.windows.provider_setup import TEXT_MODELS, GOOGLE_IMAGE_MODELS
    from iconpress.credentials.store import CredentialStore
    from iconpress.services.intent import IntentService
    app.intent_service = IntentService(CredentialStore(environ={}))
    window = app.open_ai_settings()
    panel = window.winfo_children()[0]
    text_model = next(w for w in panel.winfo_children() if isinstance(w, ttk.Combobox) and str(w["state"]) == "normal")
    assert text_model.get() == TEXT_MODELS["google"][0]
    assert tuple(text_model["values"]) == TEXT_MODELS["google"]
    image_panel = next(w for w in panel.winfo_children() if isinstance(w, ttk.LabelFrame) and w["text"] == "Google image editing")
    image_model = next(w for w in image_panel.winfo_children() if isinstance(w, ttk.Combobox))
    assert image_model.get() == GOOGLE_IMAGE_MODELS[0] == "gemini-nano-banana-3"
    assert str(image_model["state"]) == "normal"
    image_model.set("synthetic-custom-image")
    text_model.set("synthetic-custom-text")
    key = next(w for w in panel.winfo_children() if isinstance(w, ttk.Entry) and not isinstance(w, ttk.Combobox))
    key.insert(0, "synthetic-key")
    apply = next(w for w in panel.winfo_children() if isinstance(w, ttk.Button) and w["text"] == "Apply settings")
    apply.invoke()
    assert app.reasoning_config.model == "synthetic-custom-text"
    assert app.image_model == "synthetic-custom-image"
    assert app.reasoning_config.model != app.image_model
    window = app.open_ai_settings()
    panel = window.winfo_children()[0]
    text_model = next(w for w in panel.winfo_children() if isinstance(w, ttk.Combobox) and str(w["state"]) == "normal")
    assert text_model.get() == "synthetic-custom-text"
    window.destroy()


def test_editing_scope_and_bounded_limit(app):
    assert app.source.get() == "Find for editing"
    assert app.limit_box.instate(["readonly"])
    assert tuple(map(int, app.limit_box["values"])) == tuple(range(1, 21))
    app.limit_box.insert(0, "99")
    assert app.limit.get() == "10"
    app.source.set("All sources")
    app.search()
    finish(app, lambda: not app.busy)
    assert app.service.search.call_args.args[2] is None
    assert app.service.search.call_args.kwargs["editing_preferences"] is None


def test_direct_search_after_openverse_error(app):
    app.service.search.side_effect = AdvisorError("Openverse HTTP 403")
    app.search()
    finish(app, lambda: not app.busy)
    assert "Commons direct" in app.status.get()
    app.service.search.side_effect = None
    app.source.set("Commons direct")
    app.search()
    finish(app, lambda: not app.busy)
    assert app.service.search.call_args.args[2] == "commons_direct"
    assert app.service.search.call_args.kwargs["editing_preferences"] == app.session.preferences


def test_interpret_reuses_existing_google_key_without_setup(app, monkeypatch):
    from iconpress.credentials.store import CredentialStore
    from iconpress.domain.intent import IntentResult, SearchIntent
    from iconpress.clients.windows.provider_setup import TEXT_MODELS
    app.reasoning_config = None
    store = CredentialStore(environ={})
    store.set("google", "synthetic-google-key")
    app.intent_service.credentials = store
    app.open_ai_settings = MagicMock()
    text = "I am looking for a printing press for pictures"
    app.query.set(text)
    mock = MagicMock(return_value=IntentResult(SearchIntent("photo printing press", "", "unspecified"),
                                               "google", TEXT_MODELS["google"][0], None))
    monkeypatch.setattr("iconpress.orchestration.intent.parse_intent", mock)
    app.interpret_button.invoke()
    finish(app, lambda: not app.busy)
    app.open_ai_settings.assert_not_called()
    assert app.query.get() == "photo printing press"
    assert mock.call_args.args[:3] == (text, app.default_intent, "synthetic-google-key")
    app.service.search.assert_called_once()
    assert app.service.search.call_args.args[:3] == ("photo printing press", 10, "wikimedia")
    app.restore_button.invoke()
    assert app.query.get() == text
    mock.assert_called_once()


def test_missing_google_key_opens_setup_without_using_another_provider(app):
    from iconpress.credentials.store import CredentialStore
    vault = MagicMock()
    vault.get_password.return_value = None
    app.intent_service.credentials = CredentialStore(backend=vault, environ={"OPENAI_API_KEY": "synthetic-other"})
    app.open_ai_settings = MagicMock()
    app.query.set("a printing press")
    app.interpret_button.invoke()
    finish(app, lambda: not app.busy)
    app.open_ai_settings.assert_called_once()
    assert app.query.get() == "a printing press" and "key" in app.status.get()
    vault.get_password.assert_called_once_with("IconPress.reasoning", "google")


def test_ai_search_uses_selected_source_and_checks_results(app):
    from iconpress.domain.intent import IntentResult, SearchIntent
    app.source.set("Commons direct")
    app.limit.set("3")
    app.terms_box.current(2)
    app.intent_service.parse = MagicMock(return_value=IntentResult(
        SearchIntent("printing press", "", "unspecified"), "google", "mock", None))
    app.interpret_button.invoke()
    finish(app, lambda: not app.busy)
    app.service.search.assert_called_once()
    assert app.service.search.call_args.args[:3] == ("printing press", 3, "commons_direct")
    assert len(app.tree.get_children()) == 1
    assert app.terms_box.current() == 2


def test_changed_source_during_ai_requires_review(app):
    from iconpress.domain.intent import IntentResult, SearchIntent
    app.intent_service.parse = MagicMock(return_value=IntentResult(
        SearchIntent("printing press", "", "unspecified"), "google", "mock", None))
    app.interpret_button.invoke()
    app.source.set("Commons direct")
    finish(app, lambda: not app.busy)
    app.service.search.assert_not_called()
    assert "No new search" in app.result_message.get()
