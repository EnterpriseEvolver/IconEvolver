"""Local, curated CC0 packs. Butler owns authentication and upload."""
from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZipFile

from iconpress.domain.intent import bounded_text
from iconpress.services.raster import decode_image


class ShareError(Exception):
    pass


def home():
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "IconPress" / "itch"


def project(value):
    match = re.fullmatch(r"(?:https://([a-z0-9][a-z0-9-]{0,62})\.itch\.io|([a-z0-9][a-z0-9-]{0,62}))/([a-z0-9][a-z0-9-]{0,99})/?", value.strip())
    if not match:
        raise ShareError("Use your project URL, such as https://artist.itch.io/my-icons")
    return f"{match[1] or match[2]}/{match[3]}"


@dataclass(frozen=True)
class Contribution:
    title: str
    credit: str
    provider: str
    model: str
    png: bytes

    @classmethod
    def prepare(cls, artifact, title, credit, consent):
        if consent is not True:
            raise ShareError("Review and accept the CC0 dedication for this image.")
        result = artifact.result
        try:
            title = bounded_text(title, 90)
            credit = bounded_text(credit, 60)
            model = bounded_text(result.reported_model or "unreported", 200)
        except ValueError:
            raise ShareError("Enter a title (1–90 characters) and public name (1–60).") from None
        if not re.fullmatch(r"[A-Za-z0-9._:/-]+", model):
            model = "unreported"
        with decode_image(result.data, result.mime_type) as image:
            image.info.clear()
            out = BytesIO()
            image.save(out, "PNG")
        return cls(title, credit, result.provider, model, out.getvalue())

    def row(self):
        digest = sha256(self.png).hexdigest()
        entry = (f"{self.title}\nShared by {self.credit}\nAI-generated from text with "
                 f"IconPress • {self.provider} • reported model: {self.model}\nSHA-256: {digest}\n")
        return digest, entry, self.png


def pack(path, rows):
    notes = ["IconPress • AI-generated artwork\n\nCC0 1.0 Universal\n"
             "https://creativecommons.org/publicdomain/zero/1.0/\n"
             "Each contributor dedicates any copyright and related rights they hold in "
             "their contribution under CC0. Credit is welcome and optional. Third-party "
             "rights may still apply. No rights clearance is guaranteed.\n"]
    with ZipFile(path, "x") as archive:
        for number, (digest, entry, data) in enumerate(rows, 1):
            if sha256(data).hexdigest() != digest:
                raise ShareError("Local collection changed. Check the saved artwork.")
            name = f"icon-{number:03d}.png"
            archive.writestr(name, data)
            notes.append(f"{name} — {entry}")
        archive.writestr("CREDITS.txt", "\n".join(notes).encode("utf-8"))


def defaults():
    try:
        data = json.loads((home() / "settings.json").read_text(encoding="utf-8"))
        return tuple(str(data[k]) for k in ("credit", "url", "butler"))
    except (OSError, ValueError, KeyError, TypeError):
        return "", "", ""


def remember(credit, url, butler):
    home().mkdir(parents=True, exist_ok=True)
    (home() / "settings.json").write_text(
        json.dumps(dict(credit=credit, url=url, butler=butler)), encoding="utf-8")


def push(exe, archive, target):
    tool = Path(exe)
    if (not tool.is_absolute() or tool.name.lower() != "butler.exe"
            or str(tool).startswith("\\\\") or not tool.is_file()):
        raise ShareError("Choose your installed butler.exe and run butler login first.")
    # Use Butler's own login. Never forward provider keys or an ambient CI token.
    env = {k: os.environ[k] for k in ("SYSTEMROOT", "USERPROFILE", "LOCALAPPDATA",
           "APPDATA", "TEMP", "TMP", "HOMEDRIVE", "HOMEPATH") if k in os.environ}
    try:
        subprocess.run([str(tool), "push", str(archive), target], cwd=tool.parent,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       env=env, check=True, timeout=180, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        raise ShareError("Upload unconfirmed. Check itch.io, your project URL and butler login before retrying.") from None


def publish(item, url, exe, authorize, upload=None):
    """One independent channel per local collection. Serialize updates across processes."""
    target = project(url)
    root = home()
    root.mkdir(parents=True, exist_ok=True)
    db = root / (sha256(target.encode()).hexdigest() + ".sqlite3")
    with closing(sqlite3.connect(db, timeout=1)) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("CREATE TABLE IF NOT EXISTS channel (name TEXT)")
        conn.execute("CREATE TABLE IF NOT EXISTS art (digest TEXT PRIMARY KEY, entry TEXT, png BLOB)")
        channel = conn.execute("SELECT name FROM channel").fetchone()
        if not channel:
            channel = ("iconpress-" + uuid4().hex[:12],)
            conn.execute("INSERT INTO channel VALUES (?)", channel)
            conn.commit()  # Keep the destination stable even after an ambiguous network failure.
            conn.execute("BEGIN IMMEDIATE")
        if not re.fullmatch(r"iconpress-[0-9a-f]{12}", channel[0]):
            raise ShareError("Invalid saved channel.")
        row = item.row()
        if conn.execute("SELECT 1 FROM art WHERE digest=?", (row[0],)).fetchone():
            raise ShareError("This image is already in this collection.")
        conn.execute("INSERT INTO art VALUES (?, ?, ?)", row)
        count, size = conn.execute("SELECT count(*), sum(length(png)) FROM art").fetchone()
        if size > 400_000_000 or count > 250:
            raise ShareError("Collection full. Start a new itch.io project.")
        with TemporaryDirectory(dir=root) as folder:
            archive = Path(folder) / "icons.zip"
            pack(archive, conn.execute("SELECT digest, entry, png FROM art ORDER BY rowid"))
            authorize()
            (upload or push)(exe, archive, target + ":" + channel[0])
            conn.commit()
    return count
