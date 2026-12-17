"""Public, versioned Community provenance shared by desktop and publisher."""

from hashlib import sha256
from io import BytesIO
import json
import re
from zipfile import BadZipFile, ZipFile, ZipInfo

from iconpress.domain.verification import Preferences
from iconpress.policy.engine import evaluate
from iconpress.services import itch
from iconpress.services.raster import RasterError, decode_image

MAX_PACK = 10_000_000
MAX_CATALOG = 950_000
MAX_LISTINGS = 1000
NOTICE = ("I dedicate any copyright and related rights I hold in this artwork under CC0 1.0 Universal. "
          "You may copy, modify and share it, including commercially, without credit. "
          "Third-party rights may still apply.")
PUBLIC_USE = Preferences(intended_use="commercial")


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
    basis = "Creator-declared text-only generation with IconPress."
    if source["kind"] == "commons-remix":
        basis = (f"Modified Wikimedia Commons artwork. Source revision {source['revision']}: "
                 f"https://commons.wikimedia.org/w/index.php?oldid={source['revision']}\n"
                 f"Original media SHA-1: {source['media_sha1']}")
    return (f"IconPress Community artwork\n{NOTICE}\n{itch.CC0_URL}\n\n{basis}\n"
            f"artwork.png SHA-256: {receipt['image_sha256']}\n")


def zip_bytes(contents):
    output = BytesIO()
    with ZipFile(output, "w") as archive:
        for name in ("artwork.png", "LICENSE.txt", "provenance.json"):
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, contents[name])
    return output.getvalue()


def make_pack(result, source):
    with decode_image(result.data, result.mime_type) as image:
        image.info.clear()
        png = BytesIO()
        image.save(png, "PNG")
    receipt = parse_receipt({"version": 1, "license": itch.CC0_URL, "source": source,
                             "image_sha256": sha256(png.getbuffer()).hexdigest()})
    output = zip_bytes({"artwork.png": png.getvalue(), "LICENSE.txt": notice(receipt).encode("utf-8"),
                        "provenance.json": json.dumps(receipt, sort_keys=True).encode("utf-8")})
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


def read_pack(raw):
    """Verify exact contents without unpacking paths to disk."""
    if len(raw) > MAX_PACK:
        raise ValueError("The Community ZIP is larger than 10 MB.")
    limits = {"artwork.png": MAX_PACK, "LICENSE.txt": 4096, "provenance.json": 4096}
    try:
        with ZipFile(BytesIO(raw)) as archive:
            files = archive.infolist()
            if len(files) != len(limits) or {file.filename for file in files} != limits.keys():
                raise ValueError("Choose an IconPress Community ZIP containing one PNG and its notices.")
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
        if (sha256(contents["artwork.png"]).hexdigest() != receipt["image_sha256"]
                or contents["LICENSE.txt"] != notice(receipt).encode("utf-8")):
            raise ValueError("The image or license notice differs from the provenance record.")
        if (raw != zip_bytes(contents)
                or contents["provenance.json"] != json.dumps(receipt, sort_keys=True).encode("utf-8")):
            raise ValueError("Use the unmodified ZIP exported by IconPress.")
        check_png(contents["artwork.png"])
        with decode_image(contents["artwork.png"], "image/png"):
            pass
    except (BadZipFile, OSError, EOFError, RuntimeError, NotImplementedError, RecursionError, RasterError) as exc:
        raise ValueError("Could not read the IconPress Community ZIP.") from exc
    return receipt
