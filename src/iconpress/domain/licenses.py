"""Exact Creative Commons URI normalization; no eligibility inference."""

import re
from urllib.parse import urlsplit


def license_uri(value: object) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        url = urlsplit(value.strip())
        if (url.scheme not in {"http", "https"}
                or url.netloc.lower() not in {"creativecommons.org", "www.creativecommons.org"}
                or url.query or url.fragment):
            return None
        path = re.sub(r"/(legalcode|deed(?:\.[a-zA-Z_-]+)?)$", "", url.path.rstrip("/"))
        if not re.fullmatch(
            r"/(?:licenses/(?:by|by-sa|by-nc|by-nd|by-nc-sa|by-nc-nd)/[1-4]\.0"
            r"|publicdomain/(?:zero|mark)/1\.0)", path
        ):
            return None
        return f"https://creativecommons.org{path}/"
    except ValueError:
        return None
