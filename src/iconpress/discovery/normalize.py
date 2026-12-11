"""Normalize exact claims without inferring licenses or verified identity."""

import re
from urllib.parse import unquote, urlsplit

from iconpress.domain.assets import Asset


def text(value: object) -> str | None:
    return value.strip() or None if isinstance(value, str) else None


def license_uri(value: object) -> str | None:
    """Recognize canonical CC URI variants, retaining every exact version."""
    value = text(value)
    if not value:
        return None
    try:
        url = urlsplit(value)
        if (url.scheme not in {"http", "https"}
                or url.netloc.lower() not in {"creativecommons.org", "www.creativecommons.org"}
                or url.query or url.fragment):
            return None
        path = url.path.rstrip("/")
        path = re.sub(r"/(legalcode|deed(?:\.[a-zA-Z_-]+)?)$", "", path)
        if not re.fullmatch(
            r"/(?:licenses/(?:by|by-sa|by-nc|by-nd|by-nc-sa|by-nc-nd)/[1-4]\.0"
            r"|publicdomain/(?:zero|mark)/1\.0)", path
        ):
            return None
        return f"https://creativecommons.org{path}/"
    except ValueError:
        return None


def source_identity(page: str | None) -> str | None:
    """Discovery identity only. M2 must corroborate exact revision and bytes."""
    if not page:
        return None
    try:
        url = urlsplit(page)
        if url.scheme not in {"http", "https"} or url.username or url.password:
            return None
        if url.netloc.lower() == "commons.wikimedia.org":
            title = unquote(url.path.removeprefix("/wiki/"))
            if url.path.startswith("/wiki/") and title.startswith("File:"):
                title = title.replace("_", " ")
                if title[5:].strip():
                    return f"commons:{title}"
        if url.netloc.lower() in {"www.flickr.com", "flickr.com"}:
            match = re.fullmatch(r"/photos/[^/]+/(\d+)/?", url.path)
            if match:
                return f"flickr:{match[1]}"
    except ValueError:
        pass
    return None


def normalize(record: dict) -> Asset:
    page = text(record.get("foreign_landing_url"))
    declared = text(record.get("license_url"))
    normalized = license_uri(declared)
    code, version = text(record.get("license")), text(record.get("license_version"))
    warnings = []
    if not declared:
        warnings.append("LICENSE_MISSING")
    elif not normalized:
        warnings.append("LICENSE_UNRECOGNIZED")
    if code and version and normalized:
        family = f"publicdomain/{'zero' if code == 'cc0' else 'mark'}/{version}" if code in {"cc0", "pdm"} else f"licenses/{code}/{version}"
        if normalized != f"https://creativecommons.org/{family}/":
            warnings.append("LICENSE_CONFLICT")
    identity = source_identity(page)
    if identity is None:
        warnings.append("SOURCE_IDENTITY_UNKNOWN")
    restrictions = tuple(
        marker for marker in ("nc", "nd") if code and marker in code.split("-")
    )
    def dimension(name: str) -> int | None:
        value = record.get(name)
        return value if type(value) is int and value > 0 else None
    return Asset(
        text(record.get("id")), identity, page, text(record.get("url")),
        text(record.get("thumbnail")), text(record.get("provider")),
        text(record.get("source")), text(record.get("title")),
        text(record.get("creator")), declared, normalized, code, version,
        dimension("width"), dimension("height"), text(record.get("attribution")),
        text(record.get("indexed_on")), restrictions, tuple(warnings),
    )
