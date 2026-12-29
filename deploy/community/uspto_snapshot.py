"""Prepare a versioned, compact lookup artifact offline after uspto_verify."""
import argparse
from contextlib import closing
from datetime import date
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3

from deploy.community.uspto_index_pilot import ANNUAL
from deploy.community.uspto_inventory import calendar


def prepare(source, baseline, validation, dest):
    cutoff = date.fromisoformat(validation["through"])
    day = cutoff.strftime("%Y%m%d")
    if dest.exists() or cutoff > date.today():
        raise ValueError("choose a new path and a completed daily window")
    with closing(sqlite3.connect(source.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        receipts = dict(db.execute("SELECT file,digest FROM imports"))
        annual = sorted((n for n in receipts if ANNUAL.fullmatch(n)),
                        key=lambda n: int(n.split("-")[-1].split(".")[0]))
        days = calendar(date.fromisoformat(validation["first"]), cutoff)
        names = annual + sorted(days)
        digest = hashlib.sha256()
        for name in names:
            digest.update(f"{name} {receipts[name]}\n".encode("ascii"))
        if (set(receipts) != set(names) or digest.hexdigest() != validation["receipts_sha256"]
                or len(annual) != validation["annual"] or len(days) != validation["daily"]
                or db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]):
            raise ValueError("verification report mismatch")
        db.execute("ATTACH DATABASE ? AS baseline", (baseline.resolve().as_uri()+"?mode=ro",))
        if db.execute("""SELECT 1 FROM baseline.marks b LEFT JOIN main.marks m USING(serial)
                        WHERE m.serial IS NULL OR m.txn < b.txn LIMIT 1""").fetchone():
            raise ValueError("missing or older reference evidence")
        db.execute("ATTACH DATABASE ? AS compact", (dest.resolve().as_uri()+"?mode=rwc",))
        db.execute("PRAGMA temp_store=FILE")
        db.execute("CREATE TABLE compact.snapshot(day TEXT,archives INTEGER)")
        db.execute("INSERT INTO compact.snapshot VALUES(?,?)", (day,len(names)))
        db.execute("""CREATE TABLE compact.records(norm TEXT,serial TEXT,code TEXT,reg TEXT,
                    txn TEXT,review INTEGER, PRIMARY KEY(norm,serial)) WITHOUT ROWID""")
        db.execute("""INSERT INTO compact.records
            SELECT m.norm,m.serial,m.status,m.registration,m.txn,
                CASE WHEN m.status_date > ? OR
                    (m.txn=b.txn AND (m.status,m.registration,m.mark,m.status_date)
                      IS NOT (b.status,b.registration,b.mark,b.status_date))
                THEN 1 ELSE 0 END
            FROM main.marks m LEFT JOIN baseline.marks b USING(serial)
            WHERE length(m.norm) BETWEEN 1 AND 512 ORDER BY m.norm,m.serial""", (day,))
        db.commit()
        count, flagged = db.execute("SELECT count(*),sum(review) FROM compact.records").fetchone()
        if not count or count > validation["searchable"] or db.execute(
                "PRAGMA compact.integrity_check").fetchall() != [("ok",)]:
            raise ValueError("snapshot integrity")
    with dest.open("rb") as src, gzip.open(dest.with_suffix(".db.gz"), "xb", compresslevel=2) as out:
        shutil.copyfileobj(src, out, 1024**2)
    return count, flagged


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("source", "baseline", "validation", "dest"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    print("Indexed, flagged:", prepare(args.source, args.baseline,
                                       json.loads(args.validation.read_text("utf-8-sig")), args.dest))
