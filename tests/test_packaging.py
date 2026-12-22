"""Resource/version contracts; actual frozen runtime is separately smoke-tested."""

from pathlib import Path
import json
import sys
import tomllib

import pytest

from iconevolver.policy.engine import DEFAULT_POLICY, Policy
from iconevolver.resources import resource_root
from iconevolver.journeys import HELP_JOURNEYS, USPTO_CHECKLIST_URL, journey_pdf, uspto_checklist_pdf
from iconevolver.version import DISPLAY_NAME, MILESTONE, RELEASE_NAME, VERSION


def test_version_and_milestone_are_separate():
    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    assert VERSION == project["project"]["version"]
    assert MILESTONE == "M6" and MILESTONE in DISPLAY_NAME
    portable = (root / "packaging" / "PORTABLE_README.txt").read_text(encoding="utf-8")
    assert RELEASE_NAME + ".exe" in portable
    assert RELEASE_NAME == f"IconEvolver-{VERSION}-{MILESTONE}"


def test_source_policy_independent_of_working_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert DEFAULT_POLICY == resource_root() / "policy" / "license_rules.v0.4.1.json"
    assert Policy.load().validated() is not None


def test_frozen_resource_location_and_fail_closed(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert resource_root() == tmp_path
    missing = resource_root() / "policy" / "license_rules.v0.4.1.json"
    assert Policy.load(missing).validated() is None
    missing.parent.mkdir()
    missing.write_bytes(DEFAULT_POLICY.read_bytes())
    assert Policy.load(missing).validated() is not None


def test_windows_icon_sizes_and_decoding():
    from PIL import Image
    with Image.open(resource_root() / "packaging" / "iconevolver.ico") as icon:
        assert icon.format == "ICO"
        assert icon.ico.sizes() == {(s, s) for s in (16, 24, 32, 48, 64, 128, 256)}
        for size in icon.ico.sizes():
            frame = icon.ico.getimage(size)
            frame.load()
            assert frame.size == size


def test_help_journeys_match_the_documented_pdfs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manifest = json.loads((resource_root() / "docs" / "journeys" / "journeys.json").read_text(encoding="utf-8"))
    assert [filename for _, filename in HELP_JOURNEYS[:-1]] == [row["slug"] + ".pdf" for row in manifest]
    assert HELP_JOURNEYS[-1] == ("Understand the IconEvolver Architecture", "06-understand-iconevolver-architecture.pdf")
    for _, filename in HELP_JOURNEYS:
        path = journey_pdf(filename)
        with path.open("rb") as pdf:
            assert pdf.read(5) == b"%PDF-"


def test_frozen_help_uses_documentation_beside_executable(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path / "temporary-runtime"), raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "IconEvolver.exe"))
    monkeypatch.chdir(tmp_path.parent)
    folder = tmp_path / "DOCUMENTATION" / "customer-journeys"
    folder.mkdir(parents=True)
    for _, filename in HELP_JOURNEYS:
        (folder / filename).write_bytes(b"%PDF-")
        assert journey_pdf(filename) == folder / filename
    with pytest.raises(ValueError):
        journey_pdf("../outside.pdf")
    (folder / HELP_JOURNEYS[-1][1]).unlink()
    with pytest.raises(FileNotFoundError):
        journey_pdf(HELP_JOURNEYS[-1][1])


def test_uspto_checklist_matches_source_and_resolves_in_frozen_app(tmp_path, monkeypatch):
    source = resource_root() / "docs" / "journeys" / "source" / "USPTO-Pre-filing-Checklist_2026-12-18.pdf"
    assert uspto_checklist_pdf() == source
    assert source.read_bytes().startswith(b"%PDF-")
    manifest = json.loads((source.parent / "uspto-sources.json").read_text(encoding="utf-8"))
    assert USPTO_CHECKLIST_URL == next(entry["url"] for entry in manifest if entry["filename"] == source.name)
    filename = source.name
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "IconEvolver.exe"))
    with pytest.raises(FileNotFoundError):
        uspto_checklist_pdf()
    bundled = tmp_path / "DOCUMENTATION" / "customer-journeys" / "source" / filename
    bundled.parent.mkdir(parents=True)
    bundled.write_bytes(source.read_bytes())
    assert uspto_checklist_pdf() == bundled
