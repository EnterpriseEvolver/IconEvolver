"""Synthetic existing profiles, keys and archives; no live data or credentials."""

import pytest

from iconevolver.compatibility import environment, profile_root
from iconevolver.credentials.store import CredentialStore


class Vault:
    def __init__(self, values):
        self.values = values

    def get_password(self, service, provider):
        return self.values.get((service, provider))

    def set_password(self, service, provider, value):
        self.values[service, provider] = value

    def delete_password(self, service, provider):
        del self.values[service, provider]


def test_existing_profile_remains_authoritative_without_copy(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert profile_root() == tmp_path / "IconEvolver"
    legacy = tmp_path / "IconPress"
    legacy.mkdir()
    (legacy / "images.db").write_bytes(b"synthetic database placeholder")
    assert profile_root() == legacy
    assert not (tmp_path / "IconEvolver").exists()
    (tmp_path / "IconEvolver").mkdir()
    with pytest.raises(OSError, match="Both"):
        profile_root()
    assert (legacy / "images.db").read_bytes() == b"synthetic database placeholder"


def test_explicit_disabled_new_setting_never_enables_legacy_value(monkeypatch):
    monkeypatch.delenv("ICONEVOLVER_COMMUNITY_SERVER_ENABLED", raising=False)
    monkeypatch.setenv("ICONPRESS_COMMUNITY_SERVER_ENABLED", "1")
    assert environment("ICONEVOLVER_COMMUNITY_SERVER_ENABLED") == "1"
    monkeypatch.setenv("ICONEVOLVER_COMMUNITY_SERVER_ENABLED", "")
    assert environment("ICONEVOLVER_COMMUNITY_SERVER_ENABLED") == ""


def test_old_vault_key_remains_readable_new_key_wins_forget_clears_both():
    vault = Vault({("IconPress.reasoning", "google"): "synthetic-old"})
    store = CredentialStore(backend=vault, environ={})
    assert store.get("google") == "synthetic-old"
    store.set("google", "synthetic-new", remember=True)
    store.clear()
    assert store.get("google") == "synthetic-new"
    assert vault.values["IconPress.reasoning", "google"] == "synthetic-old"
    store.forget("google")
    assert store.get("google") is None
    assert vault.values == {}


def test_only_exact_enabled_pilot_pair_moves_without_rewriting_profile(tmp_path, monkeypatch):
    import json
    from iconevolver.services.community import CommunitySettings, LEGACY_PILOT, PILOT_CATALOG, PILOT_PORTAL
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    root = tmp_path / "IconPress"
    root.mkdir()
    path = root / "community.json"
    original = json.dumps({"enabled": True, "portal": LEGACY_PILOT[0], "catalog": LEGACY_PILOT[1]})
    path.write_text(original)
    settings = CommunitySettings.for_desktop()
    assert (settings.portal, settings.catalog) == (PILOT_PORTAL, PILOT_CATALOG)
    assert path.read_text() == original
    path.write_text(original.replace('true', 'false'))
    assert CommunitySettings.for_desktop() is None
    custom = CommunitySettings("https://custom.example.com", LEGACY_PILOT[1])
    assert custom.portal == "https://custom.example.com" and custom.catalog == LEGACY_PILOT[1]
    mixed = CommunitySettings(LEGACY_PILOT[0], "https://raw.githubusercontent.com/custom/catalog/main/catalog.json")
    assert mixed.portal == LEGACY_PILOT[0]
