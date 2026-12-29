"""Bounded, read-only US word-mark screening. No claim of clearance."""
from contextlib import closing
from datetime import date
from pathlib import Path
import sqlite3

from iconevolver.services.federal_names import category, normalize

REVIEW = "Verify status"
PRIORITY = ("Registered", "Pending application", REVIEW, "Abandoned application", "Cancelled or expired")
LIMIT = 15


def search(path, name):
    if not isinstance(name, str) or len(name) > 120:
        raise ValueError("name")
    key = normalize(name)
    if not 1 <= len(key) <= 512:
        raise ValueError("wording")
    uri = Path(path).resolve().as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True, timeout=1)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA cache_size=-2048")
        day, = db.execute("SELECT day FROM snapshot").fetchone()
        stamp = date.fromisoformat(f"{day[:4]}-{day[4:6]}-{day[6:]}")
        if stamp > date.today():
            raise ValueError("future snapshot")
        rows = db.execute("""SELECT serial,code,reg,txn,review FROM records
                             WHERE norm=? ORDER BY serial LIMIT 2001""", (key,)).fetchall()
    results = []
    for serial, code, number, txn, review in rows[:2000]:
        state = REVIEW if review or txn > day else category(code, number)
        results.append([serial, code if code.isascii() and code.isdigit() and len(code)==3 else '000',
                        txn, state])
    results.sort(key=lambda r: (PRIORITY.index(r[3]), -int(r[2]), r[0]))
    return {"through": stamp.isoformat(), "more": len(rows) > LIMIT, "records": results[:LIMIT]}
