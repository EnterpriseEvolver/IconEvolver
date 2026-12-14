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
from iconpress.credentials.store import CredentialStore
from iconpress.domain.editing import ImageResult
from iconpress.services.editing import EditingService

pytestmark = pytest.mark.skipif(os.environ.get("ICONPRESS_TEST_TK") != "1", reason="Opt-in desktop Tk tests")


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
    app.credit.set(True);app.share.set(True)
    app.filter.set("All results")
    app.search();finish(app, lambda: not app.busy)
    window = app.open_editor()
    assert window is not None
    yield window, provider
    if not window.closed: window.close()


def finish_edit(editor):
    deadline = time.monotonic() + 6
    while editor.busy and time.monotonic() < deadline:
        editor.parent.root.update()
        time.sleep(.01)
    assert not editor.busy
    editor.parent.root.update()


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
    app.filter.set("All results");app.search();finish(app, lambda: not app.busy)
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
    window.parent.credit.set(False)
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
    assert window.result is None and not window.photos
    assert str(window.export_button["state"]) == "disabled"
    assert "synthetic-key" not in window.message.get()


def test_error_details_reach_actual_widgets_and_clear_on_next_attempt(editor):
    from tkinter.scrolledtext import ScrolledText
    from iconpress.domain.editing import ImageProviderError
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
