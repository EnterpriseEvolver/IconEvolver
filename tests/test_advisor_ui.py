"""Opt-in actual Tk widget tests; HTTP/media mocked. ICONEVOLVER_TEST_TK=1."""

from dataclasses import replace
import os
import threading
import time
from unittest.mock import ANY, MagicMock

import pytest

from test_advisor import record  # shared synthetic raster/evidence fixture
from iconevolver.services.advisor import AdvisorError, AdvisorResults, AdvisorService
from iconevolver.domain.verification import utcnow

pytestmark = pytest.mark.skipif(os.environ.get("ICONEVOLVER_TEST_TK") != "1", reason="Set ICONEVOLVER_TEST_TK=1 with a working desktop Tk runtime")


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
    from iconevolver.clients.windows.app import AdvisorApp
    root = tk.Toplevel(tk_root)
    root.withdraw()
    service = AdvisorService()
    service.search = MagicMock(return_value=AdvisorResults("synthetic", (record[0],), 1, 0, utcnow().isoformat()))
    service.preview = MagicMock(return_value=record[1])
    service.viewing_preview = MagicMock(return_value=record[1])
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


def test_import_menu_opens_the_corresponding_picker(app, tmp_path, monkeypatch):
    from iconevolver.clients.windows import app as advisor

    export_folder = tmp_path / "prior-export"
    output_folder = tmp_path / "reformatted"
    image_picker = MagicMock(return_value="")
    folder_picker = MagicMock(return_value=str(export_folder))
    formats = MagicMock(side_effect=lambda parent, on_save: on_save(output_folder, "fit"))
    reexport = MagicMock()
    monkeypatch.setattr(advisor.filedialog, "askopenfilename", image_picker)
    monkeypatch.setattr(advisor.filedialog, "askdirectory", folder_picker)
    monkeypatch.setattr(advisor, "choose_formats", formats)
    monkeypatch.setattr(app, "export_saved", reexport)

    assert app.selected() is None
    assert app.import_menu_button.instate(["!disabled"])
    assert app.import_menu.entrycget(0, "label") == "Image file…"
    app.import_menu.invoke(0)
    image_picker.assert_called_once()
    folder_picker.assert_not_called()

    assert app.import_menu.entrycget(1, "label") == "Saved IconEvolver / IconPress export…"
    app.import_menu.invoke(1)
    folder_picker.assert_called_once()
    image_picker.assert_called_once()
    formats.assert_called_once()
    reexport.assert_called_once_with(str(export_folder), output_folder, "fit")

    app.busy = True
    app._busy_controls(True)
    assert app.import_menu_button.instate(["disabled"])
    app.import_menu.invoke(0)
    app.import_menu.invoke(1)
    image_picker.assert_called_once()
    folder_picker.assert_called_once()


def test_help_menu_opens_each_local_pdf_and_reports_errors(app, monkeypatch):
    from iconevolver.clients.windows import app as advisor
    from iconevolver.journeys import HELP_JOURNEYS, journey_pdf

    opened = MagicMock()
    monkeypatch.setattr(advisor.os, "startfile", opened, raising=False)
    assert app.help_button.cget("text") == "Help I Want To…"
    assert app.help_menu.index("end") == len(HELP_JOURNEYS) + 1
    for index, (label, filename) in enumerate(HELP_JOURNEYS):
        assert app.help_menu.entrycget(index, "label") == label
        app.help_menu.invoke(index)
        opened.assert_called_with(str(journey_pdf(filename)))
    assert opened.call_count == len(HELP_JOURNEYS)
    browse = MagicMock(return_value=True)
    monkeypatch.setattr(advisor.webbrowser, "open", browse)
    assert app.help_menu.entrycget(len(HELP_JOURNEYS) + 1, "label") == "About IconEvolver"
    app.help_menu.invoke(len(HELP_JOURNEYS) + 1)
    about = next(child for child in app.root.winfo_children()
                 if isinstance(child, advisor.tk.Toplevel) and child.title() == "About IconEvolver")
    panel = about.winfo_children()[0]
    header, links = panel.winfo_children()[:2]
    assert about.logo.width() == 128
    identity = header.winfo_children()[1]
    assert "IconEvolver™" in [widget.cget("text") for widget in identity.winfo_children()]
    assert "by EnterpriseEvolver.ai™" in [widget.cget("text") for widget in identity.winfo_children()]
    assert any(widget.cget("text") == advisor.TRADEMARK_NOTICE
               for widget in panel.winfo_children() if isinstance(widget, advisor.ttk.Label))
    assert advisor.TRADEMARK_NOTICE.startswith("IconEvolver™ and EnterpriseEvolver.ai™ are claimed trademarks.")
    for button in links.winfo_children():
        button.invoke()
    assert [call.args[0] for call in browse.call_args_list] == [
        "https://github.com/EnterpriseEvolver/IconEvolver", "https://apps.microsoft.com/detail/9n9jpv8gt3p3"]
    about.destroy()
    app.busy = True
    app._busy_controls(True)
    assert app.help_button.instate(["!disabled"])
    opened.side_effect = OSError
    app.help_menu.invoke(0)
    assert "Could not open the help PDF" in app.status.get()
    opened.reset_mock()
    monkeypatch.setattr(advisor, "journey_pdf", MagicMock(side_effect=FileNotFoundError))
    app.help_menu.invoke(0)
    assert "Help guide unavailable" in app.status.get()
    opened.assert_not_called()


def test_trademark_checklist_opens_bundled_pdf(app, monkeypatch):
    from iconevolver.clients.windows import trademark_window
    from iconevolver.journeys import USPTO_CHECKLIST_URL, uspto_checklist_pdf

    opened = MagicMock()
    browse = MagicMock(return_value=True)
    showerror = MagicMock()
    monkeypatch.setattr(trademark_window.os, "startfile", opened, raising=False)
    monkeypatch.setattr(trademark_window.webbrowser, "open", browse)
    monkeypatch.setattr(trademark_window.messagebox, "showerror", showerror)
    monkeypatch.setattr(trademark_window.TrademarkDialog, "refresh_allowance", lambda self: None)
    dialog = trademark_window.TrademarkDialog(app)
    try:
        dialog.checklist_button.invoke()
        opened.assert_called_once_with(str(uspto_checklist_pdf()))
        dialog.live_checklist_button.invoke()
        browse.assert_called_once_with(USPTO_CHECKLIST_URL)
        showerror.assert_not_called()
        opened.side_effect = OSError
        dialog.checklist_button.invoke()
        showerror.assert_called_once()
        showerror.reset_mock()
        browse.return_value = False
        dialog.live_checklist_button.invoke()
        showerror.assert_called_once()
    finally:
        dialog.window.destroy()


def test_trademark_name_research_gate(app, monkeypatch):
    from iconevolver.clients.windows import name_research_window, trademark_window
    from iconevolver.domain.intent import ReasoningConfig
    from iconevolver.providers import reasoning
    from iconevolver.services.name_research import Observation, Screening

    monkeypatch.setattr(trademark_window.TrademarkDialog, "refresh_allowance", lambda self: None)
    app.reasoning_config = ReasoningConfig("google", "synthetic")
    monkeypatch.setattr(app.intent_service.credentials, "get", lambda provider: "synthetic-key")
    monkeypatch.setattr(reasoning, "create_chat", MagicMock())
    monkeypatch.setattr(name_research_window.messagebox, "askyesno", lambda *args, **kwargs: True)
    assessment = MagicMock(side_effect=[Screening("suggestive", "Suggestive [1]."), Screening("generic", "Generic [1].")])
    lookup = MagicMock(return_value=[Observation("GitHub", "example", "Matches found", "Example project", "https://github.com/", "2026-12-22")])
    monkeypatch.setattr(name_research_window, "screen_candidate", assessment)
    monkeypatch.setattr(name_research_window, "research_usage", lookup)
    dialog = trademark_window.TrademarkDialog(app)
    research = dialog.open_name_research()
    try:
        research.name.insert(0, "Example")
        research.goods.insert(0, "Software")
        research.start_button.invoke()
        finish(app, lambda: research.start_button.instate(["!disabled"]))
        assert "Matches found" in research.output.get("1.0", "end")
        assert research.output.tag_ranges("pass")
        lookup.assert_called_once()
        research.start_button.invoke()
        finish(app, lambda: research.start_button.instate(["!disabled"]))
        assert "Generic" in research.output.get("1.0", "end")
        assert research.output.tag_ranges("review")
        lookup.assert_called_once()
    finally:
        research.window.destroy()
        dialog.window.destroy()


def test_local_visual_handoff_and_return(app, monkeypatch):
    from iconevolver.clients.windows import naming_shortlist_window
    check = MagicMock()
    monkeypatch.setattr(naming_shortlist_window, "check_candidate", check)
    original = app.query.get()
    prefs = app.session.preferences
    scope = app._scope()[1:]
    app.intent_result = object()
    shortlist = app.open_brand_shortlist()
    shortlist.description.insert(0, "Private software for converting images to icons")
    shortlist.manual.insert(0, "LeapFrame")
    shortlist.add_button.invoke()
    assert shortlist.open_visuals() is None
    iid, = shortlist.tree.get_children()
    shortlist.tree.selection_set(iid)
    picker = shortlist.open_visuals()
    picker.radios[1].invoke()
    assert picker.keywords.get() == "origami frog"
    picker.style.current(1)
    picker.apply_button.invoke()
    app.root.update()
    assert app.query.get() == "origami frog line art"
    assert app.intent_result is None
    assert app.original_description == original
    assert app.session.preferences == prefs and app._scope()[1:] == scope
    assert shortlist.window.state() == "withdrawn"
    assert app.open_brand_shortlist() is shortlist
    assert shortlist.tree.selection() == (iid,)
    assert shortlist.description.get().startswith("Private")
    check.assert_not_called()
    app.service.search.assert_not_called()
    app.restore_button.invoke()
    assert app.query.get() == original
    shortlist.window.destroy()
    assert app.brand_shortlist is None


def test_custom_visual_from_advisor_can_be_cancelled_and_edited(app, monkeypatch):
    from iconevolver.clients.windows import trademark_window
    monkeypatch.setattr(trademark_window.TrademarkDialog, "refresh_allowance", lambda self: None)
    advisor = trademark_window.TrademarkDialog(app)
    shortlist = advisor.open_naming_shortlist()
    shortlist.manual.insert(0, "MyOwnName")
    shortlist.add_button.invoke()
    shortlist.tree.selection_set(shortlist.tree.get_children()[0])
    original = app.query.get()
    first = shortlist.open_visuals()
    first.window.destroy()
    assert app.query.get() == original
    picker = shortlist.open_visuals()
    picker.radios[-1].invoke()
    picker.apply_button.invoke()
    assert app.query.get() == original
    picker.keywords.insert(0, "  fox in glasses  ")
    picker.radios[0].invoke()
    picker.radios[-1].invoke()
    app.busy = True
    picker.apply_button.invoke()
    assert app.query.get() == original
    app.busy = False
    picker.apply_button.invoke()
    assert app.query.get() == "fox in glasses"
    assert advisor.window.state() == "withdrawn"
    app.service.search.assert_not_called()
    assert app.open_brand_shortlist() is shortlist
    assert shortlist.hidden_windows == []
    shortlist.window.destroy()
    advisor.window.destroy()


def test_naming_shortlist_checks_only_selected_names(app, monkeypatch):
    from iconevolver.clients.windows import naming_shortlist_window, trademark_window
    from iconevolver.domain.intent import ReasoningConfig
    from iconevolver.providers import reasoning
    from iconevolver.services.name_research import Observation, Screening
    from iconevolver.services.naming_shortlist import CandidateResearch, Suggestion

    monkeypatch.setattr(trademark_window.TrademarkDialog, "refresh_allowance", lambda self: None)
    app.reasoning_config = ReasoningConfig("google", "synthetic")
    monkeypatch.setattr(app.intent_service.credentials, "get", lambda provider: "synthetic-key")
    monkeypatch.setattr(reasoning, "create_chat", MagicMock())
    monkeypatch.setattr(naming_shortlist_window.messagebox, "askyesno", lambda *args, **kwargs: True)
    local = MagicMock(return_value=[Suggestion("Watchpost", "related to vigilance"), Suggestion("Shield", "related concept")])
    monkeypatch.setattr(naming_shortlist_window, "suggest_names", local)
    def check(candidate, chat):
        status = "Matches found" if candidate.name == "ManualName" else "No results in query"
        return CandidateResearch(candidate, Screening("suggestive", "Suggestive [1]"),
                                 (Observation("GitHub", candidate.name, status, "Synthetic evidence", "https://github.com/", "2026-12-22"),))
    checked = MagicMock(side_effect=check)
    monkeypatch.setattr(naming_shortlist_window, "check_candidate", checked)
    dialog = trademark_window.TrademarkDialog(app)
    shortlist = dialog.open_naming_shortlist()
    try:
        shortlist.description.insert(0, "Threat modeling software")
        shortlist.generate_button.invoke()
        finish(app, lambda: shortlist.generate_button.instate(["!disabled"]))
        checked.assert_not_called()
        assert not shortlist.tree.selection()
        first, second = shortlist.tree.get_children()
        shortlist.manual.insert(0, "ManualName")
        shortlist.add_button.invoke()
        manual = shortlist.tree.get_children()[-1]
        shortlist.tree.selection_set((first, manual))
        shortlist.check_button.invoke()
        finish(app, lambda: shortlist.check_button.instate(["!disabled"]))
        assert [call.args[0].name for call in checked.call_args_list] == ["Watchpost", "ManualName"]
        assert shortlist.tree.item(first, "tags") == ("pass",)
        assert shortlist.tree.item(first, "values")[0] == "1"
        assert shortlist.tree.item(second, "values")[3] == "Unchecked"
        shortlist.tree.selection_set(first)
        shortlist.show_details()
        assert "No results in query" in shortlist.details.get("1.0", "end")
    finally:
        shortlist.window.destroy()
        dialog.window.destroy()


def test_image_terms_and_optional_export_context(app):
    assert app.terms_box.current() == 0
    assert str(app.terms_box["state"]) == "readonly"
    assert not app.advanced.grid_info()
    app.search()
    finish(app, lambda: not app.busy)
    for index, credit, share, hint in [(2, True, False, "BY 4.0"), (3, True, True, "BY-SA"),
                                      (1, False, False, "CC0 only")]:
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


def test_desktop_default_use_applies_before_first_search(app):
    assert app.use.get() == "Commercial / public software"
    assert app.session.preferences.intended_use == "commercial"
    app.search()
    finish(app, lambda: not app.busy)
    assert app.service.search.call_args.kwargs["editing_preferences"].intended_use == "commercial"
    app.use.set("Private use")
    assert app.session.preferences.intended_use == "private"
    app.service.search.assert_called_once()


def test_privacy_is_available_before_first_search_without_opening_browser(app, monkeypatch):
    import tkinter as tk
    from iconevolver.privacy import privacy_text
    browser = MagicMock()
    monkeypatch.setattr("iconevolver.clients.windows.privacy_window.webbrowser.open", browser)
    app.privacy_button.invoke()
    app.root.update()
    window = next(child for child in app.root.winfo_children()
                  if isinstance(child, tk.Toplevel) and child.title() == "IconEvolver - Privacy and support")
    def children(widget):
        for child in widget.winfo_children():
            yield child
            yield from children(child)
    text = next(child for child in children(window) if isinstance(child, tk.Text))
    assert str(text["state"]) == "disabled"
    assert text.get("1.0", "end-1c") == privacy_text()
    browser.assert_not_called()
    app.service.search.assert_not_called()
    window.destroy()


@pytest.mark.parametrize("scaling", [1.0, 1.5, 2.0, 3.0])
def test_privacy_actions_remain_visible_in_small_high_dpi_window(app, scaling):
    from tkinter import ttk
    from iconevolver.clients.windows.privacy_window import show_privacy
    previous = app.root.tk.call("tk", "scaling")
    window = None
    try:
        app.root.tk.call("tk", "scaling", scaling)
        app.root.deiconify()
        window = show_privacy(app.root)
        window.geometry("650x420")
        window.deiconify()
        window.update()
        panel = window.winfo_children()[0]
        actions = next(child for child in panel.winfo_children()
                       if isinstance(child, ttk.Frame))
        buttons = actions.winfo_children()
        assert [button["text"] for button in buttons] == ["Open support page", "Close"]
        for button in buttons:
            assert button.winfo_height() >= button.winfo_reqheight()
            bottom = button.winfo_rooty() - window.winfo_rooty() + button.winfo_height()
            assert bottom <= window.winfo_height()
        buttons[1].invoke()
        assert not window.winfo_exists()
        window = None
    finally:
        if window is not None:
            window.destroy()
        app.root.tk.call("tk", "scaling", previous)


def test_preferences_filters_preview_and_evidence(app):
    assert app.search_button["text"] == "Find & modify"
    app.search_button.invoke()
    assert app.editor_window is None
    finish(app, lambda: not app.busy)
    assert "1 evaluated" in app.summary.get() and "1 blocked" in app.summary.get()
    assert app.tree.get_children() == ("0",)
    assert app.filter.get() == "all"
    app.filter.set("all")
    assert len(app.tree.get_children()) == 1
    assert "ATTRIBUTION_DECLINED" in app.details["Decision & obligations"].get("1.0", "end")
    app.terms_box.current(3)
    assert "1 policy eligible" in app.summary.get()
    assert "Snapshot SHA-256" in app.details["Source evidence"].get("1.0", "end")
    app.load_preview()
    finish(app, lambda: not app.preview_busy)
    assert app.preview_photo is not None and len(app.thumbnails) == 1
    app.use.set("Brand identity")
    assert "1 review required" in app.summary.get()
    assert str(app.preview_button["state"]) == "normal"
    assert "view only" in app.preview_button["text"]
    app.service.search.assert_called_once()


def test_empty_failure_clear_previous_rows(app):
    app.filter.set("all")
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
    app.limit.set("101")
    app.search()
    app.service.search.assert_not_called()
    assert "50 or 100" in app.status.get()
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
    app.terms_box.current(3)
    app.search()
    finish(app, lambda: not app.busy)
    app.service.preview.side_effect = ValueError("untrusted response")
    app.service.viewing_preview.side_effect = ValueError("bad thumbnail")
    app.load_preview()
    finish(app, lambda: not app.preview_busy)
    assert "Preview unavailable" in app.preview_message.get()
    assert "untrusted response" not in app.preview_message.get()
    assert str(app.preview_button["state"]) == "normal"


def test_preference_change_during_preview_does_not_display_late_image(app, record):
    app.terms_box.current(3)
    app.filter.set("all")
    app.search()
    finish(app, lambda: not app.busy)
    app.terms_box.current(0)
    app.events.put((app.generation, "preview", (0, record[1])))
    app._poll()
    app.root.update()
    assert app.preview_photo is None and not app.photos
    assert "Preview was not displayed" in app.preview_message.get()


def test_image_link_works_for_blocked_review_and_unverified_results(app, record, monkeypatch):
    from iconevolver.clients.windows import app as ui
    opened = []
    monkeypatch.setattr(ui.webbrowser, "open", opened.append)
    app.filter.set("all")
    app.search()
    finish(app, lambda: not app.busy)
    assert "1 blocked" in app.summary.get()
    assert str(app.source_button["state"]) == "normal"
    app.source_button.invoke()
    assert opened[-1] == "https://commons.wikimedia.org/w/index.php?curid=123"
    app.terms_box.current(3)
    app.use.set("Brand identity")
    assert "1 review required" in app.summary.get()
    assert str(app.source_button["state"]) == "normal"
    assert str(app.preview_button["state"]) == "normal"
    assert "view only" in app.preview_button["text"]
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
    from iconevolver.domain.intent import IntentResult, ReasoningConfig, SearchIntent
    app.reasoning_config = ReasoningConfig("google", "synthetic-model")
    app.intent_service.parse = MagicMock(return_value=IntentResult(
        SearchIntent("red panda", "make an icon", "commercial"), "google", "synthetic-model", "synthetic-reported"))
    app.query.set("Find a red panda for my commercial app")
    app.interpret_button.invoke()
    assert str(app.search_button["state"]) == "disabled"
    finish(app, lambda: not app.busy)
    assert app.query.get() == "red panda"
    assert "synthetic-reported" in app.intent_message.get()
    assert app.terms_box.current() == 0 and app.use.get() == "Commercial / public software"
    app.service.search.assert_not_called()
    app.search()
    finish(app, lambda: not app.busy)
    app.service.search.assert_called_once_with("red panda", 20, None, ANY, editing_preferences=app.session.preferences, all_licenses=True, on_results=ANY)


def test_ai_failure_and_late_result_do_not_replace_description(app):
    import threading
    from iconevolver.domain.intent import IntentResult, ReasoningConfig, SearchIntent
    from iconevolver.services.intent import IntentError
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
    from iconevolver.clients.windows import ai_settings
    from iconevolver.clients.windows.provider_setup import SETUP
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
    from iconevolver.clients.windows.provider_setup import TEXT_MODELS, GOOGLE_IMAGE_MODELS
    from iconevolver.credentials.store import CredentialStore
    from iconevolver.services.intent import IntentService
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
    assert app.source.get() == "All sources"
    assert app.limit_box.instate(["readonly"])
    assert tuple(map(int, app.limit_box["values"])) == (10, 20, 50, 100)
    app.limit_box.insert(0, "99")
    assert app.limit.get() == "20"
    app.source.set("All sources")
    app.search()
    finish(app, lambda: not app.busy)
    assert app.service.search.call_args.args[2] is None
    assert app.service.search.call_args.kwargs["editing_preferences"] == app.session.preferences


def test_direct_search_after_openverse_error(app):
    app.source.set("Openverse for editing")
    app.service.search.side_effect = AdvisorError("Openverse HTTP 403")
    app.search()
    finish(app, lambda: not app.busy)
    assert "Commons direct" in app.status.get()
    app.service.search.side_effect = None
    assert app.retry_direct.winfo_manager() == "pack"
    assert app.service.search.call_count == 1
    app.retry_direct.invoke()
    finish(app, lambda: not app.busy)
    assert not app.retry_direct.winfo_manager()
    assert app.service.search.call_args.args[2] == "commons_direct"
    assert app.service.search.call_args.kwargs["editing_preferences"] == app.session.preferences


def test_interpret_reuses_existing_google_key_without_setup(app, monkeypatch):
    from iconevolver.credentials.store import CredentialStore
    from iconevolver.domain.intent import IntentResult, SearchIntent
    from iconevolver.clients.windows.provider_setup import TEXT_MODELS
    app.reasoning_config = None
    store = CredentialStore(environ={})
    store.set("google", "synthetic-google-key")
    app.intent_service.credentials = store
    app.open_ai_settings = MagicMock()
    text = "I am looking for a printing press for pictures"
    app.query.set(text)
    mock = MagicMock(return_value=IntentResult(SearchIntent("photo printing press", "", "unspecified"),
                                               "google", TEXT_MODELS["google"][0], None))
    monkeypatch.setattr("iconevolver.orchestration.intent.parse_intent", mock)
    app.interpret_button.invoke()
    finish(app, lambda: not app.busy)
    app.open_ai_settings.assert_not_called()
    assert app.query.get() == "photo printing press"
    assert mock.call_args.args[:3] == (text, app.default_intent, "synthetic-google-key")
    app.service.search.assert_called_once()
    assert app.service.search.call_args.args[:3] == ("photo printing press", 20, None)
    app.restore_button.invoke()
    assert app.query.get() == text
    mock.assert_called_once()


def test_missing_google_key_opens_setup_without_using_another_provider(app):
    from iconevolver.credentials.store import CredentialStore
    vault = MagicMock()
    vault.get_password.return_value = None
    app.intent_service.credentials = CredentialStore(backend=vault, environ={"OPENAI_API_KEY": "synthetic-other"})
    app.open_ai_settings = MagicMock()
    app.query.set("a printing press")
    app.interpret_button.invoke()
    finish(app, lambda: not app.busy)
    app.open_ai_settings.assert_called_once()
    assert app.query.get() == "a printing press" and "key" in app.status.get()
    assert vault.get_password.call_count == 2
    vault.get_password.assert_any_call("IconEvolver.reasoning", "google")
    vault.get_password.assert_any_call("IconPress.reasoning", "google")


def test_ai_search_uses_selected_source_and_checks_results(app):
    from iconevolver.domain.intent import IntentResult, SearchIntent
    app.source.set("Commons direct")
    app.limit.set("3")
    app.terms_box.current(3)
    app.intent_service.parse = MagicMock(return_value=IntentResult(
        SearchIntent("printing press", "", "unspecified"), "google", "mock", None))
    app.interpret_button.invoke()
    finish(app, lambda: not app.busy)
    app.service.search.assert_called_once()
    assert app.service.search.call_args.args[:3] == ("printing press", 3, "commons_direct")
    assert len(app.tree.get_children()) == 1
    assert app.terms_box.current() == 3


def test_changed_source_during_ai_requires_review(app):
    from iconevolver.domain.intent import IntentResult, SearchIntent
    app.intent_service.parse = MagicMock(return_value=IntentResult(
        SearchIntent("printing press", "", "unspecified"), "google", "mock", None))
    app.interpret_button.invoke()
    app.source.set("Openverse for editing")
    finish(app, lambda: not app.busy)
    app.service.search.assert_not_called()
    assert "No new search" in app.result_message.get()


def test_filter_menu_counts_follow_policy_without_search(app):
    menu = app.filter_menu
    assert app.filter_button["text"].strip() == "All images found (0)"
    app.search()
    finish(app, lambda: not app.busy)
    assert [menu.entrycget(i, "label").strip() for i in range(4)] == [
        "Available to use (0)", "All images found (1)",
        "Needs further verification (0)", "Excluded by license policy (1)"]
    menu.invoke(3)
    assert app.selected() == 0
    assert str(app.preview_button["state"]) == "normal"
    assert "view only" in app.preview_button["text"]
    app.terms_box.current(3)
    assert app.selected() is None and app.filter_button["text"].endswith("(0)")
    menu.invoke(0)
    assert app.selected() == 0 and app.filter_button["text"].endswith("(1)")
    app.use.set("Brand identity")
    menu.invoke(2)
    assert app.selected() == 0 and app.filter_button["text"].endswith("(1)")
    menu.invoke(1)
    assert app.filter.get() == "all"
    app.service.search.assert_called_once()
    app._show_filter_tip()
    assert app.filter_tip.winfo_exists()
    app._hide_filter_tip(None)
    assert app.filter_tip is None


@pytest.mark.parametrize("review", [False, True])
def test_view_only_thumbnail_cannot_authorize_an_edit(app, review):
    app.filter.set("all")
    if review:
        app.terms_box.current(3)
        app.use.set("Brand identity")
    app.search()
    finish(app, lambda: not app.busy)
    assert app.session.counts()["review" if review else "blocked"] == 1
    app.preview_button.invoke()
    finish(app, lambda: not app.preview_busy)
    assert "View only" in app.preview_message.get()
    assert app.preview["image"] and app.tree.item("0", "image")
    assert app.preview_photo is None and not app.photos
    for button in (app.edit_button, app.original_button):
        assert str(button["state"]) == "disabled"
    app.service.preview.assert_not_called()
    app.service.viewing_preview.assert_called_once()
    app.use.set("Private use")
    app.terms_box.current(3)
    assert app.preview_photo is None
    app.preview_button.invoke()
    finish(app, lambda: not app.preview_busy)
    assert app.preview_photo is not None
    app.use.set("Brand identity")
    assert app.preview["image"] and app.preview_photo is None
    app.search()
    assert not app.viewing_photos and not app.thumbnails
    finish(app, lambda: not app.busy)


def test_auto_preview_survives_source_expiry(app):
    app.filter.set("eligible")
    from datetime import timedelta
    app.terms_box.current(3)
    app.search()
    finish(app, lambda: bool(app.viewing_photos))
    assert app.preview["image"] and app.filter.get() == "eligible"
    row = app.session.results.records[0]
    expired = replace(row.evidence, retrieved_at_utc=(utcnow() - timedelta(minutes=16)).isoformat())
    app.session.results = replace(app.session.results, records=(replace(row, evidence=expired),))
    app.service.verifier = MagicMock()
    app.service.verifier.verify.return_value = row.evidence
    app._refresh_decisions()
    assert app.filter.get() == "eligible" and app.selected() == 0
    assert app.preview["image"] and "Refreshing license" in app.result_message.get()
    assert "Review required" not in app.tree.item("0", "values")
    assert "EVIDENCE_STALE" not in app.details["Decision & obligations"].get("1.0", "end")
    assert str(app.preview_button["state"]) == "normal"
    assert str(app.edit_button["state"]) == str(app.original_button["state"]) == "disabled"
    app.service.viewing_preview.assert_called_once()
    app.service.preview.assert_not_called()
    finish(app, lambda: not app.refresh_queue)
    assert app.selected() == 0 and app.preview["image"]
    assert app.session.counts()["eligible"] == 1
    assert str(app.edit_button["state"]) == str(app.original_button["state"]) == "normal"
    app.service.verifier.verify.assert_called_once()
    app.service.search.assert_called_once()


@pytest.mark.parametrize("review", [False, True])
def test_auto_preview_for_excluded_rows(app, review):
    app.filter.set("all")
    if review:
        app.terms_box.current(3)
        app.use.set("Brand identity")
    app.search()
    finish(app, lambda: bool(app.viewing_photos))
    assert app.preview["image"] and "View only" in app.preview_message.get()
    assert app.preview_photo is None and app.tree.item("0", "image")
    app.service.preview.assert_not_called()
    app.service.viewing_preview.assert_called_once()


def expire_rows(app):
    from datetime import timedelta
    results = app.session.results
    stamp = (utcnow() - timedelta(minutes=16)).isoformat()
    rows = tuple(replace(row, evidence=replace(row.evidence, retrieved_at_utc=stamp))
                 for row in results.records)
    app.session.results = replace(results, records=rows)
    app._refresh_decisions()


@pytest.mark.parametrize("failure", ["offline", "changed"])
def test_refresh_failure_stays_viewable_without_retry_loop(app, failure):
    app.terms_box.current(3)
    app.search()
    finish(app, lambda: bool(app.viewing_photos))
    app.service.verifier = MagicMock()
    if failure == "offline":
        app.service.verifier.verify.side_effect = OSError("private error")
    else:
        app.service.verifier.verify.return_value = replace(app.session.results.records[0].evidence, revision=888)
    expire_rows(app)
    finish(app, lambda: not app.refresh_queue)
    app.render()
    app._refresh_decisions()
    assert app.filter.get() == "all" and app.selected() == 0 and app.preview["image"]
    assert app.session.counts()["review"] == 1 and "private error" not in app.status.get()
    assert str(app.edit_button["state"]) == str(app.original_button["state"]) == "disabled"
    app.service.verifier.verify.assert_called_once()


def test_late_refresh_cannot_replace_a_new_search(app):
    app.terms_box.current(3)
    app.search()
    finish(app, lambda: not app.busy)
    release = threading.Event()
    initial = app.session.results.records[0]
    app.service.verifier = MagicMock()
    app.service.verifier.verify.side_effect = lambda _: release.wait(3) and initial.evidence
    expire_rows(app)
    stale = app.refresh_active
    app.search()
    release.set()
    finish(app, lambda: not app.busy)
    app._finish_refresh(0, stale, replace(initial), None)
    assert app.session.results.records[0] is initial and not app.refresh_queue


def test_refresh_rechecks_latest_preferences_and_prioritizes_selection(app):
    app.terms_box.current(3)
    data = app.service.search.return_value
    app.service.search.return_value = replace(data, records=(data.records[0], replace(data.records[0])))
    app.search()
    finish(app, lambda: not app.busy)
    app.tree.selection_set("1")
    app.service.verifier = MagicMock()
    app.service.verifier.verify.return_value = data.records[0].evidence
    expire_rows(app)
    assert app.refresh_active is app.session.results.records[1]
    app.use.set("Brand identity")
    finish(app, lambda: not app.refresh_queue)
    assert app.session.counts()["eligible"] == 0 and app.service.verifier.verify.call_count == 2
    assert not app.refresh_errors
    assert str(app.edit_button["state"]) == "disabled"


def test_all_licenses_scoped_acceptance_and_order(app, record):
    assert app.terms.get() == "All licenses" and app.filter.get() == "all"
    item = record[0]
    app.service.search.return_value = replace(app.service.search.return_value, records=(item, item))
    app.search()
    finish(app, lambda: not app.busy)
    assert app.tree.get_children() == ("0", "1")
    app.tree.selection_set("1")
    app.root.update()
    assert "ShareAlike" in app.accept_button["text"]
    app.accept_button.invoke()
    assert app.tree.get_children() == ("1", "0") and app.selected() == 1
    assert app.session.preferences_for(1).accepts_share_alike
    assert not app.session.preferences_for(0).accepts_credit
    assert app.session.counts()["eligible"] == 1
    assert str(app.original_button["state"]) == "normal"
    app.open_editor()
    assert app.editor_window.preferences is app.session.preferences_for(1)
    app.accept_button.invoke()
    assert not app.editor_window.valid()
    assert app.session.counts()["eligible"] == 0
    app.accept_button.invoke()
    app.use.set("Brand identity")
    assert not app.session.accepted and not app.accept_button.winfo_manager()
    assert not app.session.accept_terms(1)
    app.use.set("Commercial / public software")
    app.accept_button.invoke()
    assert app.session.accepted
    app.search()
    finish(app, lambda: not app.busy)
    assert not app.session.accepted and app.session.counts()["eligible"] == 0


@pytest.mark.parametrize("scope", ["All sources", "Openverse Commons"])
def test_openverse_browser_and_retry(app, record, monkeypatch, scope):
    from iconevolver.discovery.openverse import OpenverseClient, DiscoveryError
    from iconevolver.domain.assets import SearchResults
    browser = MagicMock(return_value=True)
    monkeypatch.setattr("webbrowser.open", browser)
    transport = MagicMock(side_effect=DiscoveryError("HTTP 403"))
    direct, verifier = MagicMock(), MagicMock()
    direct.search.return_value = SearchResults("test", (record[0].asset,), 1, 0, utcnow().isoformat())
    verifier.verify.return_value = record[0].evidence
    app.service.search = AdvisorService(OpenverseClient(transport), verifier, commons_search=direct).search
    app.source.set(scope)
    app.query.set("red & blue#test")
    app.search()
    finish(app, lambda: not app.busy)
    assert app.recovery.winfo_manager() and "403" in app.status.get()
    assert app.error_link.winfo_manager() and "403" in app.error_details
    assert "format=json" in app.error_details and "blue#test" not in app.error_details
    dialog = app.show_error_details()
    assert dialog.winfo_exists()
    dialog.destroy()
    assert bool(app.tree.get_children()) == (scope == "All sources")
    browser.assert_not_called()
    assert "Ctrl+A then Ctrl+C" in app.copy_hint["text"]
    assert app.import_button["text"] == "Import from clipboard"
    app.browser_button.invoke()
    browser.assert_called_once_with(transport.call_args.args[0])
    assert "red+%26+blue%23test" in app.recovery_url and "challenge" in app.status.get()
    browser.return_value = False
    app.browser_button.invoke()
    assert "Could not open" in app.status.get()
    transport.side_effect = None
    transport.return_value = b'{"results":[]}'
    app.retry_button.invoke()
    finish(app, lambda: not app.busy)
    assert not app.recovery.winfo_manager() and not app.recovery_url
    assert transport.call_count == 2
    assert not app.error_link.winfo_manager() and not app.error_details


@pytest.mark.parametrize("scope", ["All sources", "Openverse for editing"])
def test_browser_clipboard_import_preserves_results_until_success(app, record, monkeypatch, scope):
    from iconevolver.discovery.openverse import DiscoveryError
    from iconevolver.domain.assets import SearchResults
    direct, discovery, verifier = MagicMock(), MagicMock(), MagicMock()
    direct.search.return_value = SearchResults("test", (record[0].asset,), 1, 0, utcnow().isoformat())
    discovery.search.side_effect = DiscoveryError("HTTP 403")
    verifier.verify.return_value = None
    app.service.discovery = discovery
    app.service.commons_search = direct
    app.service.verifier = verifier
    del app.service.search
    clipboard = MagicMock(return_value="private unrelated text")
    monkeypatch.setattr(app.root, "clipboard_get", clipboard)
    app.source.set(scope)
    app.search()
    finish(app, lambda: not app.busy)
    before = app.session.results
    app.query.set("different")
    app.import_button.invoke()
    clipboard.assert_not_called()
    app.query.set("red panda")
    app.import_button.invoke()
    finish(app, lambda: not app.busy)
    assert app.session.results is before and "private" not in app.status.get()
    assert "JSON" in app.status.get() and app.recovery.winfo_manager()
    assert "JSON" in app.error_details and "private unrelated text" not in app.error_details
    clipboard.return_value = ('{"results":[{"id":"12345678-1234-4234-8234-123456789abc",'
                              '"title":"Browser hit","source":"wikimedia","provider":"wikimedia",'
                              '"url":"https://upload.wikimedia.org/wikipedia/commons/a/ab/Test.png",'
                              '"foreign_landing_url":"https://commons.wikimedia.org/wiki/File:Test.png"}]}')
    app.import_button.invoke()
    finish(app, lambda: not app.busy)
    assert not app.recovery.winfo_manager() and not app.recovery_url
    assert len(app.tree.get_children()) == (2 if scope == "All sources" else 1)
    assert any(row.asset.title == "Browser hit" for row in app.session.results.records)
    assert not app.session.counts()["eligible"] and "Imported 1 from the clipboard" in app.status.get()
    assert direct.search.call_count == (1 if scope == "All sources" else 0)
    discovery.search.assert_called_once()


def test_footer_keeps_full_error_and_clears_on_success(app):
    from iconevolver.services.advisor import AdvisorError
    app.service.search.side_effect = AdvisorError("Failure " * 50 + "end of message")
    app.search()
    finish(app, lambda: not app.busy)
    assert "end of message" in app.error_details and "end of message" not in app.status.get()
    app.service.search.side_effect = None
    app.search()
    finish(app, lambda: not app.busy)
    assert not app.error_details and not app.error_link.winfo_manager()


def test_retry_missing_commons_license(app, record):
    from iconevolver.domain.verification import fingerprint
    row, _ = record
    uri = "https://creativecommons.org/publicdomain/zero/1.0/"
    asset = replace(row.asset, license_code="cc0", license_version="1.0", declared_license_uri=uri)
    fresh = replace(row.evidence, asset_fingerprint=fingerprint(asset), license_uri=uri)
    failed = replace(fresh, page_id=None, revision=None, media_url=None, media_sha1=None,
                     license_uri=None, reasons=("SOURCE_UNAVAILABLE",))
    row = replace(row, asset=asset, evidence=failed)
    app.session.results = AdvisorResults("retry", (row,), 1, 0, utcnow().isoformat())
    app.filter.set("review")
    app.service.verifier = MagicMock()
    app.service.verifier.verify.side_effect = [failed, fresh]
    app.render()
    assert app.session.rows()[0][2].reason_codes == ("SOURCE_UNAVAILABLE",)
    assert app.review_license.instate(["disabled"])
    for expected in ("review", "eligible"):
        assert app.verify_license.instate(["!disabled"])
        app.verify_license.invoke()
        assert app.verify_license.instate(["disabled"])
        finish(app, lambda: not app.busy)
        assert app.session.rows()[0][2].status == expected
    assert app.selected() == 0 and app.filter.get() == "all"
    assert "Policy eligible" in app.tree.item("0", "values")
    assert "1 policy eligible" in app.summary.get()
    assert app.edit_button.instate(["!disabled"]) and app.original_button.instate(["!disabled"])
    assert app.review_license.instate(["!disabled"])
    app.service.search.assert_not_called()


def test_verify_does_not_accept_terms_or_bypass_provider(app, record):
    row, _ = record
    app.session.results = AdvisorResults("retry", (row,), 1, 0, utcnow().isoformat())
    app.filter.set("blocked")
    app.service.verifier = MagicMock()
    app.service.verifier.verify.return_value = row.evidence
    app.render()
    app.verify_license.invoke()
    finish(app, lambda: not app.busy)
    assert app.session.rows()[0][2].status == "blocked"
    app.accept_button.invoke()
    assert app.selected() == 0 and app.session.rows()[0][2].status == "eligible"
    assert app.edit_button.instate(["!disabled"])
    other = replace(row, asset=replace(row.asset, source="flickr"), evidence=None)
    app.session.results = replace(app.session.results, records=(other,))
    app.render()
    assert app.verify_license.instate(["disabled"])
    app.verify_source()
    app.service.verifier.verify.assert_called_once_with(row.asset)
