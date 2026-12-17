"""Local image snapshots, draft settings and provenance. Never store consent."""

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


BRAND_SHARING_BLOCKED = "This artwork is saved as a brand asset on this PC. Community sharing is disabled."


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
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("""CREATE TABLE IF NOT EXISTS drafts (
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, saved TEXT NOT NULL,
                source BLOB NOT NULL, sha256 TEXT NOT NULL, settings TEXT NOT NULL, thumb BLOB NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS community_artwork (
                draft_id INTEGER PRIMARY KEY REFERENCES drafts(id) ON DELETE CASCADE,
                provenance TEXT NOT NULL)""")
            db.execute("CREATE TABLE IF NOT EXISTS brand_artwork (sha256 TEXT PRIMARY KEY)")
            yield db
    except (OSError, sqlite3.Error):
        raise LibraryError("Could not access My images. Check your local storage and try again.") from None


def save(draft, thumbnail, *, provenance=None):
    if (not 0 < len(draft.source) <= MAX_IMAGE_BYTES or not 0 < len(thumbnail) <= 65536
            or len(draft.settings) > 8192 or not 1 <= len(draft.name) <= 255):
        raise LibraryError("This draft exceeds the storage limits.")
    values = (draft.name, utcnow().isoformat(), draft.source, digest(draft.source),
              draft.settings, thumbnail)
    with _database() as db:
        if draft.key is None:
            key = db.execute("""INSERT INTO drafts (name,saved,source,sha256,settings,thumb)
                                VALUES (?,?,?,?,?,?)""", values).lastrowid
            if provenance is not None:
                db.execute("INSERT INTO community_artwork VALUES (?,?)", (key, provenance))
            return key
        updated = db.execute("""UPDATE drafts SET name=?,saved=?,source=?,sha256=?,settings=?,thumb=?
                                WHERE id=? AND sha256=? AND id NOT IN (SELECT draft_id FROM community_artwork)""",
                             (*values, draft.key, digest(draft.source)))
        if updated.rowcount != 1:
            raise LibraryError("This draft is missing or its image changed. Reopen My images.")
        return draft.key


PAGE_SIZE = 20


def recent(offset=0):
    with _database() as db:
        return db.execute("""SELECT id,substr(name,1,255),substr(saved,1,48),
                             CASE WHEN length(thumb)<=65536 THEN thumb END,
                             CASE WHEN sha256 IN (SELECT sha256 FROM brand_artwork) THEN -1
                                  ELSE id IN (SELECT draft_id FROM community_artwork) END
                             FROM drafts ORDER BY saved DESC,id DESC
                             LIMIT ? OFFSET ?""", (PAGE_SIZE + 1, offset)).fetchall()


def load(key):
    draft, provenance = _load(key)
    if provenance is not None:
        raise LibraryError("This is a finished image. Select Copy to Community to export it.")
    return draft


def load_community(key):
    draft, provenance = _load(key)
    if is_brand(digest(draft.source)):
        raise LibraryError(BRAND_SHARING_BLOCKED)
    if provenance is None:
        raise LibraryError("Private drafts lack Community provenance. Save a text-only creation or a verified Commons CC0 edit to My Images.")
    if not isinstance(provenance, str) or not 0 < len(provenance) <= 8192:
        raise LibraryError("The saved Community provenance is damaged.")
    return draft, provenance


def load_for_edit(key):
    return _load(key)


def is_brand(image_hash):
    with _database() as db:
        return db.execute("SELECT 1 FROM brand_artwork WHERE sha256=?", (image_hash,)).fetchone() is not None


def inherit_brand(previous_hash, result_hash):
    with _database() as db:
        db.execute("INSERT OR IGNORE INTO brand_artwork SELECT ? FROM brand_artwork WHERE sha256=?",
                   (result_hash, previous_hash))


@contextmanager
def brand_export(image_hash):
    with _database() as db:
        db.execute("INSERT OR IGNORE INTO brand_artwork VALUES (?)", (image_hash,))
        yield


@contextmanager
def community_export(image_hash):
    with _database() as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM brand_artwork WHERE sha256=?", (image_hash,)).fetchone():
            raise LibraryError(BRAND_SHARING_BLOCKED)
        yield


def _load(key):
    with _database() as db:
        row = db.execute("""SELECT name,source,sha256,settings,provenance FROM drafts
                            LEFT JOIN community_artwork ON draft_id=id WHERE id=?""", (key,)).fetchone()
    if row:
        name, source, expected, settings, provenance = row
        if (isinstance(name, str) and isinstance(source, bytes) and isinstance(settings, str)
                and len(settings) <= 8192 and len(name) <= 255 and digest(source) == expected):
            return Draft(name, source, settings, key), provenance
    raise LibraryError("This draft is missing or damaged. Import the original again.")


def remove(key):
    with _database() as db:
        db.execute("DELETE FROM drafts WHERE id=?", (key,))
