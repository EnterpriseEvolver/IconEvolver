"""Community discovery. A listing is never an advisor asset or license decision."""
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import os

from iconevolver.compatibility import profile_root
from pathlib import Path
import re
from secrets import token_hex
from tempfile import TemporaryDirectory
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from iconevolver.domain.intent import bounded_text
from iconevolver.services import itch
from iconevolver.services.community_pack import (
    FILENAME, MAX_CATALOG, MAX_LISTINGS, draft_title, parse_receipt, positive_id, sha256_id, suggested_keywords,
)

CATALOG = Path(__file__).with_name("community.json")
CATALOG_URL = re.compile(r"https://raw\.githubusercontent\.com/[A-Za-z0-9_-]+/"
                         r"[A-Za-z0-9_.-]+/[A-Za-z0-9_-]+/catalog\.json")
PILOT_PORTAL = "https://enterpriseevolver-iconevolver-community.eastus.cloudapp.azure.com"
PILOT_CATALOG = "https://raw.githubusercontent.com/EnterpriseEvolver/IconEvolver-Community/main/catalog.json"
LEGACY_PILOT = (
    "https://enterpriseevolver-iconpress-community.eastus.cloudapp.azure.com",
    "https://raw.githubusercontent.com/EnterpriseEvolver/IconPress-Community/main/catalog.json",
)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def publishing_origin(value):
    if not isinstance(value, str) or not re.fullmatch(r"https://[a-z0-9-]+(?:\.[a-z0-9-]+)+/?", value):
        raise ValueError("Community portal requires an HTTPS origin.")
    return value.rstrip("/")


def catalog_url(value):
    if (not isinstance(value, str) or not CATALOG_URL.fullmatch(value)
            or urlsplit(value).path.split("/")[2] in {".", ".."}):
        raise ValueError("Community requires a raw GitHub catalog URL.")
    return value


@dataclass(frozen=True)
class CommunitySettings:
    portal: str
    catalog: str

    def __post_init__(self):
        object.__setattr__(self, "portal", publishing_origin(self.portal))
        catalog_url(self.catalog)
        # Move only the exact retired pilot pair. Keep custom deployments and
        # disabled opt-ins unchanged; no redirects, credentials or profile writes.
        if (self.portal, self.catalog) == LEGACY_PILOT:
            object.__setattr__(self, "portal", PILOT_PORTAL)
            object.__setattr__(self, "catalog", PILOT_CATALOG)

    @classmethod
    def for_desktop(cls):
        folder = profile_root()
        try:
            config = _read(folder / "community.json", 4096)
            if isinstance(config, dict) and config.get("enabled") is True:
                if set(config) == {"enabled", "portal", "catalog"}:
                    return cls(config["portal"], config["catalog"])
        except (OSError, ValueError, RecursionError):
            pass
        return None


def _words(value):
    return set(re.findall(r"[^\W_]+", value.casefold()))


def community_draft_url(origin, filename, title="", *, keywords=None):
    """Open a review form using only publishable labels and the ZIP basename."""
    if not FILENAME.fullmatch(filename):
        raise ValueError("Use an itch.io-compatible ZIP filename.")
    if not title:
        stem = re.sub(r"-[0-9a-f]{8}$", "", filename[:-4])
        title = re.sub(r"[-_]+", " ", stem).strip().title()
    title = draft_title(title)
    if keywords is None:
        keywords = suggested_keywords(title) or ("artwork",)
    return publishing_origin(origin) + "/?" + urlencode({
        "title": title or "Community artwork", "filename": filename,
        "keywords": ", ".join(keywords)})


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


@dataclass(frozen=True)
class SharedListing(Listing):
    id: str = ""
    filename: str = ""
    zip_sha256: str = ""
    provenance: dict | None = None

    @classmethod
    def parse_shared(cls, data):
        if (not isinstance(data, dict) or set(data) != {"id", "listing", "filename", "zip_sha256", "provenance"}
                or not sha256_id(data["id"]) or not sha256_id(data["zip_sha256"])
                or not isinstance(data["filename"], str) or not FILENAME.fullmatch(data["filename"])):
            raise ValueError("Invalid shared listing.")
        item = Listing.parse(data["listing"])
        return cls(item.title, item.creator, item.url, item.keywords, item.license, data["id"], data["filename"],
                   data["zip_sha256"], parse_receipt(data["provenance"]))


def parse_shared_catalog(raw):
    if len(raw) > MAX_CATALOG:
        raise ValueError("Shared catalog size exceeded.")
    data = json.loads(raw)
    if (not isinstance(data, dict) or set(data) != {"schema", "generation", "listings"}
            or type(data["schema"]) is not int or data["schema"] != 1
            or not positive_id(data["generation"]) or not isinstance(data["listings"], list)
            or len(data["listings"]) > MAX_LISTINGS):
        raise ValueError("Invalid shared catalog.")
    items = [SharedListing.parse_shared(row) for row in data["listings"]]
    if len({item.id for item in items}) != len(items):
        raise ValueError("Duplicate shared catalog listing.")
    return data["generation"], [(item, "Shared catalog") for item in items]


def load_shared(url, origin, *, opener=None):
    """Fetch a fresh snapshot. Never reuse failed or older downloads as listings."""
    request = Request(catalog_url(url) + "?refresh=" + token_hex(12),
                      headers={"Cache-Control": "no-cache", "User-Agent": "IconEvolver"})
    freshness = Request(publishing_origin(origin) + "/catalog-generation", headers={"Cache-Control": "no-cache"})
    opener = opener or build_opener(NoRedirect()).open
    with opener(request, timeout=8) as response:
        generation, listings = parse_shared_catalog(response.read(MAX_CATALOG + 1))
    with opener(freshness, timeout=8) as response:
        current = json.loads(response.read(32))
    if not positive_id(current) or current != generation:
        raise ValueError("The public catalog is waiting for its latest update.")
    return generation, listings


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
    return json.loads(raw.decode("utf-8-sig"))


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
