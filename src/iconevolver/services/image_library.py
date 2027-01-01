"""Local image snapshots, draft settings and provenance. Never store consent."""

from contextlib import closing, contextmanager
from dataclasses import dataclass, field
import os

from iconevolver.compatibility import profile_root
from pathlib import Path
import sqlite3

from iconevolver.domain.verification import utcnow
from iconevolver.domain.intent import bounded_text
from iconevolver.services.export import digest
from iconevolver.services.raster import MAX_IMAGE_BYTES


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
    folder = profile_root()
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
            db.execute("""CREATE TABLE IF NOT EXISTS image_lists (
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL COLLATE NOCASE UNIQUE)""")
            db.execute("""CREATE TABLE IF NOT EXISTS image_list_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                list_id INTEGER NOT NULL REFERENCES image_lists(id) ON DELETE CASCADE,
                draft_id INTEGER NOT NULL REFERENCES drafts(id) ON DELETE CASCADE,
                position INTEGER NOT NULL, UNIQUE(list_id, position))""")
            db.execute("CREATE INDEX IF NOT EXISTS image_list_drafts ON image_list_items(draft_id)")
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
        row = db.execute("""SELECT name,CASE WHEN length(source) BETWEEN 1 AND ? THEN source END,
                                   sha256,settings,provenance FROM drafts
                            LEFT JOIN community_artwork ON draft_id=id WHERE id=?""",
                         (MAX_IMAGE_BYTES, key)).fetchone()
    if row:
        name, source, expected, settings, provenance = row
        if (isinstance(name, str) and isinstance(source, bytes) and isinstance(settings, str)
                and len(settings) <= 8192 and len(name) <= 255 and digest(source) == expected):
            return Draft(name, source, settings, key), provenance
    raise LibraryError("This draft is missing or damaged. Import the original again.")


def remove(key):
    with _database() as db:
        db.execute("DELETE FROM drafts WHERE id=?", (key,))


def image_lists():
    with _database() as db:
        return db.execute("SELECT id,name FROM image_lists ORDER BY name,id").fetchall()


def _list_name(name):
    try:
        return bounded_text(name, 120)
    except ValueError:
        raise LibraryError("Enter a list name of up to 120 characters.") from None


def create_list(name):
    name = _list_name(name)
    with _database() as db:
        try:
            return db.execute("INSERT INTO image_lists(name) VALUES (?)", (name,)).lastrowid
        except sqlite3.IntegrityError:
            raise LibraryError("An image list with that name already exists.") from None


def rename_list(key, name):
    name = _list_name(name)
    with _database() as db:
        try:
            changed = db.execute("UPDATE image_lists SET name=? WHERE id=?", (name, key))
        except sqlite3.IntegrityError:
            raise LibraryError("An image list with that name already exists.") from None
        if changed.rowcount != 1:
            raise LibraryError("This image list is missing. Reopen My images.")


def remove_list(key):
    with _database() as db:
        db.execute("DELETE FROM image_lists WHERE id=?", (key,))


def list_items(key):
    with _database() as db:
        return db.execute("""SELECT items.id,items.draft_id,substr(drafts.name,1,255)
                             FROM image_list_items AS items JOIN drafts ON drafts.id=items.draft_id
                             WHERE items.list_id=? ORDER BY items.position""", (key,)).fetchall()


def add_to_list(key, draft_ids):
    draft_ids = tuple(draft_ids)
    if not draft_ids:
        raise LibraryError("Select at least one saved image.")
    with _database() as db:
        db.execute("BEGIN IMMEDIATE")
        try:
            position = db.execute("SELECT COALESCE(MAX(position),0) FROM image_list_items WHERE list_id=?", (key,)).fetchone()[0]
            for draft_id in draft_ids:
                position += 1
                item = db.execute("INSERT INTO image_list_items(list_id,draft_id,position) VALUES (?,?,?)",
                                  (key, draft_id, position)).lastrowid
            return item
        except sqlite3.IntegrityError:
            raise LibraryError("The image or list is missing. Refresh My images.") from None


def remove_from_list(key, item_id):
    with _database() as db:
        db.execute("DELETE FROM image_list_items WHERE list_id=? AND id=?", (key, item_id))


def move_list_item(key, item_id, direction):
    if direction not in (-1, 1):
        raise LibraryError("Choose Up or Down to change the list order.")
    with _database() as db:
        db.execute("BEGIN IMMEDIATE")
        rows = db.execute("SELECT id,position FROM image_list_items WHERE list_id=? ORDER BY position", (key,)).fetchall()
        for index, (row_id, position) in enumerate(rows):
            if row_id == item_id:
                break
        else:
            raise LibraryError("This list item is missing. Refresh My images.")
        neighbor = index + direction
        if 0 <= neighbor < len(rows):
            other_id, other_position = rows[neighbor]
            db.execute("UPDATE image_list_items SET position=-1 WHERE id=?", (item_id,))
            db.execute("UPDATE image_list_items SET position=? WHERE id=?", (position, other_id))
            db.execute("UPDATE image_list_items SET position=? WHERE id=?", (other_position, item_id))
