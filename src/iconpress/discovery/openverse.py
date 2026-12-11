"""Bounded metadata-only Openverse client, injectable for offline testing."""

from datetime import datetime, timezone
from dataclasses import replace
import json
import socket
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from iconpress.discovery.normalize import normalize
from iconpress.domain.assets import SearchResults

ENDPOINT = "https://api.openverse.org/v1/images/"
MAX_BYTES = 2_000_000


class DiscoveryError(Exception):
    """An actionable, sanitized search failure."""


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise DiscoveryError("Openverse redirected the request; redirect refused.")


def fetch(url: str, timeout: float) -> bytes:
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.netloc != "api.openverse.org"
            or parsed.path != "/v1/images/" or parsed.fragment):
        raise DiscoveryError("Only the approved Openverse search endpoint is allowed.")
    # No external metadata URL is ever passed here. Disable ambient proxies and
    # redirects so this adapter only contacts the fixed HTTPS API endpoint.
    request = Request(url, headers={
        "User-Agent": "IconPress/0.1 (metadata discovery)",
        "Accept": "application/json",
    })
    try:
        with build_opener(ProxyHandler({}), NoRedirects()).open(request, timeout=timeout) as response:
            if response.headers.get_content_type() != "application/json":
                raise DiscoveryError("Openverse returned a non-JSON response.")
            data = response.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise DiscoveryError("Openverse response exceeded the size limit.")
            return data
    except HTTPError as exc:
        if exc.code == 429:
            raise DiscoveryError("Openverse rate limit reached; try again later.") from None
        raise DiscoveryError(f"Openverse HTTP {exc.code}; try again later.") from None
    except (TimeoutError, socket.timeout):
        raise DiscoveryError("Openverse timed out; retry the search.") from None
    except (URLError, OSError):
        raise DiscoveryError("Cannot reach Openverse; check your connection and retry.") from None


class OpenverseClient:
    def __init__(self, transport=fetch):
        self.transport = transport

    def search(self, query: str, limit: int = 20) -> SearchResults:
        if not isinstance(query, str) or not 1 <= len(query.strip()) <= 200:
            raise ValueError("Search must contain 1 to 200 characters.")
        if any(ord(char) < 32 for char in query):
            raise ValueError("Search cannot contain control characters.")
        if type(limit) is not int or not 1 <= limit <= 20:
            raise ValueError("Result limit must be between 1 and 20.")
        query = query.strip()
        url = ENDPOINT + "?" + urlencode({"q": query, "page_size": limit, "page": 1})
        try:
            raw = self.transport(url, 15.0)
            if len(raw) > MAX_BYTES:
                raise DiscoveryError("Openverse response exceeded the size limit.")
            payload = json.loads(raw)
        except (ValueError, UnicodeError, RecursionError):
            raise DiscoveryError("Openverse returned invalid JSON.") from None
        except (TimeoutError, socket.timeout):
            raise DiscoveryError("Openverse timed out; retry the search.") from None
        if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
            raise DiscoveryError("Openverse response is missing its results list.")
        records = payload["results"]
        if len(records) > limit or any(not isinstance(record, dict) for record in records):
            raise DiscoveryError("Openverse returned an invalid results list.")
        assets, seen = [], {}
        duplicates = 0
        for record in records:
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
