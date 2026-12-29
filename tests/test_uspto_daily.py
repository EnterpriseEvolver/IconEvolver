"""Synthetic daily feed and compact VM projection, offline only."""
from datetime import date, timedelta
import sqlite3
from zipfile import ZipFile

import pytest

from deploy.community import uspto_daily as daily

def record(serial="00000001", name="Mark-Test", status="100", txn="20261222"):
    return (f"<case-file><serial-number>{serial}</serial-number><transaction-date>{txn}</transaction-date>"
            f"<case-file-header><mark-identification>{name}</mark-identification>"
            f"<status-code>{status}</status-code></case-file-header></case-file>")


def packed(path, content):
    with ZipFile(path, "w") as archive:
        archive.writestr(path.stem + ".xml",
                         f"<trademark-applications-daily>{content}</trademark-applications-daily>")
    return path

START = date(2026,12,21)


def test_gap_reissue_and_bounded_catch_up():
    rows = {daily.filename(START + timedelta(days=i)): {"bytes": 11, "release": "old"}
            for i in range(10)}
    assert len(daily.plan(START, START+timedelta(days=9), rows, [])) == 7
    with pytest.raises(ValueError, match="entry"):
        daily.plan(START, START+timedelta(days=9), rows, [(daily.filename(START), 10, "old")])
    del rows[daily.filename(START+timedelta(days=2))]
    with pytest.raises(ValueError, match="gap"):
        daily.plan(START, START+timedelta(days=9), rows, [])


def test_daily_changes(tmp_path):
    live = tmp_path/"live.db"
    db = sqlite3.connect(live)
    db.executescript("""
        CREATE TABLE snapshot(day TEXT,archives INTEGER);
        INSERT INTO snapshot VALUES('20261221',458);
        CREATE TABLE records(norm,serial,code,reg,txn,review,PRIMARY KEY(norm,serial)) WITHOUT ROWID;
        INSERT INTO records VALUES('old','00000001','630','','20261220',0);
        INSERT INTO records VALUES('other','00000003','640','','20261223',0);
    """)
    db.close()
    folder = tmp_path/"inputs"
    folder.mkdir()
    listing = {}
    for i in (1,2):
        day = START + timedelta(days=i)
        cases = (record()*2 + record(serial="00000003")) if i==1 else record(status="641")
        archive = packed(folder / daily.filename(day), cases.replace("<case-file>",
            "<creation-datetime>"+daily.stamp(day)+"1200</creation-datetime><case-file>",1))
        listing[archive.name] = {"bytes":archive.stat().st_size,"release":"synthetic"}

    def copy(path, entry, key):
        path.write_bytes((folder/path.name).read_bytes())

    today = START + timedelta(days=2)
    def fail_second(path, entry, key):
        if path.name == daily.filename(today):
            raise TimeoutError
        copy(path,entry,key)

    with pytest.raises(TimeoutError):
        daily.refresh(tmp_path,"synthetic",today,listing,fail_second)
    assert daily.search(live,"old")["records"]
    daily.refresh(tmp_path,"synthetic",today,listing,copy)
    assert not daily.search(live,"old")["records"]
    assert daily.search(live,"other")["records"]
    assert daily.search(live,"Mark Test")["records"][0][3] == "Verify status"
    assert daily.search(tmp_path/"previous.db","old")["records"]
    daily.refresh(tmp_path,"synthetic",today,listing,lambda *args: pytest.fail("replayed"))
