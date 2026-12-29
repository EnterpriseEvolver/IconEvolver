"""Daily USPTO update for the existing compact index. No owner data or raw ZIP retained."""
import io
import json
import os
import shutil
import sqlite3
import sys
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from deploy.community.uspto_download import PRODUCTS, fetch, stage_one
from deploy.community.uspto_inventory import calendar, catalog_rows, inspect_zip
from deploy.community.uspto_index_pilot import DAILY, parse
from iconevolver.services.federal_snapshot import search

MAX_DAYS = 7
MAX_DOWNLOAD = 160 * 1024**2
MIN_SPACE = 5 * 1024**3


def catalog(key):
    body = io.BytesIO()
    product = PRODUCTS[1]
    fetch(product, "", key, body, 8 * 1024**2)
    obj = json.loads(body.getvalue())
    if obj.get("bulkDataProductBag", [obj])[0]["productIdentifier"] != product:
        raise ValueError("product mismatch")
    return {name: dict(row, product=product) for name, row in catalog_rows(obj).items()
            if DAILY.fullmatch(name)}


def stamp(day):
    return day.strftime("%Y%m%d")


def filename(day):
    return next(iter(calendar(day, day)))


def plan(day, today, listing, receipts):
    newest = max(datetime.strptime("20"+DAILY.fullmatch(n)[1], "%Y%m%d").date()
                 for n in listing if DAILY.fullmatch(n))
    if newest > today or newest < day:
        raise ValueError("unexpected feed date")
    for name, size, release in receipts:
        if name in listing and (listing[name]["bytes"], listing[name]["release"][:10]) != (size, release):
            raise ValueError("published entry changed")
    pending = []
    for i in range(1, min(MAX_DAYS, (newest-day).days)+1):
        current = day + timedelta(days=i)
        name = filename(current)
        if name not in listing:
            raise ValueError("daily gap")
        pending.append((current, name))
    if sum(listing[name]["bytes"] for _, name in pending) > MAX_DOWNLOAD:
        raise ValueError("download budget")
    return pending


def import_day(db, archive, entry, current):
    digest, created = inspect_zip(archive, entry["bytes"])
    day = stamp(current)
    if created[:8] != day:
        raise ValueError("creation date mismatch")
    db.execute("CREATE TEMP TABLE batch(serial TEXT PRIMARY KEY, norm, code, reg, txn, review) WITHOUT ROWID")

    def add(row):
        serial, norm, _, code, status_day, number, _, txn = row
        if txn > day:
            raise ValueError("future transaction")
        value = (serial, norm, code, number, txn, int(status_day > day))
        try:
            db.execute("INSERT INTO batch VALUES(?,?,?,?,?,?)", value)
        except sqlite3.IntegrityError:
            if db.execute("SELECT * FROM batch WHERE serial=?", (serial,)).fetchone() != value:
                raise ValueError("conflicting repeated serial") from None

    with ZipFile(archive) as z, z.open(archive.stem+".xml") as stream:
        count = parse(stream, add)
    db.execute("""CREATE TEMP TABLE accepted AS
        SELECT b.serial,b.norm,b.code,b.reg,b.txn,
            CASE WHEN b.txn=m.txn AND (m.review OR (b.code,b.reg,b.norm)
                    IS NOT (m.code,m.reg,m.norm)) THEN 1 ELSE b.review END AS review
        FROM batch b LEFT JOIN records m USING(serial)
        WHERE m.serial IS NULL OR b.txn>=m.txn""")
    db.execute("DELETE FROM records WHERE serial IN (SELECT serial FROM accepted)")
    db.execute("""INSERT INTO records SELECT norm,serial,code,reg,txn,review FROM accepted
                  WHERE length(norm) BETWEEN 1 AND 512""")
    db.execute("DROP TABLE accepted")
    db.execute("DROP TABLE batch")
    db.execute("INSERT INTO receipts VALUES(?,?,?,?,?)",
               (archive.name, entry["bytes"], entry["release"][:10], digest, count))
    db.execute("UPDATE snapshot SET day=?,archives=archives+1", (day,))
    print("Verified", day, "source rows", count, flush=True)

def refresh(folder, key, today, listing, download=stage_one):
    """Publish all requested days together, with an immutable previous file for rollback."""
    if not key:
        raise ValueError("credential missing")
    live = folder / "live.db"
    with closing(sqlite3.connect(live.resolve(strict=True).as_uri()+"?mode=ro", uri=True)) as source:
        day, = source.execute("SELECT day FROM snapshot").fetchone()
        receipts = source.execute("SELECT filename,bytes,release FROM receipts").fetchall() if source.execute(
            "SELECT 1 FROM sqlite_master WHERE name='receipts'").fetchone() else []
    start = datetime.strptime(day, "%Y%m%d").date()
    pending = plan(start, today, listing, receipts)
    if not pending:
        if (today-start).days > 3:
            raise ValueError("updates overdue")
        print("Up to date through", day)
        return
    if shutil.disk_usage(folder).free < MIN_SPACE + 2 * live.stat().st_size:
        raise ValueError("disk reserve")
    with TemporaryDirectory(dir=folder, prefix="batch-") as temp:
        work = Path(temp)
        candidate = work / "next.db"
        shutil.copyfile(live, candidate)
        with closing(sqlite3.connect(candidate)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA temp_store=FILE")
            db.execute("PRAGMA cache_size=-16384")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("PRAGMA threads=0")
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS by_serial ON records(serial)")
            db.execute("""CREATE TABLE IF NOT EXISTS receipts(filename TEXT PRIMARY KEY,
                        bytes INTEGER,release TEXT,digest TEXT,source_rows INTEGER)""")
            for current, name in pending:
                path = work/name
                entry = listing[name]
                download(path, entry, key)
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    import_day(db, path, entry, current)
                path.unlink()
            end, = db.execute("SELECT day FROM snapshot").fetchone()
            if end != stamp(pending[-1][0]) or db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                raise ValueError("integrity")
        if search(candidate, "IconEvolver")["through"] != pending[-1][0].isoformat():
            raise ValueError("read path")
        candidate.chmod(0o444)
        # The first snapshot is root-owned. Preserve its symlink without asking
        # the restricted updater to hard-link across protected mount points.
        if live.is_symlink():
            (work/"prior.db").symlink_to(live.resolve(strict=True))
        elif os.name == "nt":
            shutil.copyfile(live, work/"prior.db")
        else:
            os.link(live, work/"prior.db")
        os.replace(work/"prior.db", folder/"previous.db")
        os.replace(candidate, live)
        if os.name == "posix":
            directory = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        print("Published through", end, flush=True)


def main():
    try:
        key = (Path(os.environ["CREDENTIALS_DIRECTORY"])/"odp.key").read_text().strip()
        refresh(Path(os.environ["STATE_DIRECTORY"]), key, datetime.now(timezone.utc).date(), catalog(key))
    except Exception as exc:
        # Never serialize provider exceptions, redirects, local paths or remote payloads.
        print("Update held for review:", type(exc).__name__, getattr(exc, "code", ""), flush=True)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
