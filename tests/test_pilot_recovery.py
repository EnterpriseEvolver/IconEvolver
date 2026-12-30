"""Synthetic-only backup and restore tests. No Azure or Windows identity required."""

import hashlib
import importlib.util
import json
from pathlib import Path
from unittest.mock import patch

import pytest
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from iconevolver.community_server.store import CatalogStore

spec = importlib.util.spec_from_file_location("community_restore", Path(__file__).resolve().parents[1] / "tools/community_restore.py")
restore = importlib.util.module_from_spec(spec)
spec.loader.exec_module(restore)
import recovery


@pytest.fixture(scope="module")
def keys():
    private = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    return private, private.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)


def test_encrypted_snapshot_live_wal(tmp_path, keys):
    private, public = keys
    path = tmp_path / "test.sqlite3"
    store = CatalogStore(path, 1)
    file = tmp_path / "guidance.json"
    file.write_bytes(b'[{"synthetic":true}]')
    expected = hashlib.sha256(file.read_bytes()).hexdigest()
    with store.transaction() as db:
        db.execute("UPDATE generations SET desired=3, published=2")
        db.execute("INSERT INTO moderators VALUES (77)")
        db.execute("INSERT INTO audit VALUES (1,1,1,'hide','synthetic','private synthetic reason')")
    with store.connect() as db:
        db.execute("UPDATE generations SET desired=4")
        db.commit()
        encrypted, gen = recovery.package(public, path, file, expected)
        assert gen == (4, 2)
    db.close()
    assert b"private synthetic reason" not in encrypted
    raw, copied, view, counts = restore.verify(encrypted, private, expected)
    assert copied == file.read_bytes() and counts == (4, 2)
    assert json.loads(view) == {"schema": 1, "generation": 4, "listings": []}
    assert b"private synthetic reason" in raw
    with pytest.raises(InvalidTag):
        restore.verify(encrypted[:-1] + bytes([encrypted[-1] ^ 1]), private, expected)
    with pytest.raises(ValueError):
        restore.verify(encrypted, private, "0" * 64)
    with pytest.raises(ValueError):
        recovery.package(public, path, file, "0" * 64)
    with pytest.raises(ValueError):
        restore.verify(encrypted[:18], private, expected)


def test_reject_unpublished_or_unexpected_database(tmp_path):
    path = tmp_path / "test.db"
    store = CatalogStore(path, 1)
    with pytest.raises(ValueError):
        recovery.snapshot(path)
    with store.transaction() as db:
        db.execute("UPDATE generations SET published=1")
        db.execute("CREATE TABLE private_extra (v TEXT)")
    with pytest.raises(ValueError):
        recovery.snapshot(path)


def test_no_health_signal_on_failed_upload(monkeypatch, tmp_path):
    monkeypatch.setattr(recovery, "HERE", tmp_path)
    (tmp_path / "account").write_text("ievalt0123456789")
    with patch.object(recovery, "upload", side_effect=TimeoutError) as send:
        with pytest.raises(TimeoutError):
            recovery.main("guidance-ok")
        send.assert_called_once_with("ievalt0123456789", "guidance-ok", b"1")
        with pytest.raises(ValueError):
            recovery.main("unexpected")
        assert send.call_count == 1


def test_offline_copy_uses_passphrase_without_windows(tmp_path, keys):
    private, _ = keys
    path = tmp_path / "synthetic.bin"
    phrase = "synthetic test only, separate from profile"
    path.write_bytes(private.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                                          serialization.BestAvailableEncryption(phrase.encode())))
    with patch.object(restore, "owner_key", side_effect=AssertionError):
        assert restore.offline_key(path, lambda: phrase).public_key() == private.public_key()
        for invalid in (None, "", "wrong"):
            with pytest.raises(ValueError):
                restore.offline_key(path, lambda: invalid)
        path.write_bytes(private.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                                              serialization.NoEncryption()))
        with pytest.raises(TypeError):
            restore.offline_key(path, lambda: phrase)
        path.write_bytes(bytes(8193))
        with pytest.raises(ValueError):
            restore.offline_key(path, lambda: phrase)
