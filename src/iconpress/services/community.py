"""Offline discovery only. A listing is never an advisor asset or license decision."""
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from iconpress.domain.intent import bounded_text
from iconpress.services import itch

CATALOG = Path(__file__).with_name("community.json")


def _words(value):
    return set(re.findall(r"[^\W_]+", value.casefold()))


@dataclass(frozen=True)
class Listing:
    title: str
    creator: str
    url: str
    keywords: tuple[str, ...]
    license: str = "CC0-1.0"

    @classmethod
    def parse(cls, data):
        if (not isinstance(data, dict) or set(data) != {"title", "creator", "url", "keywords", "license"}
                or data["license"] != "CC0-1.0" or not isinstance(data["keywords"], list)
                or not 1 <= len(data["keywords"]) <= 12):
            raise ValueError("Expected a CC0 listing with 1–12 keywords.")
        owner, slug = itch.project(bounded_text(data["url"], 200)).split("/")
        tags = tuple(dict.fromkeys(bounded_text(k, 40).casefold() for k in data["keywords"]))
        if not all(_words(k) for k in tags):
            raise ValueError("Keywords must include letters or numbers.")
        return cls(bounded_text(data["title"], 90), bounded_text(data["creator"], 60),
                   f"https://{owner}.itch.io/{slug}", tags)

    @property
    def identity(self):
        return self.url, self.title.casefold(), self.creator.casefold()

    def export(self, path):
        with Path(path).open("x", encoding="utf-8") as stream:
            json.dump(asdict(self), stream, ensure_ascii=False, indent=2)


def prepare(title, creator, url, keywords):
    try:
        return Listing.parse(dict(title=title, creator=creator, url=url, license="CC0-1.0",
                                  keywords=[k.strip() for k in bounded_text(keywords, 500).split(",")]))
    except ValueError:
        raise itch.ShareError("Enter 1–12 comma-separated keywords, up to 40 characters each.") from None


def save_local(item):
    folder = itch.home() / "community"
    folder.mkdir(parents=True, exist_ok=True)
    name = sha256(json.dumps(item.identity).encode()).hexdigest() + ".json"
    with TemporaryDirectory(dir=folder) as tmp:
        path = Path(tmp) / name
        item.export(path)
        path.replace(folder / name)


def _read(path, limit):
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Catalog size exceeded.")
    return json.loads(raw.decode("utf-8"))


def load():
    """Keep local entries distinct from curated ones. Report partial results."""
    rows, warnings = [], []
    errors = (OSError, ValueError, RecursionError, itch.ShareError)
    try:
        data = _read(CATALOG, 2_000_000)
        if not isinstance(data, list) or len(data) > 2000:
            raise ValueError
        curated = [Listing.parse(row) for row in data]
        if len({item.identity for item in curated}) != len(curated):
            raise ValueError
        rows.extend((item, "Community") for item in curated)
    except errors:
        warnings.append("Community catalog unavailable or invalid.")
    try:
        for index, path in enumerate((itch.home() / "community").glob("*.json")):
            if index >= 1000:
                warnings.append("Local limit reached.")
                break
            try:
                rows.append((Listing.parse(_read(path, 8192)), "This PC"))
            except errors:
                warnings.append("Invalid local listing skipped.")
    except OSError:
        warnings.append("Local listings unavailable.")
    return rows, " ".join(dict.fromkeys(warnings))


def search(rows, query):
    terms = _words(query)
    if query.strip() and not terms:
        return []
    matches = []
    for item, origin in rows:
        text = " ".join((item.title, item.creator, *item.keywords))
        if terms <= _words(text):
            matches.append((item, origin))
    return sorted(matches, key=lambda row: row[0].title.casefold())
