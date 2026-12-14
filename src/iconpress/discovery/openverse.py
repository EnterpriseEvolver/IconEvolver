"""Bounded metadata-only Openverse client, injectable for offline testing."""

from datetime import datetime, timezone
from dataclasses import replace
import json
import socket
from urllib.parse import urlencode, urlsplit
from uuid import UUID

from iconpress.discovery.commons import unique_pairs
from iconpress.discovery.network import NetworkError, fetch as bounded_fetch

from iconpress.discovery.normalize import normalize
from iconpress.domain.assets import SearchResults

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
        return bounded_fetch(url)
    except NetworkError as exc:
        raise DiscoveryError(str(exc)) from None


def search_url(query, limit, source, licenses):
    """Build the same validated public request for discovery and manual retry."""
    if not isinstance(query, str) or not 1 <= len(query.strip()) <= 200:
        raise ValueError("Search must contain 1 to 200 characters.")
    if any(ord(char) < 32 for char in query):
        raise ValueError("Search cannot contain control characters.")
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("Result limit must be between 1 and 20.")
    if source not in {None, "wikimedia"}:
        raise ValueError("The optional source filter must be wikimedia.")
    query = query.strip()
    params = {"q": query, "page_size": limit, "page": 1}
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

    def search(self, query: str, limit: int = 20, *, source: str | None = None, licenses=()) -> SearchResults:
        url = search_url(query, limit, source, licenses)
        query = query.strip()
        try:
            raw = self.transport(url, 15.0)
        except (TimeoutError, socket.timeout):
            raise DiscoveryError("Openverse timed out; retry the search.") from None
        return parse_results(raw, query, limit)


def parse_results(raw: bytes, query: str, limit: int, *, browser=False) -> SearchResults:
    """Apply identical response bounds and normalization to API and browser data."""
    if len(raw) > MAX_BYTES:
        raise DiscoveryError("Openverse response exceeded the size limit.")
    try:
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
            if not isinstance(identifier, str) or str(UUID(identifier)) != identifier.lower():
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
    return SearchResults(query, tuple(assets), len(records), duplicates,
                         datetime.now(timezone.utc).isoformat())
