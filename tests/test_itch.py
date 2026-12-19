"""Synthetic artwork and offline Butler simulation only."""
from dataclasses import replace
from io import BytesIO
import os
from zipfile import ZipFile

from PIL import Image
import pytest

from test_advisor import record
from test_editing import editing
from iconevolver.services import itch
from iconevolver.services.editing import EditingError


def test_guard_and_pack(editing, tmp_path, monkeypatch):
    service, source, prefs, config, editor, *_ = editing
    editor.create.return_value = editor.edit.return_value
    edited = service.generate(source, prefs, "private", config)
    preview = service.create(prefs, "private", config)
    monkeypatch.setattr(itch, "home", lambda: tmp_path)
    assert service.creation_license(preview.handle, prefs, lambda: True) == itch.CC0_NOTICE
    for handle in (edited.handle, "unknown"):
        with pytest.raises(EditingError):
            service.creation_license(handle, prefs, lambda: True)
    with pytest.raises(EditingError):
        service.creation_license(preview.handle, prefs, lambda: False)
    calls = []

    def upload(exe, archive, target):
        with ZipFile(archive) as z:
            calls.append((target, z.namelist()))
            notes = z.read("CREDITS.txt").decode()
            assert notes.count(itch.CC0_NOTICE) == len(z.namelist()) - 1
            assert "Shared by Ada" in notes and "CC0" in notes and "synthetic-reported" in notes
            assert all(secret not in notes for secret in ("private", "synthetic-api-key", "synthetic-request"))
            assert Image.open(BytesIO(z.read("icon-001.png"))).size == (80, 40)

    monkeypatch.setattr(itch, "push", upload)

    def share(handle, consent=True, **kwargs):
        return service.share_creation(handle, prefs, "Poker dog", "Ada", consent,
                                      url="https://artist.itch.io/my-pack", **kwargs)

    with pytest.raises(EditingError):
        share(edited.handle)
    with pytest.raises(EditingError):
        share(preview.handle, context_valid=lambda: False)
    with pytest.raises(itch.ShareError):
        share(preview.handle, False)
    share(preview.handle, destination=tmp_path / "local.zip")
    assert not calls
    share(preview.handle)
    with pytest.raises(itch.ShareError):
        share(preview.handle)
    data = BytesIO()
    Image.new("RGB", (30, 30)).save(data, "PNG")
    editor.create.return_value = replace(editor.create.return_value, data=data.getvalue())
    second = service.create(prefs, "private", config)
    monkeypatch.setattr(itch, "push", lambda *args: pytest.fail("simulated outage"))
    with pytest.raises(pytest.fail.Exception):
        share(second.handle)
    monkeypatch.setattr(itch, "push", upload)
    share(second.handle)
    assert len(calls) == 2 and calls[0][0] == calls[1][0]
    assert calls[0][0].startswith("artist/my-pack:iconevolver-")
    assert calls[1][1] == ["icon-001.png", "icon-002.png", "CREDITS.txt"]


@pytest.mark.parametrize("url", ["--help/game", "artist/game:main", "https://artist.itch.io.evil.org/game", "me/../x"])
def test_bad_project(url):
    with pytest.raises(itch.ShareError):
        itch.project(url)


def test_butler_command(tmp_path, monkeypatch):
    from unittest.mock import Mock
    import subprocess
    exe = tmp_path / "butler.exe"
    exe.touch()
    run = Mock()
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setenv("GOOGLE_API_KEY", "synthetic")
    itch.push(str(exe), "icons.zip", "user/pack:iconevolver-123")
    assert run.call_args.args[0] == [str(exe), "push", "icons.zip", "user/pack:iconevolver-123"]
    assert "GOOGLE_API_KEY" not in run.call_args.kwargs["env"]
    run.side_effect = subprocess.TimeoutExpired("butler", 180)
    with pytest.raises(itch.ShareError):
        itch.push(str(exe), "icons.zip", "user/pack:iconevolver-123")


def test_project_history(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(itch, "home", lambda: tmp_path)
    settings = tmp_path / "settings.json"
    settings.write_text(json.dumps(dict(credit="First", url="ada/icons", butler="old")))
    itch.remember("Second", "https://ada.itch.io/other/")
    itch.remember("Updated", "ada/icons")
    assert list(itch.projects().items()) == [
        ("https://ada.itch.io/icons", "Updated"), ("https://ada.itch.io/other", "Second")]
    with pytest.raises(itch.ShareError):
        itch.remember("Secret", "https://ada.itch.io/icons?secret=private")
    assert "private" not in settings.read_text()
    settings.write_text("broken")
    assert itch.projects() == {}


def test_itch_desktop_detection(tmp_path, monkeypatch):
    monkeypatch.setattr(itch, "home", lambda: tmp_path)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    root = tmp_path / "itch" / "broth" / "butler"
    exe = root / "versions" / "15.21.0" / "butler.exe"
    exe.parent.mkdir(parents=True)
    exe.touch()
    marker = root / ".chosen-version"
    marker.write_text("../untrusted")
    assert itch.find_butler() == ""
    marker.write_text("15.21.0\n")
    assert itch.find_butler() == str(exe)
    assert not itch.valid_tool("butler.exe")
    assert not itch.valid_tool(str(marker))
