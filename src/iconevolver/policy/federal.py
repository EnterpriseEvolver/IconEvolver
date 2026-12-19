"""Narrow US federal work evidence rules for exact Commons file revisions."""

import json
import re
from urllib.parse import urlsplit

from iconevolver.domain.licenses import license_uri

STATUTE = "https://www.law.cornell.edu/uscode/text/17/105"
MARK = "https://creativecommons.org/publicdomain/mark/1.0/"
AGENCIES = {
    "NASA": ("nasa.gov", "National Aeronautics and Space Administration", "PD-USGov-NASA"),
    "NOAA": ("noaa.gov", "National Oceanic and Atmospheric Administration", "PD-USGov-DOC-NOAA"),
    "USGS": ("usgs.gov", "United States Geological Survey", "PD-USGov-Interior-USGS"),
    "FAA": ("faa.gov", "Federal Aviation Administration", "PD-USGov-FAA"),
}


def agency_for(page, creator):
    """Require corroborating file-level fields. Never follow agency links."""
    try:
        meta = page["imageinfo"][0]["extmetadata"]

        def field(key):
            return meta.get(key, {}).get("value", "").strip()
        if (field("License").lower() != "pd" or field("LicenseShortName") != "Public domain"
                or field("UsageTerms") != "Public domain" or field("Copyrighted").lower() != "false"
                or field("AttributionRequired").lower() != "false"
                or any(field(k) for k in ("Restrictions", "Permission", "CopyrightNotice"))
                or (field("LicenseUrl") and license_uri(field("LicenseUrl")) != MARK)):
            return None
        text = page["revisions"][0]["slots"]["main"]["content"]
        if (len(text) > 120_000 or re.search(
                r"(?i)<!--|<nowiki|<pre\b|<syntaxhighlight|<includeonly|<noinclude|"
                r"\{\{\s*(?:cc[-_ ]|cc0|gfdl|self\b|copyright|multi.license|permission|delete|disputed|copyvio)|"
                r"\b(?:contractor|copyrighted|third[- ]party|noncommercial|all rights reserved|"
                r"trademark|logo|insignia|emblem|seal|personality rights|JPL|Caltech|ESA)\b|©", text)):
            return None
        if (re.search(r"(?im)^\|\s*permission\s*=[ \t]*\S", text)
                or re.search(r"(?i)\{\{\s*(?:cc\b|licensed|permission|attribution|OTRS|restricted|fair use)", text)
                or re.search(r"(?i)copyright|contractor|third[- ]party|licensed|JPL|Caltech", field("Credit"))):
            return None
        templates = re.findall(r"(?i)\{\{\s*(pd[-_ ][^{}|]+)", text)
        if len(templates) != 1:
            return None
        match = re.search(r"(?im)^==\s*(?:\{\{int:license-header\}\}|licensing)\s*==\s*"
                          r"\{\{(PD-USGov(?:-[A-Z]+)*)\}\}\s*$", text)
        if not match:
            return None
        sources = re.findall(r"(?im)^\|\s*source\s*=\s*(.*)$", text)
        authors = re.findall(r"(?im)^\|\s*author\s*=\s*(.*)$", text)
        if len(sources) != 1 or len(authors) != 1:
            return None
        links = re.findall(r'https?://[^\s\]<>"]+', sources[0])
        if not links:
            return None
        for agency, (domain, full, template) in AGENCIES.items():
            if creator not in (agency, full) or match[1].lower() not in (template.lower(), "pd-usgov"):
                continue
            names = {agency, full, f"[[{full}]]", f"[[{agency}]]"}
            if agency == "NASA":
                names.add("{{Q|Q23548}}")
            if authors[0].strip() not in names or field("Attribution") not in ("", agency, full):
                continue
            url = urlsplit(links[0])
            if url.scheme != "https" or "@" in url.netloc or ":" in url.netloc or not url.hostname:
                continue
            if url.hostname != domain and not url.hostname.endswith("." + domain):
                continue
            if any(not link.startswith("https://web.archive.org/web/") for link in links[1:]):
                continue
            if not re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z]+", url.hostname):
                continue
            if links[0] not in field("Credit") or len(url.path) <= 1:
                continue
            return agency
    except (KeyError, ValueError, IndexError, TypeError, AttributeError):
        pass
    return None


def verified_agency(asset, evidence):
    if (not evidence or evidence.license_uri != STATUTE
            or asset.license_code not in (None, "pdm") or asset.license_version not in (None, "1.0")
            or (asset.declared_license_uri and license_uri(asset.declared_license_uri) != MARK)):
        return None
    try:
        page = json.loads(evidence.snapshot)["query"]["pages"][0]
        if (page["pageid"] == evidence.page_id and page["revisions"][0]["revid"] == evidence.revision
                and page["imageinfo"][0]["sha1"] == evidence.media_sha1):
            return agency_for(page, evidence.creator)
    except (KeyError, IndexError, ValueError, TypeError, RecursionError):
        pass
    return None
