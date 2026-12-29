"""Synthetic public-domain-style fixtures only. No contact records or network."""
from contextlib import closing
from datetime import date, timedelta
import sqlite3
from zipfile import ZipFile

import pytest

from deploy.community import uspto_index_pilot as feed, uspto_rebuild as rebuild

DAY = date(2026, 12, 22)
A = "apc18840407-20251231-01.zip"
B = "apc18840407-20251231-02.zip"
D1 = "apc261222.zip"
D2 = "apc261223.zip"


def pack(folder, name, status, txn):
    path = folder / name
    with ZipFile(path, "w") as z:
        z.writestr(path.stem+".xml",
                   f"<trademark-applications-daily><case-file><serial-number>10000001</serial-number>"
                   f"<transaction-date>{txn}</transaction-date><case-file-header>"
                   f"<mark-identification>Test-Name</mark-identification><status-code>{status}</status-code>"
                   "</case-file-header></case-file></trademark-applications-daily>")
    return path


def test_segment_inventory_and_daily_continuity():
    assert rebuild.order([D2, B, D1, A], DAY, DAY + timedelta(days=1)) == [A, B, D1, D2]
    for bad in ([B, D1, D2], [A, D2], [A, D1], [A, B.replace("20251231", "20241231"), D1, D2]):
        with pytest.raises(ValueError):
            rebuild.order(bad, DAY, DAY + timedelta(days=1))


def test_wait_for_first_file_with_full_later_queue(monkeypatch, tmp_path):
    names = [f"apc2612{day}.zip" for day in range(22, 27)]
    for name in names[1:]:
        pack(tmp_path, name, "700", "20261222")
    rows = {name: {"bytes": (tmp_path / name).stat().st_size} for name in names[1:]}
    calls = []

    def arrival(_seconds):
        assert not calls, "later files blocked the arrival of the first one"
        calls.append(1)
        rows[names[0]] = {"bytes": pack(tmp_path, names[0], "700", "20261222").stat().st_size}

    monkeypatch.setattr(rebuild.time, "sleep", arrival)
    dest = tmp_path / "isolated.db"
    rebuild.build(tmp_path, tmp_path, dest, rows, names, 1, 120)
    with closing(sqlite3.connect(dest)) as con:
        assert con.execute("select count(*) from imports").fetchone() == (5,)


def test_staged_merge_preserves_last_good_state_and_annual_audit(tmp_path):
    with closing(sqlite3.connect(":memory:")) as db:
        feed.initialize(db)
        for name, status, txn in [(A, "630", "20261222"), (B, "686", "20261222"),
                                  (D1, "700", "20261222"), (D2, "686", "20261221")]:
            archive = pack(tmp_path, name, status, txn)
            part = tmp_path / (name + ".db")
            assert rebuild.build_part(archive, archive.stat().st_size, part) == 1
            if name == B:
                with pytest.raises(ValueError, match="conflict"):
                    rebuild.merge(db, part, name)
                assert db.execute("SELECT status FROM marks").fetchall() == [("630",)]
            else:
                assert rebuild.merge(db, part, name) == (0 if name == D2 else 1)
        assert db.execute("SELECT count(*) FROM imports").fetchone() == (3,)
        assert db.execute("SELECT file FROM archive_audit").fetchall() == [(A,)]
        assert db.execute("SELECT status FROM marks").fetchall() == [("700",)]
        assert db.execute("pragma integrity_check").fetchone() == ("ok",)


def test_unexpected_zip_size_stops_before_decoding(tmp_path):
    path = pack(tmp_path, D1, "630", "20261222")
    with pytest.raises(ValueError, match="size"):
        rebuild.build_part(path, 1, tmp_path/"wrong.db")
    assert not (tmp_path/"wrong.db").exists()


def test_reconcile_two_roots_replay_and_receipt_mismatch(tmp_path):
    from deploy.community.uspto_verify import verify

    staged, old = tmp_path / "staging", tmp_path / "existing"
    staged.mkdir()
    old.mkdir()
    files = [pack(old, A, "630", "20250120"), pack(staged, D1, "641", "20261222"),
             pack(staged, D2, "700", "20261223")]
    rows = {f.name: {"bytes": f.stat().st_size} for f in files}
    end = DAY + timedelta(days=1)
    names = rebuild.order(rows, DAY, end)
    target = tmp_path / "index.db"
    for _ in range(2):
        rebuild.build(staged, old, target, rows, names, 1, 0)
    with closing(sqlite3.connect(target)) as db:
        report = verify(db, (staged, old), rows, DAY, end)
        assert (report["annual"], report["daily"], report["rows_read"]) == (1, 2, 3)
        assert report["coverage"] == "partial" and report["distinct_serials"] == 1
        assert db.execute("SELECT status FROM marks").fetchone() == ("700",)
        db.execute("UPDATE imports SET digest='wrong' WHERE file=?", (D1,))
        with pytest.raises(ValueError, match="changed"):
            verify(db, (staged, old), rows, DAY, end)
        db.execute("DELETE FROM imports WHERE file=?", (D1,))
        with pytest.raises(ValueError, match="receipt"):
            verify(db, (staged, old), rows, DAY, end)
