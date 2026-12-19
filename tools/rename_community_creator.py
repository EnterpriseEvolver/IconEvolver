"""Owner-scoped itch.io account rename; dry run unless --apply is supplied."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlsplit, urlunsplit

from iconevolver.community_server.store import CatalogStore
from iconevolver.services.community import SharedListing


def rename(database, owner, old, new, *, backup=None):
    """Change mutable labels/URLs only; a supplied new backup path enables writes."""
    if (type(owner) is not int or owner <= 0 or old.casefold() == new.casefold()
            or any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,59}", x) for x in (old, new))):
        raise ValueError("Expected a positive owner ID and two distinct itch.io usernames.")
    database = Path(database).resolve(strict=True)
    with closing(sqlite3.connect(database.as_uri() + "?mode=rw", uri=True, timeout=45)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN IMMEDIATE")
        try:
            changes = []
            for row in db.execute("SELECT id,data FROM listings WHERE owner=?", (owner,)):
                data = json.loads(row["data"])
                SharedListing.parse_shared(data)
                listing = data["listing"]
                url = urlsplit(listing["url"])
                if url.hostname != old.casefold() + ".itch.io":
                    continue
                listing["url"] = urlunsplit(url._replace(netloc=new.casefold() + ".itch.io"))
                if listing["creator"] == old:
                    listing["creator"] = new
                SharedListing.parse_shared(data)
                changes.append((json.dumps(data, ensure_ascii=False), row["id"]))
            if backup is not None and changes:
                # Online backup uses a separate reader while this connection holds the
                # writer lock, preserving a consistent pre-migration recovery point.
                backup = Path(backup)
                with backup.open("xb"):
                    pass
                backup.chmod(0o600)
                with closing(sqlite3.connect(database)) as source, closing(sqlite3.connect(backup)) as target:
                    source.backup(target)
                    if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                        raise ValueError("Backup integrity check failed.")
                for raw, item in changes:
                    db.execute("UPDATE listings SET data=? WHERE id=? AND owner=?", (raw, item, owner))
                    CatalogStore.audit(db, owner, "creator_rename", item, old + " -> " + new)
                CatalogStore.changed(db)
                CatalogStore.snapshot(db)
                db.commit()
            else:
                db.rollback()
            return {"changed": len(changes), "applied": backup is not None,
                    "generation": db.execute("SELECT desired FROM generations").fetchone()[0]}
        except BaseException:
            db.rollback()
            raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database")
    parser.add_argument("owner", type=int)
    parser.add_argument("old")
    parser.add_argument("new")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--backup", help="New private SQLite backup path, required with --apply")
    args = parser.parse_args()
    if args.apply != bool(args.backup):
        parser.error("Use --apply and --backup together.")
    print(json.dumps(rename(args.database, args.owner, args.old, args.new,
                            backup=args.backup if args.apply else None)))
