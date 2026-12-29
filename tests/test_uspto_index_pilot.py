"""Synthetic USPTO pilot cases only. No network or owner data."""
from datetime import date
from io import BytesIO
import sqlite3
from xml.parsers import expat
from zipfile import ZipFile

import pytest

from deploy.community import uspto_index_pilot as pilot

START = date(2026, 12, 22)
END = date(2026, 12, 23)


@pytest.fixture
def db():
    con = sqlite3.connect(":memory:")
    pilot.initialize(con)
    yield con
    con.close()


def record(serial="00000001", name="Mark-Test", status="100", txn="20261222"):
    return (f"<case-file><serial-number>{serial}</serial-number><transaction-date>{txn}</transaction-date>"
            f"<case-file-header><mark-identification>{name}</mark-identification>"
            f"<status-code>{status}</status-code></case-file-header></case-file>")


def packed(path, content):
    with ZipFile(path, "w") as archive:
        archive.writestr(path.stem + ".xml",
                         f"<trademark-applications-daily>{content}</trademark-applications-daily>")
    return path


def test_daily_repeats_count_source_rows_and_reject_conflicts(db, tmp_path):
    first = packed(tmp_path / "apc261222.zip", record() * 2)
    assert pilot.apply_file(db, first, first.name) == 1
    assert db.execute("SELECT records FROM imports").fetchall() == [(2,)]
    assert pilot.apply_file(db, first, first.name) == 0
    second = packed(tmp_path / "apc261223.zip", record() + record(status="700"))
    with pytest.raises(sqlite3.IntegrityError):
        pilot.apply_file(db, second, second.name)
    assert db.execute("SELECT status FROM marks").fetchall() == [("100",)]
    assert db.execute("SELECT count(*) FROM imports").fetchone() == (1,)


def test_missed_day_and_repeat(db, tmp_path):
    packed(tmp_path / "apc261223.zip", record(status="200", txn="20261223") + record("00000002", ""))
    with pytest.raises(FileNotFoundError, match="apc261222"):
        pilot.catch_up(db, tmp_path, START, END)
    assert not db.execute("select * from imports").fetchall()
    packed(tmp_path / "apc261222.zip", record())
    assert pilot.catch_up(db, tmp_path, START, END) == 3
    assert pilot.catch_up(db, tmp_path, START, END) == 0
    assert db.execute("select serial,status from marks where norm=?",
                      (pilot.normalize("Mark test"),)).fetchall() == [("00000001", "200")]
    assert db.execute("select count(*) from marks where norm=''").fetchone() == (1,)


def test_replacement_and_invalid_batch_keep_last_good_day(db, tmp_path):
    first = packed(tmp_path / "apc261222.zip", record())
    pilot.catch_up(db, tmp_path, START, START)
    packed(tmp_path / "apc261223.zip", record(status="999") + record("bad"))
    with pytest.raises(ValueError, match="serial"):
        pilot.catch_up(db, tmp_path, START, END)
    packed(first, record(status="888"))
    with pytest.raises(ValueError, match="replacement"):
        pilot.catch_up(db, tmp_path, START, END)
    assert db.execute("select status from marks").fetchall() == [("100",)]
    assert db.execute("select file from imports").fetchall() == [(first.name,)]


def test_historical_cannot_regress_newer_status(db, tmp_path):
    packed(tmp_path / "apc261222.zip", record())
    pilot.catch_up(db, tmp_path, START, START)
    older = packed(tmp_path / "apc18840407-20251231-94.zip", record(status="300", txn="20250101"))
    assert pilot.apply_file(db, older, older.name) == 0
    assert db.execute("select status from marks").fetchone() == ("100",)


def test_long_identification_is_preserved_and_still_bounded(db, tmp_path):
    mark = "A" * 8628
    packed(tmp_path / "apc261222.zip", record(name=mark))
    pilot.catch_up(db, tmp_path, START, START)
    assert db.execute("SELECT length(mark) FROM marks").fetchone() == (len(mark),)
    bigger = "B" * (pilot.MAX_MARK_CHARS + 1)
    packed(tmp_path / "apc261223.zip", record(name=bigger, txn="20261223"))
    with pytest.raises(ValueError, match="field"):
        pilot.catch_up(db, tmp_path, START, END)
    assert db.execute("SELECT COUNT(*) FROM imports").fetchone() == (1,)


@pytest.mark.parametrize("bad", [b"<no-cases/>", b"<truncated>", b'<!DOCTYPE x [<!ENTITY a "A">]><x/>'])
def test_invalid_xml(bad):
    with pytest.raises((ValueError, expat.ExpatError)):
        pilot.parse(BytesIO(bad), lambda row: pytest.fail("unexpected row"))


def test_catalog_date_drift_and_equal_day_conflict(db, tmp_path):
    name = "apc18840407-20251231-94.zip"
    body = record(status="630").replace("<case-file-header>",
        "<case-file-header><filing-date>20260101</filing-date>")
    part = packed(tmp_path / name, "<creation-datetime>202612222204</creation-datetime>" + body)
    assert pilot.apply_file(db, part, name) == 1
    assert db.execute("select * from archive_audit").fetchone() == (
        name, "202612222204", "20260101", "20261222", 1, 1)
    packed(tmp_path / "apc261222.zip", record(status="700"))
    pilot.catch_up(db, tmp_path, START, START)
    conflict = packed(tmp_path / name.replace("94.", "93."), record(status="686"))
    with pytest.raises(ValueError, match="conflicting"):
        pilot.apply_file(db, conflict, conflict.name)
    assert db.execute("select status from marks").fetchone() == ("700",)
    assert db.execute("select count(*) from archive_audit").fetchone() == (1,)


def test_federal_word_evidence_stays_partial(db, tmp_path):
    from iconevolver.services import federal_names

    path = tmp_path / "pilot.db"
    source = record(status="630") + record("00000002", status="700").replace(
        "</serial-number>", "</serial-number><registration-number>1234567</registration-number>")
    packed(tmp_path / "apc261222.zip", source + record("00000003", status="999"))
    pilot.catch_up(db, tmp_path, START, START)
    with sqlite3.connect(path) as target:
        db.backup(target)
    target.close()
    hits = federal_names.lookup(path, "mark test")
    assert [label.split(" ·")[0] for label, link in hits] == ["LIVE", "LIVE", "Verify status"]
    assert "Pending application" in hits[0][0] and "Registered" in hits[1][0]
    assert all(url.startswith("https://tsdr.uspto.gov/") for _, url in hits)
    assert "incomplete" in federal_names.lookup(path, "Missing")[0]
    assert federal_names.category("700", "0000000") == "Verify status"
    assert federal_names.category("710", "1234567") == "Cancelled or expired"
    with pytest.raises(sqlite3.Error):
        federal_names.lookup(tmp_path / "absent.db", "Test")
