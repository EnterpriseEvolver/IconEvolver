"""Persistent roles, listing ownership and a durable desired catalog."""
from contextlib import closing, contextmanager
from hashlib import sha256
import json
import sqlite3
import time

from iconevolver.community_server.providers import ProviderError
from iconevolver.services.community import MAX_LISTINGS, parse_shared_catalog
from iconevolver.services.community_pack import MAX_CATALOG


class Forbidden(Exception):
    pass


class CatalogStore:
    def __init__(self, path, owner):
        self.path, self.owner = path, owner
        with closing(self.connect()) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS moderators (account INTEGER PRIMARY KEY);
                CREATE TABLE IF NOT EXISTS listings (
                    id TEXT PRIMARY KEY, owner INTEGER NOT NULL, upload INTEGER UNIQUE NOT NULL,
                    artwork TEXT UNIQUE NOT NULL, data TEXT NOT NULL,
                    state TEXT NOT NULL CHECK (state IN ('visible', 'hidden', 'withdrawn', 'hidden-withdrawn'))
                );
                CREATE TABLE IF NOT EXISTS audit (
                    id INTEGER PRIMARY KEY, timestamp INTEGER NOT NULL, actor INTEGER NOT NULL,
                    action TEXT NOT NULL, target TEXT NOT NULL, reason TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS generations (
                    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
                    desired INTEGER NOT NULL, published INTEGER NOT NULL
                );
                INSERT OR IGNORE INTO generations VALUES (1, 1, 0);
            """)

    def connect(self):
        db = sqlite3.connect(self.path, timeout=45)
        db.row_factory = sqlite3.Row
        return db

    @contextmanager
    def transaction(self):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    def role(self, account, db=None):
        if account == self.owner:
            return "owner"
        if db is None:
            with closing(self.connect()) as connection:
                return self.role(account, connection)
        if db.execute("SELECT 1 FROM moderators WHERE account=?", (account,)).fetchone():
            return "moderator"
        return "member"

    def set_moderator(self, actor, target, grant):
        if actor != self.owner or target == self.owner:
            raise Forbidden("Only the catalog owner can manage moderator assignments.")
        with self.transaction() as db:
            if grant:
                db.execute("INSERT OR IGNORE INTO moderators VALUES (?)", (target,))
            else:
                db.execute("DELETE FROM moderators WHERE account=?", (target,))
            self.audit(db, actor, "grant" if grant else "revoke", str(target), "")

    def moderators(self, actor):
        if actor != self.owner:
            raise Forbidden("Only the catalog owner can view moderator assignments.")
        with closing(self.connect()) as db:
            return [row["account"] for row in db.execute("SELECT account FROM moderators ORDER BY account")]

    @staticmethod
    def audit(db, actor, action, target, reason):
        db.execute("INSERT INTO audit (timestamp, actor, action, target, reason) VALUES (?, ?, ?, ?, ?)",
                   (int(time.time()), actor, action, target, reason))

    @staticmethod
    def changed(db):
        db.execute("UPDATE generations SET desired=desired+1 WHERE singleton=1")

    def add(self, actor, upload, data):
        artwork = data["provenance"]["image_sha256"]
        item = data["id"]
        with self.transaction() as db:
            existing = db.execute("SELECT * FROM listings WHERE upload=? OR artwork=?", (upload, artwork)).fetchall()
            if existing:
                if (len(existing) == 1 and existing[0]["id"] == item and existing[0]["owner"] == actor
                        and existing[0]["state"] == "visible" and json.loads(existing[0]["data"]) == data):
                    return item
                raise ValueError("This file or artwork already has a catalog record. Contact a moderator for help.")
            if db.execute("SELECT COUNT(*) FROM listings WHERE state='visible'").fetchone()[0] >= MAX_LISTINGS:
                raise ValueError("The shared catalog is full.")
            db.execute("INSERT INTO listings VALUES (?, ?, ?, ?, ?, 'visible')",
                       (item, actor, upload, artwork, json.dumps(data, ensure_ascii=False)))
            self.audit(db, actor, "post", item, "CC0 1.0 accepted")
            self.changed(db)
            self.snapshot(db)
        return item

    def listing_id(self, upload, archive_digest):
        return sha256(f"{upload}:{archive_digest}".encode("ascii")).hexdigest()

    def manage(self, actor, item, action, reason):
        with self.transaction() as db:
            row = db.execute("SELECT * FROM listings WHERE id=?", (item,)).fetchone()
            if row is None:
                raise ValueError("Listing does not exist.")
            if action == "withdraw":
                if actor != row["owner"]:
                    raise Forbidden("Only the contributor can withdraw this listing.")
                target = {"visible": "withdrawn", "hidden": "hidden-withdrawn"}.get(row["state"])
            else:
                if self.role(actor, db) == "member":
                    raise Forbidden("A moderator or catalog owner is required.")
                target = {"hide": {"visible": "hidden"}, "restore": {"hidden": "visible"}}[action].get(row["state"])
            if target is None:
                return
            if target == "visible" and db.execute(
                    "SELECT COUNT(*) FROM listings WHERE state='visible'").fetchone()[0] >= MAX_LISTINGS:
                raise ValueError("The shared catalog is full.")
            db.execute("UPDATE listings SET state=? WHERE id=?", (target, item))
            self.audit(db, actor, action, item, reason)
            self.changed(db)
            self.snapshot(db)

    def get(self, item, state):
        with closing(self.connect()) as db:
            row = db.execute("SELECT data FROM listings WHERE id=? AND state=?", (item, state)).fetchone()
        return json.loads(row["data"]) if row else None

    def generation(self):
        with closing(self.connect()) as db:
            return db.execute("SELECT desired FROM generations").fetchone()[0]

    def public_listings(self):
        with closing(self.connect()) as db:
            return [json.loads(row["data"]) for row in db.execute(
                "SELECT data FROM listings WHERE state='visible' ORDER BY rowid DESC")]

    def account_listings(self, actor):
        with closing(self.connect()) as db:
            if self.role(actor, db) == "member":
                return db.execute("SELECT * FROM listings WHERE owner=? ORDER BY rowid DESC", (actor,)).fetchall()
            return db.execute("SELECT * FROM listings ORDER BY rowid DESC").fetchall()

    @staticmethod
    def snapshot(db):
        generation, synced = db.execute("SELECT desired, published FROM generations").fetchone()
        rows = db.execute("SELECT data FROM listings WHERE state='visible' ORDER BY rowid DESC")
        raw = json.dumps({"schema": 1, "generation": generation, "listings": [json.loads(row[0]) for row in rows]},
                         ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if len(raw) > MAX_CATALOG:
            raise ValueError("The shared catalog reached its size limit.")
        parse_shared_catalog(raw)
        return generation, synced, raw

    def sync(self, github):
        """Hold writer lock across publish so a pending hide cannot be overwritten."""
        with self.transaction() as db:
            desired, published, raw = self.snapshot(db)
            if published == desired:
                return
            github.publish(raw)
            db.execute("UPDATE generations SET published=? WHERE singleton=1", (desired,))

    def try_sync(self, github):
        try:
            self.sync(github)
        except ProviderError:
            return False
        return True
