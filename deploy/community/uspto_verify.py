import argparse
from contextlib import closing
from datetime import date
import hashlib
import json
from pathlib import Path
import sqlite3

from deploy.community.uspto_index_pilot import ANNUAL
from deploy.community.uspto_inventory import inspect_zip
from deploy.community.uspto_rebuild import order


def verify(db, folders, metadata, start, through):
    """Verify actual disk data against an independent catalog and the final SQLite database."""
    names = order(metadata, start, through)
    receipts = {name: (sha, records) for name, sha, records in
                db.execute("SELECT file,digest,records FROM imports")}
    if set(receipts) != set(names):
        raise ValueError("receipt list differs from reviewed catalog")
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or db.execute(
            "PRAGMA foreign_key_check").fetchone():
        raise ValueError("database integrity")
    digest = hashlib.sha256()
    total = 0
    for name in names:
        path = next((base/name for base in folders if (base/name).is_file()), None)
        if path is None:
            raise FileNotFoundError(name)
        checksum, created = inspect_zip(path, metadata[name]["bytes"])
        if checksum != receipts[name][0] or not receipts[name][1]:
            raise ValueError("archive receipt changed: " + name)
        total += metadata[name]["bytes"]
        digest.update(f"{name} {checksum}\n".encode("ascii"))
    dates = db.execute("""SELECT count(*),sum(later_filings),sum(later_transactions),
                         min(created),max(created),max(last_transaction) FROM archive_audit""").fetchone()
    parts = sum(bool(ANNUAL.fullmatch(n)) for n in names)
    if dates[0] != parts:
        raise ValueError("missing annual audit")
    count, words, missing_status, last = db.execute("""
        SELECT count(*),sum(norm<>''),sum(status=''),max(txn) FROM marks""").fetchone()
    return dict(annual=parts, daily=len(names)-parts, first=start.isoformat(), through=through.isoformat(),
                total_zip_bytes=total, rows_read=sum(r[1] for r in receipts.values()), distinct_serials=count,
                searchable=words, missing_status=missing_status, latest_transaction=last,
                later_filings=dates[1], later_transactions=dates[2], created_min=dates[3],
                created_max=dates[4], annual_max_txn=dates[5], receipts_sha256=digest.hexdigest(),
                coverage="partial", notice="Local archive integrity only; federal status and freshness need review.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("existing", type=Path)
    p.add_argument("database", type=Path)
    p.add_argument("--start", type=date.fromisoformat, required=True)
    p.add_argument("--through", type=date.fromisoformat, required=True)
    args = p.parse_args()
    with closing(sqlite3.connect(args.database.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        report = verify(db, [args.folder, args.existing], json.loads(args.manifest.read_text("utf8")),
                        args.start, args.through)
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
