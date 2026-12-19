"""Local, curated CC0 packs. Butler owns authentication and upload."""
from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import json
import os

from iconevolver.compatibility import profile_root
from pathlib import Path
import re
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZipFile

from iconevolver.domain.intent import bounded_text
from iconevolver.services.raster import decode_image


class ShareError(Exception):
    pass


def home():
    return profile_root() / "itch"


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
                 f"IconEvolver • {self.provider} • reported model: {self.model}\nSHA-256: {digest}\n")
        return digest, entry, self.png


CC0_URL = "https://creativecommons.org/publicdomain/zero/1.0/"
CC0_NOTICE = (
    "I dedicate any copyright and related rights I hold in this AI-generated image "
    "under CC0 1.0 Universal. You may copy, modify and share it, including commercially, "
    "without credit. Third-party rights may still apply.\n" + CC0_URL
)


def pack(path, rows):
    notes = ["IconEvolver | AI-generated artwork\nNo rights clearance is guaranteed.\n"]
    with ZipFile(path, "x") as archive:
        for number, (digest, entry, data) in enumerate(rows, 1):
            if sha256(data).hexdigest() != digest:
                raise ShareError("Local collection changed. Check the saved artwork.")
            name = f"icon-{number:03d}.png"
            archive.writestr(name, data)
            notes.append(f"{name} — {entry}{CC0_NOTICE}\n")
        archive.writestr("CREDITS.txt", "\n".join(notes).encode("utf-8"))


def project_url(value):
    owner, slug = project(value).split("/")
    return f"https://{owner}.itch.io/{slug}"


def projects():
    """Most recent first. Import the previous single-project settings on read."""
    try:
        data = json.loads((home() / "settings.json").read_text(encoding="utf-8"))
        records = data.get("projects", [data])
        if not isinstance(records, list):
            return {}
    except (OSError, ValueError, AttributeError, RecursionError):
        return {}
    result = {}
    for record in records[:100]:
        try:
            url = project_url(bounded_text(record["url"], 200))
            credit = bounded_text(record["credit"], 60)
            result.setdefault(url, credit)
        except (KeyError, TypeError, ValueError, ShareError):
            continue
    return result


def valid_tool(value):
    if not isinstance(value, str) or not value or "\x00" in value:
        return False
    tool = Path(value)
    try:
        return (tool.is_absolute() and tool.name.lower() == "butler.exe"
                and not str(tool).startswith("\\\\") and tool.is_file())
    except OSError:
        return False


def find_butler():
    """Only consider a previously selected tool or the itch app's active version."""
    try:
        saved = json.loads((home() / "settings.json").read_text(encoding="utf-8")).get("butler")
        if valid_tool(saved):
            return saved
    except (OSError, ValueError, AttributeError, RecursionError):
        pass
    base = Path(os.environ.get("APPDATA", ""))
    if not base.is_absolute() or str(base).startswith("\\\\"):
        return ""
    root = base / "itch" / "broth" / "butler"
    try:
        with (root / ".chosen-version").open(encoding="ascii") as stream:
            version = stream.read(64).strip()
        if re.fullmatch(r"[0-9]+(?:\.[0-9]+){2}", version):
            path = root / "versions" / version / "butler.exe"
            if valid_tool(str(path)) and path.resolve() == path:
                return str(path)
    except (OSError, ValueError, RuntimeError):
        pass
    return ""


def remember(credit, url, butler=""):
    recent = projects()
    url = project_url(url)
    recent.pop(url, None)
    entries = [{"url": url, "credit": bounded_text(credit, 60)}]
    entries.extend({"url": u, "credit": c} for u, c in recent.items())
    settings = dict(projects=entries[:100], butler=butler if valid_tool(butler) else find_butler())
    folder = home()
    folder.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder) as temp:
        path = Path(temp) / "settings.json"
        path.write_text(json.dumps(settings), encoding="utf-8")
        path.replace(folder / "settings.json")


def keywords(title):
    words = re.findall(r"[^\W_]+", title.casefold())
    return ", ".join(list(dict.fromkeys(["iconevolver", "ai-generated"] + [
        w for w in words if 2 < len(w) <= 40 and w not in {"the", "and", "with", "for", "from"}
        and not re.fullmatch("[0-9a-f]{8}", w)]))[:12])


def push(exe, archive, target):
    if not valid_tool(exe):
        raise ShareError("Choose your installed butler.exe and run butler login first.")
    tool = Path(exe)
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
            channel = ("iconevolver-" + uuid4().hex[:12],)
            conn.execute("INSERT INTO channel VALUES (?)", channel)
            conn.commit()  # Keep the destination stable even after an ambiguous network failure.
            conn.execute("BEGIN IMMEDIATE")
        if not re.fullmatch(r"(?:iconevolver|iconpress)-[0-9a-f]{12}", channel[0]):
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
