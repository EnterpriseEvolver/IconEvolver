"""Synthetic database migration evidence; no network or real account data."""
from contextlib import closing
from copy import deepcopy
import json
import sqlite3

import pytest

from iconevolver.community_server.store import CatalogStore
from tools.rename_community_creator import rename


def fixture(tmp_path):
    path = tmp_path / "catalog.db"
    store = CatalogStore(path, 31)
    for i, (owner, state, creator) in enumerate([
            (31, "visible", "OldUser"), (31, "hidden", "Custom artist"),
            (31, "withdrawn", "OldUser"), (31, "hidden-withdrawn", "OldUser"),
            (32, "visible", "OldUser")], 1):
        digest = f"{i:064x}"
        data = {"id": digest, "filename": "synthetic.zip", "zip_sha256": "a" * 64,
                "listing": {"title": "Synthetic", "creator": creator,
                            "url": "https://olduser.itch.io/art", "keywords": ["test"], "license": "CC0-1.0"},
                "provenance": {"version": 1, "license": "https://creativecommons.org/publicdomain/zero/1.0/",
                               "image_sha256": digest, "source": {"kind": "text-only"}}}
        store.add(owner, i, data)
        with store.transaction() as db:
            db.execute("UPDATE listings SET state=? WHERE id=?", (state, digest))
    return path, store


def rows(store):
    with closing(store.connect()) as db:
        return [dict(row) for row in db.execute("SELECT * FROM listings ORDER BY id")]


def test_dry_run_backup_scoping_preservation_and_idempotence(tmp_path):
    path, store = fixture(tmp_path)
    original, generation = rows(store), store.generation()
    assert rename(path, 31, "OldUser", "NewUser") == {
        "changed": 4, "applied": False, "generation": generation}
    assert rows(store) == original
    backup = tmp_path / "backup.db"
    assert rename(path, 31, "OldUser", "NewUser", backup=backup)["generation"] == generation + 1
    expected = deepcopy(original)
    for row in expected[:4]:
        data = json.loads(row["data"])
        data["listing"]["url"] = "https://newuser.itch.io/art"
        if data["listing"]["creator"] == "OldUser":
            data["listing"]["creator"] = "NewUser"
        row["data"] = json.dumps(data, ensure_ascii=False)
    assert rows(store) == expected
    assert rows(CatalogStore(backup, 31)) == original
    with closing(store.connect()) as db:
        assert db.execute("SELECT count(*) FROM audit WHERE action='creator_rename'").fetchone()[0] == 4
    assert rename(path, 31, "OldUser", "NewUser", backup=tmp_path / "unused.db") == {
        "changed": 0, "applied": True, "generation": generation + 1}
    assert not (tmp_path / "unused.db").exists()


def test_invalid_record_rolls_back_all_and_existing_backup_is_not_overwritten(tmp_path):
    path, store = fixture(tmp_path)
    backup = tmp_path / "backup.db"
    backup.write_bytes(b"preserve")
    before = rows(store)
    with pytest.raises(FileExistsError):
        rename(path, 31, "OldUser", "NewUser", backup=backup)
    assert rows(store) == before and backup.read_bytes() == b"preserve"
    with store.transaction() as db:
        db.execute("UPDATE listings SET data='{}' WHERE upload=4")
    before = rows(store)
    with pytest.raises(ValueError):
        rename(path, 31, "OldUser", "NewUser", backup=tmp_path / "new.db")
    assert rows(store) == before and not (tmp_path / "new.db").exists()


def test_invalid_arguments_and_missing_database_do_not_create_files(tmp_path):
    path = tmp_path / "missing.db"
    with pytest.raises(ValueError):
        rename(path, 0, "OldUser", "NewUser")
    with pytest.raises(FileNotFoundError):
        rename(path, 31, "OldUser", "NewUser")
    assert not path.exists()
