"""Build a separate private USPTO research sample from a reviewed catalog. Never publish here."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from datetime import date
from pathlib import Path
import hashlib
import shutil
import sqlite3
import tempfile
import time

from deploy.community.uspto_download import portal_inventory
from deploy.community.uspto_index_pilot import ANNUAL, DAILY, initialize, apply_file
from deploy.community.uspto_inventory import calendar

RESERVE = 100 * 1024**3


def build_part(path, size, output):
    """A worker sees just a local file. No download credential or contact data is stored."""
    if path.stat().st_size != size:
        raise ValueError("catalog size mismatch")
    with closing(sqlite3.connect(output)) as conn:
        initialize(conn)
        conn.execute("PRAGMA temp_store=MEMORY")
        inserted = apply_file(conn, path, path.name)
        if conn.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError("part integrity")
        n = conn.execute("SELECT records FROM imports").fetchone()[0]
        if conn.execute("SELECT count(*) FROM marks").fetchone()[0] != inserted:
            raise ValueError("part count differs")
        if n < inserted or (ANNUAL.fullmatch(path.name) and n != inserted):
            raise ValueError("unexpected source record count")
        return n


def merge(con, part, source):
    """Only the coordinator writes the target. Move the receipt in the same transaction."""
    con.execute("ATTACH DATABASE ? AS batch", (str(part),))
    try:
        with con:
            con.execute("BEGIN IMMEDIATE")
            if con.execute("SELECT file FROM batch.imports").fetchall() != [(source,)]:
                raise ValueError("unexpected staged batch")
            annual = bool(ANNUAL.fullmatch(source))
            if annual and con.execute("""
                    SELECT 1 FROM batch.marks b JOIN main.marks m USING(serial)
                    WHERE b.txn=m.txn AND (b.status,b.registration,b.mark,b.status_date,b.filed)
                    IS NOT (m.status,m.registration,m.mark,m.status_date,m.filed) LIMIT 1
                    """).fetchone():
                raise ValueError("conflicting historical snapshot requires review")
            con.execute("""
                INSERT INTO main.marks SELECT * FROM batch.marks WHERE true
                ON CONFLICT(serial) DO UPDATE SET
                    (norm,mark,status,status_date,registration,filed,txn) =
                    (excluded.norm,excluded.mark,excluded.status,excluded.status_date,
                     excluded.registration,excluded.filed,excluded.txn)
                WHERE excluded.txn > marks.txn OR (excluded.txn = marks.txn AND ?)
            """, (not annual,))
            changed = con.execute("SELECT changes()").fetchone()[0]
            con.execute("INSERT INTO main.imports SELECT * FROM batch.imports")
            con.execute("INSERT INTO main.archive_audit SELECT * FROM batch.archive_audit")
            return changed
    finally:
        con.execute("DETACH DATABASE batch")


def order(rows, start, through):
    parts = [name for name in rows if ANNUAL.fullmatch(name)]
    if not parts or len({name.rsplit("-", 1)[0] for name in parts}) != 1:
        raise ValueError("select a single annual release")
    parts.sort(key=lambda name: int(name.rsplit("-", 1)[1][:-4]))
    if [int(x.rsplit("-", 1)[1][:-4]) for x in parts] != list(range(1, len(parts)+1)):
        raise ValueError("non-contiguous historical feed")
    days = calendar(start, through)
    if {name for name in rows if DAILY.fullmatch(name)} != days:
        raise ValueError("daily date window does not match inventory")
    if len(rows) != len(parts) + len(days):
        raise ValueError("unexpected manifest entry")
    return parts + sorted(days)


def build(folder, existing, dest, rows, names, workers, wait_limit):
    """Preserve order despite parallel XML decoding. Wait only for finalized files."""
    dest.parent.mkdir(exist_ok=True, parents=True)
    with closing(sqlite3.connect(dest, timeout=5)) as con, tempfile.TemporaryDirectory(
            dir=dest.parent, prefix="batch-") as work, ProcessPoolExecutor(max_workers=workers) as pool:
        initialize(con)
        con.execute("PRAGMA cache_size=-65536")
        con.execute("PRAGMA synchronous=FULL")
        receipts = dict(con.execute("SELECT file,digest FROM imports"))
        if names[:len(receipts)] != [n for n in names if n in receipts] or receipts.keys()-set(names):
            raise ValueError("existing receipts are not a prefix of this build")
        pending = {}
        next_step = 0
        deadline = time.monotonic() + wait_limit
        while next_step < len(names):
            if shutil.disk_usage(dest.parent).free < RESERVE:
                raise ValueError("disk reserve")
            # Reserve the head's slot if it has not arrived. Distant, already downloaded
            # files must never fill the whole queue and prevent the next receipt.
            for name in names[next_step:next_step + workers + 2]:
                if name in pending:
                    continue
                path = next((root/name for root in (folder, existing) if (root/name).is_file()), None)
                if path is None:
                    continue
                size = rows[name]["bytes"]
                if name in receipts:
                    # Recheck all ZIP bytes. CRC and XML structure were checked before receipt.
                    with path.open("rb") as stream:
                        if path.stat().st_size != size or hashlib.file_digest(stream, "sha256").hexdigest() != receipts[name]:
                            raise ValueError("changed receipt " + name)
                    pending[name] = None
                else:
                    tmp = Path(work) / (name + ".db")
                    pending[name] = (tmp, pool.submit(build_part, path, size, tmp))
            name = names[next_step]
            if name not in pending:
                if time.monotonic() >= deadline:
                    raise FileNotFoundError(name)
                time.sleep(8)
                continue
            job = pending.pop(name)
            if job:
                tmp, result = job
                count = result.result()
                changes = merge(con, tmp, name)
                tmp.unlink()
                print(next_step+1, name, count, changes, flush=True)
            next_step += 1
            deadline = time.monotonic() + wait_limit
        if con.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError("integrity check failed")
        print("Checked", con.execute("SELECT count(*),sum(records) FROM imports").fetchone(),
              "Distinct", con.execute("SELECT count(*) FROM marks").fetchone()[0])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("existing", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--through", type=date.fromisoformat, required=True)
    parser.add_argument("--wait", type=int, default=0)
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=3)
    args = parser.parse_args()
    rows = portal_inventory(args.manifest)
    names = order(rows, args.start, args.through)
    build(args.folder, args.existing, args.dest, rows, names, args.workers, args.wait)


if __name__ == "__main__":
    main()
