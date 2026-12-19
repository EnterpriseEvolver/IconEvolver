"""Actual Tk M5 workflow with synthetic images and fully injected offline providers."""

from io import BytesIO
import os
import threading
import time
from unittest.mock import MagicMock

from PIL import Image
import pytest

from test_advisor import record
from test_advisor_ui import app, tk_root, finish
from iconevolver.credentials.store import CredentialStore
from iconevolver.domain.editing import ImageResult
from iconevolver.services.editing import EditingService

pytestmark = pytest.mark.skipif(os.environ.get("ICONEVOLVER_TEST_TK") != "1", reason="Opt-in desktop Tk tests")


@pytest.fixture
def editor(app, record):
    source, original = record
    verifier = MagicMock(); verifier.verify.return_value = source.evidence
    output = BytesIO();Image.new("RGBA", (60, 30), (200, 30, 80, 180)).save(output, format="PNG")
    provider = MagicMock(); provider.edit.return_value = ImageResult(output.getvalue(), "image/png", "google", "synthetic-image", "synthetic-reported")
    credentials = CredentialStore(environ={}); credentials.set("google", "synthetic-key")
    service = EditingService(verifier, MagicMock(return_value=original), credentials,
                             editor_factory=lambda *args: provider)
    app.edit_service = service
    app.image_model = "synthetic-image"
    app.terms_box.current(3)
    app.filter.set("all")
    app.search();finish(app, lambda: not app.busy)
    window = app.open_editor()
    assert window is not None
    assert window.provider.get() == "Local"
    window.provider.set("Google")
    yield window, provider
    if not window.closed: window.close()


def finish_edit(editor):
    deadline = time.monotonic() + 6
    while editor.busy and time.monotonic() < deadline:
        editor.parent.root.update()
        time.sleep(.01)
    assert not editor.busy
    editor.parent.root.update()


@pytest.mark.parametrize("unavailable", [False, True])
def test_open_editor_loads_original_before_any_edit(editor, unavailable):
    window, provider = editor
    app = window.parent
    window.close()
    app.photos.clear()
    app.service.preview.reset_mock()
    if unavailable:
        app.service.preview.side_effect = OSError("synthetic media failure")
    window = app.open_editor()
    try:
        left, right = window.image_labels
        assert "loading the original" in left["text"]
        if unavailable:
            finish(app, lambda: "unavailable" in left["text"])
        else:
            finish(app, lambda: bool(left["image"]))
        app.service.preview.assert_called_once_with(window.record, window.preferences)
        assert not right["image"] and window.result is None
        assert window.export_button.instate(["disabled"])
        provider.edit.assert_not_called()
        provider.create.assert_not_called()
    finally:
        window.close()


def test_generate_compare_and_export_actual_widgets(editor, tmp_path):
    window, provider = editor
    assert str(window.export_button["state"]) == "disabled"
    assert "paid" in window.generate_button["text"]
    window.prompt.set("Add a small circle")
    window.generate_button.invoke()
    assert window.parent.editing_active
    finish_edit(window)
    assert window.result and len(window.photos) == 2
    assert "synthetic-reported" in window.metadata.get()
    assert str(window.export_button["state"]) == "normal"
    window.export_to(tmp_path / "new export")
    finish_edit(window)
    assert (tmp_path / "new export" / "icon.ico").exists()
    assert "Export complete" in window.message.get()
    provider.edit.assert_called_once()


def test_noneligible_ui_cannot_open_editor(app):
    app.filter.set("all");app.search();finish(app, lambda: not app.busy)
    assert str(app.edit_button["state"]) == "disabled"
    assert app.open_editor() is None


def test_changed_preferences_during_edit_discards_output(editor):
    window, provider = editor
    release, entered = threading.Event(), threading.Event()
    result = provider.edit.return_value
    def edit(*args):
        entered.set();release.wait(3);return result
    provider.edit.side_effect = edit
    window.generate()
    assert entered.wait(2)
    window.parent.terms_box.current(0)
    release.set()
    finish_edit(window)
    assert window.result is None and not window.photos
    assert str(window.export_button["state"]) == "disabled"
    assert not window.service._edits


def test_failed_regeneration_clears_previous_result(editor):
    window, provider = editor
    window.generate();finish_edit(window)
    assert window.result
    provider.edit.side_effect = RuntimeError("synthetic-key private failure")
    window.generate();finish_edit(window)
    assert window.result is None and len(window.photos) == 1
    assert "failed" in window.image_labels[1]["text"]
    assert str(window.export_button["state"]) == "disabled"
    assert "synthetic-key" not in window.message.get()


def test_error_details_reach_actual_widgets_and_clear_on_next_attempt(editor):
    from tkinter.scrolledtext import ScrolledText
    from iconevolver.domain.editing import ImageProviderError
    window, provider = editor
    provider.edit.side_effect = ImageProviderError("Google HTTP 400: open Error details", {
        "response": {"http_status": 400, "error": {"message": "Unsupported image size synthetic-key"}}})
    window.generate();finish_edit(window)
    assert "HTTP 400" in window.message.get()
    assert str(window.details_button["state"]) == "normal"
    popup = window.show_diagnostic()
    def descendants(widget):
        for child in widget.winfo_children():
            yield child
            yield from descendants(child)
    contents = next(w for w in descendants(popup) if isinstance(w, ScrolledText)).get("1.0", "end")
    assert "Unsupported image size" in contents and "synthetic-key" not in contents
    assert window.result is None and str(window.export_button["state"]) == "disabled"
    popup.destroy()
    provider.edit.side_effect = RuntimeError("unhandled private exception")
    window.generate();finish_edit(window)
    assert window.diagnostic is None and str(window.details_button["state"]) == "disabled"


def test_prompt_changes_require_regeneration_before_export(editor, tmp_path):
    window, provider = editor
    old_prompt = window.prompt.get()
    window.generate();finish_edit(window)
    window.prompt.set("Different instructions")
    assert str(window.export_button["state"]) == "disabled"
    window.export_to(tmp_path / "must not exist")
    assert not (tmp_path / "must not exist").exists()
    window.prompt.set(old_prompt)
    assert str(window.export_button["state"]) == "normal"


def test_new_search_revokes_old_editor(editor):
    window, provider = editor
    window.parent.search()
    assert not window.valid()
    finish(window.parent, lambda: not window.parent.busy)
    assert str(window.generate_button["state"]) == "disabled"


def test_close_during_request_blocks_late_result(editor):
    window, provider = editor
    release, entered = threading.Event(), threading.Event()
    result = provider.edit.return_value
    def edit(*args):
        entered.set();release.wait(3);return result
    provider.edit.side_effect = edit
    window.generate();assert entered.wait(2)
    window.close();release.set()
    deadline = time.monotonic() + 3
    while window.events.empty() and time.monotonic() < deadline:
        window.parent.root.update();time.sleep(.01)
    assert not window.service._edits and not window.parent.editing_active


def test_openai_key_setup_and_switch_prevents_stale_export(editor):
    from tkinter import ttk
    from dataclasses import replace
    window, provider = editor
    window.provider.set("OpenAI")
    assert window.model.get().startswith("gpt-image-")
    dialog = window.setup_key()
    controls = dialog.winfo_children()[0].winfo_children()
    entry = next(w for w in controls if isinstance(w, ttk.Entry))
    assert entry["show"] == "*"
    entry.insert(0, "synthetic-openai-key")
    next(w for w in controls if isinstance(w, ttk.Button)).invoke()
    assert window.service.credentials.get("openai") == "synthetic-openai-key"
    assert window.service.credentials.get("google") == "synthetic-key"
    provider.edit.assert_not_called()
    provider.edit.return_value = replace(provider.edit.return_value, provider="openai", requested_model=window.model.get())
    window.generate_button.invoke()
    finish_edit(window)
    assert window.result.provider == "openai" and window.export_button.instate(["!disabled"])
    window.provider.set("Google")
    assert window.export_button.instate(["disabled"])
    provider.edit.assert_called_once()


@pytest.mark.parametrize("style", ["Rounded square", "Circle", "Square crop"])
def test_free_edit_export_without_keys_or_upload(editor, tmp_path, style):
    import json
    window, provider = editor
    window.service.credentials.get = MagicMock(side_effect=AssertionError("no key access"))
    window.provider.set("Local")
    window.model.set(style)
    assert window.key_button.instate(["disabled"]) and window.model_box.instate(["readonly"])
    window.generate_button.invoke()
    finish_edit(window)
    assert window.result.provider == "local"
    assert len(window.photos) == 2
    assert window.community_button.instate(["disabled"])
    dest = tmp_path / "free"
    window.export_to(dest)
    finish_edit(window)
    with Image.open(dest / "edited.png") as icon:
        assert icon.size == (1024, 1024)
        assert icon.getpixel((0, 0))[3] == (255 if style == "Square crop" else 0)
    data = json.loads((dest / "provenance.json").read_text())
    assert data["provider"] == "local" and style in data["modifications"][0]
    assert "AI-assisted" not in (dest / "ATTRIBUTION.txt").read_text()
    provider.edit.assert_not_called()
    window.service.credentials.get.assert_not_called()


@pytest.mark.parametrize("configured", [False, True])
def test_save_to_community_beside_library_saves_verified_remix(editor, tmp_path, monkeypatch, configured):
    from dataclasses import replace
    from urllib.parse import parse_qs, urlsplit
    from iconevolver.clients.windows import export_options
    from iconevolver.clients.windows import edit_window
    from iconevolver.domain.verification import fingerprint
    from iconevolver.services import community as shared, community_pack, itch

    window, provider = editor
    app = window.parent
    item = window.record
    uri = itch.CC0_URL
    asset = replace(item.asset, license_code="cc0", license_version="1.0", declared_license_uri=uri,
                    normalized_license_uri=uri)
    evidence = replace(item.evidence, asset_fingerprint=fingerprint(asset), license_uri=uri)
    window.close()
    settings = shared.CommunitySettings("https://community.example.com",
                                        "https://raw.githubusercontent.com/test/catalog/main/catalog.json") if configured else None
    monkeypatch.setattr(app, "community_settings", settings)
    app.session.results = replace(app.session.results, records=(replace(item, asset=asset, evidence=evidence),))
    app.edit_service.verifier.verify.return_value = evidence
    window = app.open_editor()
    try:
        window.window.geometry("900x660")
        app.root.update()
        library, community = window.library_button, window.community_button
        assert community["text"] == "Save to Community..."
        assert community.winfo_y() == library.winfo_y()
        assert community.winfo_x() >= library.winfo_x() + library.winfo_width()
        assert community.winfo_width() == community.winfo_reqwidth()
        assert community.instate(["disabled"])
        window.generate_button.invoke()
        finish_edit(window)
        assert community.instate(["!disabled"]), window.message.get()
        consent = MagicMock(side_effect=[False, True])
        review = MagicMock(side_effect=lambda parent, title, keywords: community_pack.draft_details(title, keywords))
        monkeypatch.setattr(edit_window, "review_community_details", review)
        path = tmp_path / (community_pack.title_slug(window.artwork_title(90)) + "-test.zip")
        choose_path = MagicMock(return_value=str(path))
        browser = MagicMock(return_value=True)
        monkeypatch.setattr(export_options.messagebox, "askyesno", consent)
        monkeypatch.setattr(export_options.filedialog, "asksaveasfilename", choose_path)
        monkeypatch.setattr("webbrowser.open", browser)
        community.invoke()
        choose_path.assert_not_called()
        community.invoke()
        finish_edit(window)
        receipt, details = community_pack.read_pack(path.read_bytes(), include_draft=True)
        assert details["title"] == community_pack.draft_title(window.artwork_title(90))
        assert receipt["source"] == {
            "kind": "commons-remix", "page_id": evidence.page_id, "revision": evidence.revision,
            "media_sha1": evidence.media_sha1}
        if configured:
            url = urlsplit(browser.call_args.args[0])
            assert url.netloc == "community.example.com"
            assert parse_qs(url.query)["filename"] == [path.name]
            assert "prefilled" in window.message.get()
        else:
            assert "Upload it" in window.message.get()
            browser.assert_not_called()
        provider.edit.assert_not_called()
    finally:
        window.close()


def test_export_options_select_teams(editor, tmp_path, monkeypatch):
    from tkinter import ttk
    from iconevolver.clients.windows import export_options
    window, provider = editor
    window.generate()
    finish_edit(window)
    monkeypatch.setattr(export_options.filedialog, "askdirectory", lambda **kwargs: str(tmp_path))
    dialog = window.choose_export()
    widgets = dialog.winfo_children()[0].winfo_children()
    next(w for w in widgets if isinstance(w, ttk.Radiobutton) and w["value"] == "crop").invoke()
    next(w for w in widgets if isinstance(w, ttk.Button)).invoke()
    finish_edit(window)
    assert list(tmp_path.glob("IconEvolver-*/teams-background.png"))
    provider.edit.assert_called_once()


def test_brand_dialog_checks_source_and_disables_sharing(editor, tmp_path, monkeypatch):
    from iconevolver.clients.windows import brand_window

    window, provider = editor
    app = window.parent
    window.close()
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    provider.create.return_value = provider.edit.return_value
    creator = app.open_creator()
    creator.prompt.set("Synthetic logo")
    creator.generate()
    finish_edit(creator)
    destination = tmp_path / "brand"
    monkeypatch.setattr(brand_window, "choose_destination", lambda _: destination)
    dialog = creator.choose_brand_export()
    dialog.mark.set("Synthetic mark")
    dialog.owner.set("Example owner")
    assert dialog.save_button.instate(["disabled"]) and not dialog.add_tm.get()
    dialog.check_button.invoke()
    finish(app, lambda: dialog.checked)
    assert "Text-only" in dialog.status.get()
    dialog.add_tm.set(True)
    dialog.save_button.invoke()
    finish_edit(creator)
    assert (destination / "TRADEMARKS.txt").exists(), creator.message.get()
    assert creator.community_button.instate(["disabled"]) and creator.share_button.instate(["disabled"])
    provider.create.assert_called_once()
    creator.close()


def test_save_original_without_edit(editor, tmp_path, monkeypatch):
    from iconevolver.clients.windows import export_options
    window, provider = editor
    app = window.parent
    window.close()
    monkeypatch.setattr(export_options.filedialog, "askdirectory", lambda **kwargs: str(tmp_path))
    app.edit_service.credentials.get = MagicMock(side_effect=AssertionError("no key access"))
    app.original_button.invoke()
    finish(app, lambda: not app.busy)
    assert "Export complete" in app.status.get(), app.status.get()
    dest = next(tmp_path.glob("IconEvolver-*"))
    assert next(dest.glob("original.*")).read_bytes() == app.edit_service.media_fetch.return_value
    assert "Source image unchanged" in (dest / "ATTRIBUTION.txt").read_text()
    assert (dest / "icon.ico").is_file()
    with Image.open(dest / "teams-background.png") as background:
        assert background.size == (1920, 1080)
    provider.edit.assert_not_called()
    app.edit_service.credentials.get.assert_not_called()
    app.terms_box.current(0)
    assert app.original_button.instate(["disabled"])


def test_create_with_selected_record_sends_only_prompt(editor, tmp_path, monkeypatch):
    window, provider = editor
    app = window.parent
    window.close()
    app.query.set("printing press cartoon")
    provider.create.return_value = provider.edit.return_value
    assert app.create_button["text"] == "Create from scratch..."
    app.create_button.invoke()
    creator = app.editor_window
    assert creator.creating and "Create from scratch" in creator.window.title()
    assert creator.provider.get() == "Google"
    assert creator.record is None and "printing press cartoon" in creator.prompt.get()
    assert "Local" not in creator.provider_box["values"]
    provider.create.assert_not_called()
    creator.generate_button.invoke()
    finish_edit(creator)
    assert creator.valid() and creator.result and len(creator.photos) == 1
    from iconevolver.clients.windows import export_options
    monkeypatch.setattr(export_options.filedialog, "askdirectory", lambda **kwargs: str(tmp_path))
    creator.export_button.invoke()
    finish_edit(creator)
    dest = next(tmp_path.glob("IconEvolver-*"))
    assert (dest / "generated.png").read_bytes() == provider.create.return_value.data
    assert (dest / "icon.ico").is_file() and (dest / "teams-background.png").is_file()
    provider.create.assert_called_once_with(creator.prompt.get())
    provider.edit.assert_not_called()
    creator.close()


def test_cartoon_search_suggests_edit_but_does_not_send(editor):
    window, provider = editor
    app = window.parent
    window.close()
    app.query.set("printing press cartoon")
    app.search()
    finish(app, lambda: not app.busy)
    assert app.service.search.call_args.kwargs["plan"].style == "cartoon"
    result = app.open_editor()
    assert "cartoon" in result.prompt.get() and "printing press" in result.prompt.get()
    provider.edit.assert_not_called()
    result.close()


def test_google_cost_links_open_only_official_pages(editor, monkeypatch):
    window, provider = editor
    opened = []
    monkeypatch.setattr("webbrowser.open", opened.append)
    assert window.google_costs.winfo_manager() == "pack"
    for button in window.google_costs.winfo_children():
        button.invoke()
    assert opened == ["https://aistudio.google.com/spend", "https://aistudio.google.com/billing"]
    for name in ("OpenAI", "Local"):
        window.provider.set(name)
        assert not window.google_costs.winfo_manager()
    provider.edit.assert_not_called()


def test_open_editor_resumes_only_after_refresh(editor):
    from datetime import timedelta
    from dataclasses import replace
    from iconevolver.domain.verification import utcnow
    window, provider = editor
    app = window.parent
    original = window.record
    expired = replace(original, evidence=replace(original.evidence,
                      retrieved_at_utc=(utcnow() - timedelta(minutes=16)).isoformat()))
    app.session.results = replace(app.session.results, records=(expired,))
    window.record = expired
    app.service.verifier = MagicMock()
    app.service.verifier.verify.return_value = original.evidence
    app._refresh_decisions()
    assert not window.valid() and str(window.generate_button["state"]) == "disabled"
    window.generate()
    provider.edit.assert_not_called()
    finish(app, lambda: not app.refresh_queue)
    assert window.valid() and str(window.generate_button["state"]) == "normal"
    assert window.record is app.session.results.records[0] and window.record is not expired
    provider.edit.assert_not_called()

def test_share_from_scratch(editor, tmp_path, monkeypatch):
    from iconevolver.services import itch
    window, provider = editor
    app = window.parent
    window.close()
    provider.create.return_value = provider.edit.return_value
    app.create_button.invoke()
    creator = app.editor_window
    creator.prompt.set("Synthetic poker dog")
    assert creator.share_button["style"] == "Accent.TButton"
    assert creator.share_button.instate(["disabled"])
    creator.generate()
    finish_edit(creator)
    monkeypatch.setattr(itch, "home", lambda: tmp_path)
    upload = MagicMock()
    monkeypatch.setattr(itch, "push", upload)
    dialog = creator.share()
    assert dialog.license_text == itch.CC0_NOTICE
    assert not dialog.credit.get() and not dialog.consent.get()
    clear, copy = MagicMock(), MagicMock()
    monkeypatch.setattr(dialog.window, "clipboard_clear", clear)
    monkeypatch.setattr(dialog.window, "clipboard_append", copy)
    dialog.copy.invoke()
    clear.assert_called_once()
    copy.assert_called_once_with(itch.CC0_NOTICE)
    assert not dialog.consent.get()
    upload.assert_not_called()
    assert dialog.include.get() and dialog.title.get() == "Poker Dog"
    assert dialog.send["text"] == "Save ZIP & open itch.io..."
    dialog.title.set("Against all odds")
    dialog.url.set("bob/pack")
    assert dialog.credit.get() == "bob"
    dialog.remember_project()
    dialog.credit.set("Ada")
    dialog.url.set("artist/icons")
    exe = tmp_path / "butler.exe"
    exe.touch()
    dialog.exe.set(str(exe))
    dialog.send.invoke()
    upload.assert_not_called()
    dialog.consent.set(True)
    dialog.send.invoke()
    finish(app, lambda: not dialog.busy)
    upload.assert_called_once()
    assert dialog.heading == "Upload accepted by itch.io"
    assert not (tmp_path / "community").exists()
    assert not dialog.consent.get()
    dialog.close()
    again = creator.share()
    assert again.credit.get() == "Ada" and again.url.get() == "https://artist.itch.io/icons"
    assert again.title.get() == "Poker Dog" and not again.consent.get()
    assert again.exe.get() == str(exe)
    again.consent.set(True)
    again.picker.current(1)
    again.picker.event_generate("<<ComboboxSelected>>")
    assert again.credit.get() == "bob" and not again.consent.get()
    again.close()
    browser = MagicMock(return_value=True)
    monkeypatch.setattr("webbrowser.open", browser)
    monkeypatch.setattr(itch, "find_butler", lambda: "")
    for sharing in (True, False):
        manual = creator.share()
        manual.include.set(sharing)
        manual.consent.set(True)
        path = tmp_path / f"manual-{sharing}.zip"
        monkeypatch.setattr("tkinter.filedialog.asksaveasfilename", lambda **kw: str(path))
        manual.send.invoke()
        finish(app, lambda: not manual.busy)
        assert path.is_file()
        assert manual.heading == ("ZIP saved. Upload still needed." if sharing else "ZIP saved on this PC")
        browser.assert_called_once_with("https://itch.io/dashboard")
        upload.assert_called_once()
        manual.close()
    creator.close()


def test_public_words():
    from iconevolver.clients.windows.itch_window import suggested_title
    assert suggested_title("A cartoon of a detective dog", "1234") == "Cartoon Detective Dog"
    assert suggested_title("my private family address 125", "1234") == "IconEvolver 1234"
