"""Public, versioned Community provenance shared by desktop and publisher."""

from hashlib import sha256
from io import BytesIO
import json
import re
import unicodedata
from zipfile import BadZipFile, ZipFile, ZipInfo

from iconevolver.domain.verification import Preferences
from iconevolver.domain.intent import bounded_text
from iconevolver.policy.engine import evaluate
from iconevolver.services import itch
from iconevolver.services.raster import RasterError, decode_image

MAX_PACK = 10_000_000
MAX_CATALOG = 950_000
MAX_LISTINGS = 1000
NOTICE = ("I dedicate any copyright and related rights I hold in this artwork under CC0 1.0 Universal. "
          "You may copy, modify and share it, including commercially, without credit. "
          "Third-party rights may still apply.")
PUBLIC_USE = Preferences(intended_use="commercial")
DRAFT_FILE = "community-draft.json"
FILENAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_. -]{0,119}\.zip")
KEYWORD_STOP = frozenset(("the and for from image iconevolver community artwork generated create generate make draw "
                          "original square picture render illustration of with into please add use show that this").split())


def suggested_keywords(*texts):
    words = []
    for text in texts:
        clean = re.sub(r"\S*(?:@|://)\S*", " ", text[:1000])
        words.extend(word for word in re.findall(r"[^\W_]+", clean.casefold())
                     if 2 < len(word) <= 24 and word.isalpha() and word not in KEYWORD_STOP)
    return tuple(dict.fromkeys(words))[:8]


def draft_title(text):
    text = " ".join(text.split())
    return re.sub(r"\.(?:jpe?g|png)$", "", text, flags=re.I)[:90].strip()


def title_slug(title):
    ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", errors="ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "-", ascii_title).strip("-")[:90].rstrip("-")


def draft_details(title, keywords):
    title = bounded_text(title, 90)
    if not title_slug(title):
        raise ValueError("Include a Latin letter or a number in the title for the itch.io filename.")
    keywords = list(dict.fromkeys(bounded_text(word, 40).casefold() for word in keywords))
    if not 1 <= len(keywords) <= 12 or any("," in word or not any(c.isalnum() for c in word) for word in keywords):
        raise ValueError("Enter 1–12 comma-separated keywords of up to 40 characters each.")
    return {"version": 1, "title": title, "keywords": keywords}


def draft_filename_matches(title, filename):
    return bool(FILENAME.fullmatch(filename) and
                re.search(r"(?:^|-)"+re.escape(title_slug(title).casefold())+r"(?:-|$)",
                          title_slug(filename[:-4]).casefold()))


def draft_json(draft):
    if not isinstance(draft, dict) or set(draft) != {"version", "title", "keywords"}:
        raise ValueError("Invalid Community draft details.")
    if (type(draft["version"]) is not int or draft["version"] != 1
            or not isinstance(draft["keywords"], list) or draft_details(draft["title"], draft["keywords"]) != draft):
        raise ValueError("Invalid Community draft details.")
    return json.dumps(draft, ensure_ascii=False, indent=2).encode("utf-8") + b"\n"


def sha256_id(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def positive_id(value):
    return type(value) is int and 0 < value < 2**63


def source_receipt(asset, evidence, policy):
    """Require a fresh deterministic decision with the exact CC0 grant."""
    if (asset is None or evidence is None or evidence.provider != "wikimedia_commons"
            or not positive_id(evidence.page_id) or not positive_id(evidence.revision)
            or evidence.license_uri != itch.CC0_URL or not isinstance(evidence.media_sha1, str)
            or not re.fullmatch(r"[0-9a-f]{40}", evidence.media_sha1)):
        raise ValueError("Community remixes require a verified Commons CC0 1.0 source.")
    decision = evaluate(asset, evidence, PUBLIC_USE, policy)
    if decision.status != "eligible" or decision.obligations != ("PRESERVE_PROVENANCE",):
        raise ValueError("The exact source revision must be eligible for public commercial reuse.")
    return {"kind": "commons-remix", "page_id": evidence.page_id, "revision": evidence.revision,
            "media_sha1": evidence.media_sha1}


def parse_receipt(data):
    if (not isinstance(data, dict) or set(data) != {"version", "license", "image_sha256", "source"}
            or type(data["version"]) is not int or data["version"] != 1
            or data["license"] != itch.CC0_URL or not sha256_id(data["image_sha256"])):
        raise ValueError("Invalid Community provenance.")
    source = data["source"]
    if source == {"kind": "text-only"}:
        return data
    if (not isinstance(source, dict) or set(source) != {"kind", "page_id", "revision", "media_sha1"}
            or source["kind"] != "commons-remix" or not positive_id(source["page_id"])
            or not positive_id(source["revision"]) or not isinstance(source["media_sha1"], str)
            or not re.fullmatch(r"[0-9a-f]{40}", source["media_sha1"])):
        raise ValueError("Invalid Community source provenance.")
    return data


def notice(receipt):
    source = receipt["source"]
    basis = "Creator-declared text-only generation with IconEvolver."
    if source["kind"] == "commons-remix":
        basis = (f"Modified Wikimedia Commons artwork. Source revision {source['revision']}: "
                 f"https://commons.wikimedia.org/w/index.php?oldid={source['revision']}\n"
                 f"Original media SHA-1: {source['media_sha1']}")
    return (f"IconEvolver Community artwork\n{NOTICE}\n{itch.CC0_URL}\n\n{basis}\n"
            f"artwork.png SHA-256: {receipt['image_sha256']}\n")


def zip_bytes(contents):
    output = BytesIO()
    with ZipFile(output, "w") as archive:
        names = ("artwork.png", "LICENSE.txt", "provenance.json")
        if DRAFT_FILE in contents:
            names += (DRAFT_FILE,)
        for name in names:
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, contents[name])
    return output.getvalue()


def make_pack(result, source, *, draft=None):
    with decode_image(result.data, result.mime_type) as image:
        image.info.clear()
        png = BytesIO()
        image.save(png, "PNG")
    receipt = parse_receipt({"version": 1, "license": itch.CC0_URL, "source": source,
                             "image_sha256": sha256(png.getbuffer()).hexdigest()})
    contents = {"artwork.png": png.getvalue(), "LICENSE.txt": notice(receipt).encode("utf-8"),
                "provenance.json": json.dumps(receipt, sort_keys=True).encode("utf-8")}
    if draft is not None:
        contents[DRAFT_FILE] = draft_json(draft)
    output = zip_bytes(contents)
    if len(output) > MAX_PACK:
        raise ValueError("The Community ZIP is larger than 10 MB.")
    return output


def check_png(data):
    offset = 8
    while offset + 12 <= len(data):
        size = int.from_bytes(data[offset:offset + 4], "big")
        kind = data[offset + 4:offset + 8]
        offset += size + 12
        if kind == b"IEND" and size == 0 and offset == len(data):
            return
        if kind not in {b"IHDR", b"IDAT"}:
            break
    raise ValueError("The Community PNG contains unexpected metadata or trailing data.")


def read_pack(raw, *, include_draft=False):
    """Verify exact contents without unpacking paths to disk."""
    if len(raw) > MAX_PACK:
        raise ValueError("The Community ZIP is larger than 10 MB.")
    limits = {"artwork.png": MAX_PACK, "LICENSE.txt": 4096, "provenance.json": 4096}
    try:
        with ZipFile(BytesIO(raw)) as archive:
            files = archive.infolist()
            names = {file.filename for file in files}
            if DRAFT_FILE in names:
                limits[DRAFT_FILE] = 4096
            if len(files) != len(limits) or names != limits.keys():
                raise ValueError("Choose an IconEvolver Community ZIP containing one PNG and its notices.")
            contents = {}
            for file in files:
                limit = limits[file.filename]
                if file.file_size > limit or file.flag_bits & 1:
                    raise ValueError("Invalid Community ZIP entry.")
                with archive.open(file) as stream:
                    contents[file.filename] = stream.read(limit + 1)
                if len(contents[file.filename]) > limit:
                    raise ValueError("Invalid Community ZIP entry.")
        receipt = parse_receipt(json.loads(contents["provenance.json"]))
        draft = None
        if DRAFT_FILE in contents:
            draft = json.loads(contents[DRAFT_FILE])
            if contents[DRAFT_FILE] != draft_json(draft):
                raise ValueError("Use the unmodified ZIP exported by IconEvolver.")
        if (sha256(contents["artwork.png"]).hexdigest() != receipt["image_sha256"]
                or contents["LICENSE.txt"] not in (
                    notice(receipt).encode("utf-8"),
                    notice(receipt).replace("IconEvolver", "IconPress").encode("utf-8"))):
            raise ValueError("The image or license notice differs from the provenance record.")
        if (raw != zip_bytes(contents)
                or contents["provenance.json"] != json.dumps(receipt, sort_keys=True).encode("utf-8")):
            raise ValueError("Use the unmodified ZIP exported by IconEvolver.")
        check_png(contents["artwork.png"])
        with decode_image(contents["artwork.png"], "image/png"):
            pass
    except (BadZipFile, OSError, EOFError, RuntimeError, NotImplementedError, RecursionError, RasterError) as exc:
        raise ValueError("Could not read the IconEvolver Community ZIP.") from exc
    return (receipt, draft) if include_draft else receipt
