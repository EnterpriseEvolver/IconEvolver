"""Synthetic local files and offline provider doubles only."""

from io import BytesIO
import json
import os
from unittest.mock import MagicMock

from PIL import Image
import pytest

from iconpress.domain.editing import ImageEditConfig, ImageResult
from iconpress.domain.verification import Preferences
from iconpress.services import image_library as library
from iconpress.services.editing import EditingService
from iconpress.services.internal_image import InternalEditor, InternalError, Options
from test_internal_image import artwork


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    return artwork(tmp_path / "studio.png")


def test_snapshot_roundtrip(source):
    editor = InternalEditor(source, Preferences())
    assert not (source.parent / "IconPress").exists()
    orig = source.read_bytes()
    source.rename(source.with_name("moved.png"))
    key = editor.save_draft("", "", Options())
    settings = Options("Circle", 90, True, 180, 10, 90, 75, 110)
    assert editor.save_draft("Test", "432", settings) == key
    assert len(library.recent()) == 1
    draft = library.load(key)
    assert draft.source == orig and "confirmed" not in draft.settings
    reopened = InternalEditor(draft, Preferences())
    assert reopened.settings == ("Test", "432", settings)
    with pytest.raises(InternalError):
        reopened.export(source.parent / "export")
    with library._database() as db:
        db.execute("UPDATE drafts SET source=?", (b"corrupt",))
    with pytest.raises(library.LibraryError):
        library.load(key)
    library.remove(key)
    assert not library.recent()
    with pytest.raises(library.LibraryError):
        editor.save_draft("", "", settings)


def test_adjustments(source):
    image = Image.new("RGBA", (200, 100), "red")
    image.paste("blue", (100, 0, 200, 100))
    image.save(source)
    editor = InternalEditor(source, Preferences())
    for x, color in ((0, (127, 0, 0)), (100, (0, 0, 127))):
        out = editor.apply("Test", "", True, Options(zoom=200, horizontal=x, brightness=50))
        with Image.open(BytesIO(out)) as result:
            assert result.getpixel((512, 512)) == (*color, 255)
    for invalid in (dict(horizontal=-1), dict(vertical=True), dict(zoom=99), dict(contrast=201)):
        with pytest.raises(InternalError):
            Options(**invalid)


def test_private_ai_and_draft(source):
    editor = InternalEditor(source, Preferences())
    credentials, adapter = MagicMock(), MagicMock()
    credentials.get.return_value = "mock-key"
    config = ImageEditConfig("google", "test-model")
    service = EditingService(None, None, credentials, editor_factory=lambda cfg, key: adapter)

    def request(consent, valid=lambda: True):
        return editor.edit_with_ai(service, "make blue", config, upload_confirmed=consent,
                                   context_valid=valid)
    with pytest.raises(InternalError):
        request(True)
    editor.apply("Studio", "Ticket", True, Options("Circle"))
    for consent in (False, None, 1):
        with pytest.raises(InternalError):
            request(consent)
    credentials.get.assert_not_called()
    with pytest.raises(InternalError):
        request(True, MagicMock(side_effect=[True, False]))
    adapter.edit.assert_not_called()
    adapter.edit.return_value = ImageResult(source.read_bytes(), "image/png", "google", "test-model", "version-a")
    result = request(True)
    data, prompt = adapter.edit.call_args.args
    assert prompt == "make blue" and b"private metadata" not in data
    with Image.open(BytesIO(data)) as image:
        assert image.size == (1024, 1024) and image.getpixel((0, 0)) == (0, 0, 0, 0)
    assert not library.recent()
    draft = library.load(result.save_draft(*result.settings))
    assert "make blue" not in draft.settings and b"private metadata" not in draft.source
    resumed = InternalEditor(draft, Preferences())
    resumed.apply("Test", "", True, Options())
    folder = resumed.export(source.parent / "export")
    record = json.loads((folder / "provenance.json").read_text())
    assert record["provider"] == "google" and record["ai_edit"]["reported_model"] == "version-a"
    adapter.edit.assert_called_once()
    adapter.edit.return_value = ImageResult(data, "image/png", "openai", "test-model")
    with pytest.raises(InternalError):
        request(True)
    adapter.edit.side_effect = RuntimeError("mock-key")
    with pytest.raises(InternalError) as exc:
        request(True)
    assert "mock-key" not in str(exc.value)


@pytest.mark.skipif(os.environ.get("ICONPRESS_TEST_TK") != "1", reason="Desktop Tk")
def test_resume(source, monkeypatch):
    import tkinter as tk
    from test_advisor_ui import finish
    from iconpress.clients.windows import internal_window as ui
    from iconpress.clients.windows.app import AdvisorApp
    from iconpress.services.community import CommunitySettings
    settings = CommunitySettings("https://community.example.com", "https://raw.githubusercontent.com/test/catalog/main/catalog.json")
    monkeypatch.setattr(CommunitySettings, "for_desktop", lambda: settings)
    root = tk.Tk()
    app = AdvisorApp(root)
    try:
        root.update()
        a, b = app.import_menu_button, app.create_button
        assert a.winfo_rootx() < b.winfo_rootx()
        assert abs((a.winfo_rooty() + a.winfo_height() / 2) - (b.winfo_rooty() + b.winfo_height() / 2)) <= 1
        assert a["style"] == "Accent.TMenubutton" and b["style"] == "Accent.TButton"
        root.geometry("1080x760")
        root.update_idletasks()
        community, library_button = app.community_button, app.library_button
        assert community.winfo_rooty() == library_button.winfo_rooty()
        assert library_button.winfo_rootx() == community.winfo_rootx() + community.winfo_width() + 8
        assert library_button.winfo_width() == library_button.winfo_reqwidth()
        assert library_button["style"] == community["style"]
        w = ui.InternalWindow(app, source)
        finish(app, lambda: not w.busy)
        w.adjustments["contrast"].set(140)
        w.owner.set("Studio")
        w.consent.invoke()
        w.draft_button.invoke()
        finish(app, lambda: not w.busy)
        w.close()
        browser = app.open_library()
        w = browser.resume()
        finish(app, lambda: not w.busy)
        assert w.owner.get() == "Studio" and not w.confirmed.get()
        assert w.adjustments["contrast"].get() == 140
        assert w.ai_button.instate(["disabled"])
        w.consent.invoke()
        w.apply_button.invoke()
        finish(app, lambda: not w.busy)
        assert w.ai_button.instate(["!disabled"])
        service = app.edit_service = MagicMock()
        service.credentials.get.return_value = "mock-key"
        confirm = MagicMock(side_effect=[False, True])
        monkeypatch.setattr(ui.messagebox, "askyesno", confirm)
        w.ai_button.invoke()
        dialog = root.grab_current()
        widgets = dialog.winfo_children()[0].winfo_children()
        entry = next(child for child in widgets if child.winfo_class() == "TEntry")
        entry.insert(0, "make blue")
        button = next(child for child in widgets if child.winfo_class() == "TButton")
        button.invoke()
        assert not service.mock_calls and dialog.winfo_exists()
        assert confirm.call_args.kwargs["default"] == "no"
        model = next(item.get() for child in widgets for item in child.winfo_children()
                     if item.winfo_class() == "TCombobox" and item.get() != "Google")
        service.provider_editor.return_value.edit.return_value = ImageResult(
            source.read_bytes(), "image/png", "google", model)
        button.invoke()
        finish(app, lambda: not w.busy)
        assert confirm.call_count == 2 and not dialog.winfo_exists()
        service.provider_editor.return_value.edit.assert_called_once()
        child = root.grab_current()
        assert child != w.window and "AI -" in child.title()
        child.tk.call(child.protocol("WM_DELETE_WINDOW"))
        assert root.grab_current() == w.window
        w.close()
        monkeypatch.setattr(ui.messagebox, "askyesno", lambda *a, **kw: True)
        browser = app.open_library()
        browser.remove()
        assert not library.recent() and source.exists()
    finally:
        app.close()
