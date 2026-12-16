"""Resource/version contracts; actual frozen runtime is separately smoke-tested."""

from pathlib import Path
import sys
import tomllib

from iconpress.policy.engine import DEFAULT_POLICY, Policy
from iconpress.resources import resource_root
from iconpress.version import DISPLAY_NAME, MILESTONE, RELEASE_NAME, VERSION


def test_version_and_milestone_are_separate():
    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    assert VERSION == project["project"]["version"]
    assert MILESTONE == "M6" and MILESTONE in DISPLAY_NAME
    portable = (root / "packaging" / "PORTABLE_README.txt").read_text(encoding="utf-8")
    assert RELEASE_NAME + ".exe" in portable
    assert RELEASE_NAME == f"IconPress-{VERSION}-{MILESTONE}"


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
    with Image.open(resource_root() / "packaging" / "iconpress.ico") as icon:
        assert icon.format == "ICO"
        assert icon.ico.sizes() == {(s, s) for s in (16, 24, 32, 48, 64, 128, 256)}
        for size in icon.ico.sizes():
            frame = icon.ico.getimage(size)
            frame.load()
            assert frame.size == size
