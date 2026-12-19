"""Bounded metadata-only Openverse client, injectable for offline testing."""

from datetime import datetime, timezone
from dataclasses import replace
import json
import re
import socket
from urllib.parse import parse_qs, urlencode, urlsplit

from iconevolver.discovery.commons import unique_pairs
from iconevolver.discovery.network import NetworkError, fetch as bounded_fetch

from iconevolver.discovery.normalize import normalize
from iconevolver.domain.assets import SearchResults

ENDPOINT = "https://api.openverse.org/v1/images/"
MAX_BYTES = 2_000_000


class DiscoveryError(Exception):
    """An actionable, sanitized search failure."""


def fetch(url: str, timeout: float) -> bytes:
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.netloc != "api.openverse.org"
            or parsed.path != "/v1/images/" or parsed.fragment):
        raise DiscoveryError("Only the approved Openverse search endpoint is allowed.")
    try:
        # The browsable API can return HTML even for Accept: application/json.
        # Keep the original URL for the human-readable browser recovery flow.
        separator = "&" if parsed.query else "?"
        return bounded_fetch(url + separator + "format=json")
    except NetworkError as exc:
        raise DiscoveryError(str(exc)) from None


def search_url(query, limit, source, licenses, page=1):
    """Build the same validated public request for discovery and manual retry."""
    if not isinstance(query, str) or not 1 <= len(query.strip()) <= 200:
        raise ValueError("Search must contain 1 to 200 characters.")
    if any(ord(char) < 32 for char in query):
        raise ValueError("Search cannot contain control characters.")
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("Result limit must be between 1 and 20.")
    if type(page) is not int or page < 1:
        raise ValueError("Invalid page.")
    if source not in {None, "wikimedia"}:
        raise ValueError("The optional source filter must be wikimedia.")
    query = query.strip()
    params = {"q": query, "page_size": limit, "page": page}
    if source:
        params["source"] = source
    if licenses:
        if licenses not in (("cc0",), ("cc0", "by"), ("cc0", "by", "by-sa")):
            raise ValueError("Invalid editing license filter.")
        params["license"] = ",".join(licenses)
        params["extension"] = "jpg,jpeg,png"
    return ENDPOINT + "?" + urlencode(params)


class OpenverseClient:
    def __init__(self, transport=fetch):
        self.transport = transport

    def search(self, query: str, limit: int = 20, *, source: str | None = None, licenses=(), page=1) -> SearchResults:
        url = search_url(query, limit, source, licenses, page)
        query = query.strip()
        try:
            raw = self.transport(url, 15.0)
        except (TimeoutError, socket.timeout):
            raise DiscoveryError("Openverse timed out; retry the search.") from None
        return parse_results(raw, query, limit, page=page)


def browser_response(text: str, expected_url: str) -> bytes:
    """Accept raw JSON or the text copied from the Openverse Image List page."""
    if not isinstance(text, str) or not text.strip():
        raise DiscoveryError("Copy the Openverse results page first (Ctrl+A, Ctrl+C).")
    if len(text) > MAX_BYTES or len(text.encode("utf-8")) > MAX_BYTES:
        raise DiscoveryError("The copied response exceeds 2 MB. Try a smaller search.")
    text = text.strip().lstrip("\ufeff").lstrip()
    # Browser JSON viewers may include their toolbar label in Select All.
    text = re.sub(r"^Pretty[- ]print\s+(?=\{)", "", text, flags=re.I)
    if text.startswith("{"):
        return text.encode("utf-8")

    # Select All in the browsable API includes the navigation and HTTP metadata.
    # Treat the printed request as text only, never as a URL to fetch.
    start = text.find("{")
    if start < 0 or start > 8192:
        raise DiscoveryError("No JSON found. Copy the results page after the browser challenge, not the address.")
    header = " ".join(text[:start].split())
    request = re.search(r"\bGET\s+(/v1/images/\?\S+)\s+HTTP(?:/\d\.\d)?\s+200\s+OK\b", header)
    if not request or not re.search(r"\bContent-Type:\s*application/json\b", header, re.I):
        raise DiscoveryError("Expected an Openverse Image List response. Copy the full page or just the JSON.")
    actual = urlsplit(request[1])
    expected = urlsplit(expected_url)
    if actual.fragment or parse_qs(actual.query, keep_blank_values=True, max_num_fields=20) != parse_qs(expected.query):
        raise DiscoveryError("This page belongs to a different search. Click Open in browser and copy the new page.")
    return text[start:].encode("utf-8")


def parse_results(raw: bytes, query: str, limit: int, *, browser=False, page=1) -> SearchResults:
    """Apply identical response bounds and normalization to API and browser data."""
    if len(raw) > MAX_BYTES:
        raise DiscoveryError("Openverse response exceeded the size limit.")
    try:
        if browser:
            # Decode exactly one object. A plain-text footer may follow on its own
            # line, but never silently discard another JSON object or array.
            body = raw.decode("utf-8")
            payload, end = json.JSONDecoder(object_pairs_hook=unique_pairs).raw_decode(body)
            footer = body[end:]
            if footer.strip() and (len(footer) > 8192 or not re.fullmatch(
                    r"[ \t]*[\r\n]+[^{}\[\]<>]*", footer)):
                raise DiscoveryError("Copy only one complete Openverse results page.")
        else:
            payload = json.loads(raw, object_pairs_hook=unique_pairs)
    except (ValueError, RecursionError):
        raise DiscoveryError("Openverse returned invalid JSON.") from None
    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        raise DiscoveryError("Openverse response is missing its results list.")
    records = payload["results"]
    if len(records) > limit or any(not isinstance(record, dict) for record in records):
        raise DiscoveryError("Openverse returned an invalid results list.")
    assets, seen = [], {}
    duplicates = 0
    for record in records:
        if browser:
            identifier = record.get("id")
            if not isinstance(identifier, str) or not re.fullmatch(
                    r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", identifier, re.I):
                raise DiscoveryError("Invalid Openverse image ID.")
            for value in record.values():
                if isinstance(value, str):
                    value.encode("utf-8")  # Reject unpaired JSON surrogates before rendering.
        asset = normalize(record)
        identity = asset.canonical_source_id
        if identity is not None and identity in seen:
            # Never silently discard different licensing claims for one file.
            old = seen[identity]
            if old == asset:
                duplicates += 1
                continue
            if (old.declared_license_uri, old.license_code, old.license_version) == (asset.declared_license_uri, asset.license_code, asset.license_version):
                duplicates += 1
                continue
            # One source file, conflicting index records: retain both claims
            # visibly and force later policy to review them.
            assets = [replace(item, warnings=tuple(dict.fromkeys((*item.warnings, "LICENSE_CONFLICT"))))
                      if item.canonical_source_id == identity else item for item in assets]
            asset = replace(asset, warnings=tuple(dict.fromkeys((*asset.warnings, "LICENSE_CONFLICT"))))
        assets.append(asset)
        if identity is not None:
            seen[identity] = asset
    pages = payload.get("page_count")
    total = payload.get("result_count")
    if payload.get("page", page) != page:
        raise DiscoveryError("Openverse returned a different page. Retry the search.")
    more = page < pages if type(pages) is int and pages >= 0 else len(records) == limit
    return SearchResults(query, tuple(assets), len(records), duplicates,
                         datetime.now(timezone.utc).isoformat(),
                         continuation=page + 1 if records and more else None,
                         catalog_total=total if type(total) is int and 0 <= total <= 10**9 else None)
