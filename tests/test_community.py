"""Offline catalog tests. No project pages or uploads are contacted."""
import json
import os
from unittest.mock import Mock

import pytest

from iconevolver.services import community, itch
from iconevolver.services.editing import EditingError
from test_advisor import record
from test_advisor_ui import app, tk_root
from test_editing import editing


@pytest.fixture(autouse=True)
def local(tmp_path, monkeypatch):
    monkeypatch.setattr(itch, "home", lambda: tmp_path)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))


SETTINGS = {"enabled": True, "portal": "https://community.example.com",
            "catalog": "https://raw.githubusercontent.com/test/catalog/main/catalog.json"}


def write_settings(tmp_path, settings):
    path = tmp_path / "IconEvolver" / "community.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(settings), encoding="utf-8")


def test_missing_installer_choice_is_off_even_with_endpoint_environment(monkeypatch):
    monkeypatch.setenv("ICONEVOLVER_COMMUNITY_PORTAL", SETTINGS["portal"])
    monkeypatch.setenv("ICONEVOLVER_COMMUNITY_CATALOG", SETTINGS["catalog"])
    assert community.CommunitySettings.for_desktop() is None


@pytest.mark.parametrize("settings", [
    SETTINGS | {"enabled": False}, SETTINGS | {"enabled": 1},
    {"enabled": True, "portal": SETTINGS["portal"]},
    SETTINGS | {"portal": "http://community.example.com"},
    SETTINGS | {"portal": "https://community.example.com/login"},
    SETTINGS | {"catalog": "https://rawXgithubusercontent.com/test/catalog/main/catalog.json"},
    SETTINGS | {"catalog": "https://raw.githubusercontent.com/test/catalog/main/catalog.json?cache=1"},
    SETTINGS | {"access_token": "synthetic"},
])
def test_invalid_or_declined_installer_choice_is_off(tmp_path, settings):
    write_settings(tmp_path, settings)
    assert community.CommunitySettings.for_desktop() is None


def test_installer_can_enable_then_disable_community(tmp_path):
    write_settings(tmp_path, SETTINGS | {"portal": SETTINGS["portal"] + "/"})
    settings = community.CommunitySettings.for_desktop()
    assert (settings.portal, settings.catalog) == (SETTINGS["portal"], SETTINGS["catalog"])
    write_settings(tmp_path, {"enabled": False})
    assert community.CommunitySettings.for_desktop() is None


def test_partial_config_is_disabled_and_windows_utf8_file_is_supported(tmp_path):
    write_settings(tmp_path, SETTINGS)
    path = tmp_path / "IconEvolver" / "community.json"
    path.write_text('{"enabled": true,', encoding="utf-8")
    assert community.CommunitySettings.for_desktop() is None
    path.write_text(json.dumps(SETTINGS), encoding="utf-8-sig")
    assert community.CommunitySettings.for_desktop().portal == SETTINGS["portal"]


def test_seed_search():
    rows, warning = community.load()
    assert not warning
    for query in ("dog playing poker", "HANDSTAND, dog", "IconEvolverUser", "against all odds"):
        item, origin = community.search(rows, query)[0]
        assert origin == "Community"
    # The owner renamed the same account; immutable artwork provenance is unchanged.
    assert item.url == "https://iconevolveruser.itch.io/against-all-odds"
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


@pytest.mark.skipif(os.environ.get("ICONEVOLVER_TEST_TK") != "1", reason="Tk opt-in")
def test_disabled_community_has_no_browsing_controls_or_requests(app, monkeypatch):
    browser, fetch = Mock(), Mock()
    monkeypatch.setattr("webbrowser.open", browser)
    monkeypatch.setattr(community, "load_shared", fetch)
    assert not hasattr(app, "community_button")
    assert app.open_community() is None
    window = app.open_creator()
    try:
        assert window.community_button.instate(["disabled"])
        assert window.save_to_community() is None
        browser.assert_not_called()
        fetch.assert_not_called()
    finally:
        window.close()


@pytest.mark.skipif(os.environ.get("ICONEVOLVER_TEST_TK") != "1", reason="Tk opt-in")
def test_shared_refresh_removes_listing_and_disables_links(request, tmp_path, monkeypatch):
    from iconevolver.clients.windows import community_window

    class InlineWorker:
        def __init__(self, target, daemon):
            self.target = target

        def start(self):
            self.target()

    item = community.SharedListing.parse_shared({
        "id": "a" * 64, "filename": "asset.zip", "zip_sha256": "b" * 64,
        "listing": {"title": "Shared icon", "creator": "Ada", "url": "https://ada.itch.io/icons",
                    "keywords": ["circle"], "license": "CC0-1.0"},
        "provenance": {"version": 1, "license": itch.CC0_URL, "image_sha256": "c" * 64,
                       "source": {"kind": "text-only"}},
    })
    write_settings(tmp_path, SETTINGS)
    browser = Mock()
    monkeypatch.setattr("webbrowser.open", browser)
    monkeypatch.setattr(community_window, "Thread", InlineWorker)
    fetch = Mock(side_effect=[(2, [(item, "Shared catalog")]), (3, [])])
    monkeypatch.setattr(community, "load_shared", fetch)
    app = request.getfixturevalue("app")
    assert hasattr(app, "community_button")
    fetch.assert_not_called()
    window = app.open_community()
    try:
        window.window.after_cancel(window.poll_timer)
        window.poll()
        assert window.selected()[0].title == "Shared icon"
        fetch.assert_called_once_with(SETTINGS["catalog"], SETTINGS["portal"])
        window.license_button.invoke()
        browser.assert_called_once_with("https://community.example.com/license/" + item.id)
        window.refresh_button.invoke()
        window.window.after_cancel(window.poll_timer)
        window.poll()
        assert window.selected()[0] is None
        assert window.license_button.instate(["disabled"])
        assert window.visit.instate(["disabled"])
    finally:
        window.window.destroy()

@pytest.mark.skipif(os.environ.get("ICONEVOLVER_TEST_TK") != "1", reason="Tk opt-in")
def test_guided_setup(app, monkeypatch):
    import tkinter as tk
    from iconevolver.clients.windows.itch_setup import SetupGuide
    browser = Mock(return_value=True)
    monkeypatch.setattr("webbrowser.open", browser)
    parent = tk.Toplevel(app.root)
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


@pytest.mark.skipif(os.environ.get("ICONEVOLVER_TEST_TK") != "1", reason="Tk opt-in")
def test_guide_without_account_or_generation(app, monkeypatch):
    from iconevolver.clients.windows.itch_setup import SetupGuide

    browser = Mock(return_value=False)
    monkeypatch.setattr("webbrowser.open", browser)
    guide = SetupGuide(app.root)
    assert guide.window.title() == "Set up itch.io sharing"
    browser.assert_not_called()
    guide.window.destroy()
