"""Explicit local drafts. Store image snapshots and settings, never authorizations."""

from contextlib import closing, contextmanager
from dataclasses import dataclass, field
import os
from pathlib import Path
import sqlite3

from iconpress.domain.verification import utcnow
from iconpress.services.export import digest
from iconpress.services.raster import MAX_IMAGE_BYTES


class LibraryError(Exception):
    pass


@dataclass(frozen=True)
class Draft:
    name: str
    source: bytes = field(repr=False)
    settings: str
    key: int | None = None


@contextmanager
def _database():
    folder = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "IconPress"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(folder / "images.db", timeout=2)) as db, db:
            db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_IMAGE_BYTES + 100_000)
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA secure_delete=ON")
            db.execute("""CREATE TABLE IF NOT EXISTS drafts (
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, saved TEXT NOT NULL,
                source BLOB NOT NULL, sha256 TEXT NOT NULL, settings TEXT NOT NULL, thumb BLOB NOT NULL)""")
            yield db
    except (OSError, sqlite3.Error):
        raise LibraryError("Could not access My images. Check your local storage and try again.") from None


def save(draft, thumbnail):
    if (not 0 < len(draft.source) <= MAX_IMAGE_BYTES or not 0 < len(thumbnail) <= 65536
            or len(draft.settings) > 8192 or not 1 <= len(draft.name) <= 255):
        raise LibraryError("This draft exceeds the storage limits.")
    values = (draft.name, utcnow().isoformat(), draft.source, digest(draft.source),
              draft.settings, thumbnail)
    with _database() as db:
        if draft.key is None:
            return db.execute("""INSERT INTO drafts (name,saved,source,sha256,settings,thumb)
                                 VALUES (?,?,?,?,?,?)""", values).lastrowid
        updated = db.execute("""UPDATE drafts SET name=?,saved=?,source=?,sha256=?,settings=?,thumb=?
                                WHERE id=? AND sha256=?""", (*values, draft.key, digest(draft.source)))
        if updated.rowcount != 1:
            raise LibraryError("This draft is missing or its image changed. Reopen My images.")
        return draft.key


PAGE_SIZE = 20


def recent(offset=0):
    with _database() as db:
        return db.execute("""SELECT id,substr(name,1,255),substr(saved,1,48),
                             CASE WHEN length(thumb)<=65536 THEN thumb END FROM drafts ORDER BY saved DESC,id DESC
                             LIMIT ? OFFSET ?""", (PAGE_SIZE + 1, offset)).fetchall()


def load(key):
    with _database() as db:
        row = db.execute("SELECT name,source,sha256,settings FROM drafts WHERE id=?", (key,)).fetchone()
    if row:
        name, source, expected, settings = row
        if (isinstance(name, str) and isinstance(source, bytes) and isinstance(settings, str)
                and len(settings) <= 8192 and len(name) <= 255 and digest(source) == expected):
            return Draft(name, source, settings, key)
    raise LibraryError("This draft is missing or damaged. Import the original again.")


def remove(key):
    with _database() as db:
        db.execute("DELETE FROM drafts WHERE id=?", (key,))
