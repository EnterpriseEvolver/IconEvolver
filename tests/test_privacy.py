"""Notice available offline in source/frozen layouts, with explicit missing-data failure."""

import sys

import pytest

from iconevolver.privacy import privacy_text


def test_source_notice_does_not_depend_on_working_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    text = privacy_text()
    assert text.startswith("IconEvolver privacy notice\n")
    assert "Image editing also sends its source image" in text
    assert "Issues are public" in text


def test_frozen_notice_missing_or_invalid_is_not_silently_substituted(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    with pytest.raises(FileNotFoundError):
        privacy_text()
    notice = tmp_path / "resources/privacy/PRIVACY.txt"
    notice.parent.mkdir(parents=True)
    notice.write_text("Unexpected notice", encoding="utf-8")
    with pytest.raises(ValueError):
        privacy_text()
    notice.write_text("IconEvolver privacy notice\n" + "x" * 64000, encoding="utf-8")
    with pytest.raises(ValueError):
        privacy_text()
