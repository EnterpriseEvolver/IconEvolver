"""Offline catalog tests. No project pages or uploads are contacted."""
import json
import os
from unittest.mock import Mock

import pytest

from iconpress.services import community, itch
from iconpress.services.editing import EditingError
from test_advisor import record
from test_advisor_ui import app, tk_root
from test_editing import editing


@pytest.fixture(autouse=True)
def local(tmp_path, monkeypatch):
    monkeypatch.setattr(itch, "home", lambda: tmp_path)


def test_seed_search():
    rows, warning = community.load()
    assert not warning
    for query in ("dog playing poker", "HANDSTAND, dog", "IconPressUser", "against all odds"):
        item, origin = community.search(rows, query)[0]
        assert origin == "Community"
        assert item.url == "https://iconpressuser.itch.io/against-all-odds"
    assert not community.search(rows, "dog train")
    assert community.search(rows, "")


@pytest.mark.parametrize("field,bad", [
    ("url", "https://dog.itch.io.evil.test/path"), ("url", "https://a.itch.io/p?key=1"),
    ("license", "CC-BY"), ("creator", "a\nb"), ("keywords", []),
    ("keywords", ["x"] * 13), ("keywords", [42]), ("prompt", "private")])
def test_untrusted(field, bad):
    data = json.loads(community.CATALOG.read_text())[0]
    data[field] = bad
    with pytest.raises((ValueError, itch.ShareError)):
        community.Listing.parse(data)


def test_invalid_catalog_and_export(tmp_path, monkeypatch):
    item = community.prepare("Sun", "Ada", "ada/pack", "Gold, sky, gold")
    community.save_local(item)
    community.save_local(item)
    assert item.keywords == ("gold", "sky")
    path = tmp_path / "invalid.json"
    path.write_text("[]broken")
    monkeypatch.setattr(community, "CATALOG", path)
    rows, warning = community.load()
    assert warning and rows == [(item, "This PC")]
    with pytest.raises(FileExistsError):
        item.export(path)
    assert path.read_text() == "[]broken"


def test_opt_in(editing, tmp_path, monkeypatch):
    service, _, prefs, config, editor, *_ = editing
    editor.create.return_value = editor.edit.return_value
    result = service.create(prefs, "private", config)
    args = (result.handle, prefs, "Stars", "Ada", True)
    upload = Mock(side_effect=itch.ShareError("offline"))
    monkeypatch.setattr(itch, "push", upload)
    service.share_creation(*args, destination=tmp_path/"local.zip")
    with pytest.raises(EditingError):
        service.share_creation(*args, url="ada/pack", community_keywords="synthetic-api-key")
    with pytest.raises(itch.ShareError):
        service.share_creation(*args, url="ada/pack", community_keywords="")
    upload.assert_not_called()
    with pytest.raises(itch.ShareError):
        service.share_creation(*args, url="ada/pack", community_keywords="night")
    assert not community.search(community.load()[0], "night")
    upload.side_effect = None
    service.share_creation(*args, url="ada/pack", community_keywords="night")
    (item, origin), = community.search(community.load()[0], "night")
    assert origin == "This PC"
    path = tmp_path/"listing.json"
    item.export(path)
    assert json.loads(path.read_text()) == dict(title="Stars", creator="Ada", keywords=["night"],
        license="CC0-1.0", url="https://ada.itch.io/pack")


@pytest.mark.skipif(os.environ.get("ICONPRESS_TEST_TK") != "1", reason="Tk opt-in")
def test_browser(app, monkeypatch):
    browser = Mock()
    monkeypatch.setattr("webbrowser.open", browser)
    app.query.set("dog playing poker")
    window = app.open_community()
    try:
        assert window.selected()[0].title == "Against All Odds"
        window.visit.invoke()
        browser.assert_called_once_with("https://iconpressuser.itch.io/against-all-odds")
        window.query.set("nonexistent")
        assert window.visit.instate(["disabled"])
        assert app.session.results is None
        app.service.search.assert_not_called()
    finally:
        window.window.destroy()

@pytest.mark.skipif(os.environ.get("ICONPRESS_TEST_TK") != "1", reason="Tk opt-in")
def test_guided_setup(app, monkeypatch):
    import tkinter as tk
    from iconpress.clients.windows.itch_setup import SetupGuide
    browser = Mock(return_value=True)
    monkeypatch.setattr("webbrowser.open", browser)
    parent = app.open_community().window
    url = tk.StringVar(parent, "artist/original")
    guide = SetupGuide(parent, url)
    browser.assert_not_called()
    browser.return_value = False
    guide.register.invoke()
    assert "https://itch.io/register" in guide.status.get()
    browser.assert_called_once_with("https://itch.io/register")
    guide.next.invoke()
    guide.next.invoke()
    assert guide.tabs.index("current") == 2
    guide.address.set("https://artist.itch.io/pack?secret=private")
    guide.use_project()
    assert url.get() == "artist/original" and guide.status.get()
    guide.address.set("artist/pack")
    guide.use_project()
    assert url.get() == "https://artist.itch.io/pack"
    assert guide.tabs.index("current") == 3
    assert browser.call_count == 1
    guide.next.invoke()
    assert parent.grab_current() == parent
    parent.destroy()


@pytest.mark.skipif(os.environ.get("ICONPRESS_TEST_TK") != "1", reason="Tk opt-in")
def test_guide_without_account_or_generation(app, monkeypatch):
    browser = Mock(return_value=False)
    monkeypatch.setattr("webbrowser.open", browser)
    window = app.open_community()
    window.setup.invoke()
    guide = window.window.grab_current()
    assert guide.title() == "Set up itch.io sharing"
    browser.assert_not_called()
    guide.destroy()
    window.window.destroy()
