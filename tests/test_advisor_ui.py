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


def test_preferences_filters_preview_and_evidence(app):
    app.search()
    finish(app, lambda: not app.busy)
    assert "1 evaluated" in app.summary.get() and "1 blocked" in app.summary.get()
    assert app.tree.get_children() == ()  # eligible default
    assert "All results" in app.result_message.get()
    app.filter.set("All results")
    assert len(app.tree.get_children()) == 1
    assert "ATTRIBUTION_DECLINED" in app.details["Decision & obligations"].get("1.0", "end")
    app.credit.set(True)
    app.share.set(True)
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
    app.service.search.side_effect = lambda *args: (seen.append(threading.get_ident()), result)[1]
    app.search()
    finish(app, lambda: not app.busy)
    assert seen and seen[0] != main_thread
    before = app.status.get()
    app.events.put((app.generation - 1, "error", "stale worker failure"))
    app._poll()
    assert app.status.get() == before


def test_preview_failure_is_visible_and_retryable(app):
    app.credit.set(True)
    app.share.set(True)
    app.search()
    finish(app, lambda: not app.busy)
    app.service.preview.side_effect = ValueError("untrusted response")
    app.load_preview()
    finish(app, lambda: not app.preview_busy)
    assert "Preview unavailable" in app.preview_message.get()
    assert "untrusted response" not in app.preview_message.get()
    assert str(app.preview_button["state"]) == "normal"


def test_preference_change_during_preview_does_not_display_late_image(app, record):
    app.credit.set(True)
    app.share.set(True)
    app.filter.set("All results")
    app.search()
    finish(app, lambda: not app.busy)
    app.credit.set(False)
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
    app.credit.set(True)
    app.share.set(True)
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
