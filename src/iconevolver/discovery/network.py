"""Small HTTPS transport: fixed endpoints, public pinned DNS, no redirects/proxy."""

import http.client
import ipaddress
import re
from uuid import UUID
import socket
import ssl
import time
from urllib.parse import parse_qsl, unquote, urlsplit

from iconevolver.version import VERSION

MAX_METADATA = 2_000_000
MAX_MEDIA = 10_000_000
USER_AGENT = f"IconEvolver/{VERSION} (license metadata research; https://EnterpriseEvolver.ai/iconevolver)"


class NetworkError(Exception):
    """Sanitized network/validation failure; never include response bodies."""


def approved_url(url: str, media: bool = False):
    try:
        parsed = urlsplit(url)
        if parsed.scheme != "https" or parsed.fragment or parsed.username or parsed.password:
            raise ValueError
        if media:
            path = unquote(parsed.path)
            tracking = parse_qsl(parsed.query, keep_blank_values=True)
            known_tracking = {"utm_source": "commons.wikimedia.org", "utm_campaign": "imageinfo", "utm_content": "original"}
            if (parsed.netloc != "upload.wikimedia.org"
                    or (tracking and (len(tracking) != 3 or dict(tracking) != known_tracking))
                    or (parsed.query and not tracking)
                    or not path.startswith("/wikipedia/commons/")
                    or "\\" in path or any(ord(char) < 32 for char in path)
                    or "/thumb/" in path or any(part in {".", ".."} for part in path.split("/"))
                    or not path.lower().endswith((".png", ".jpg", ".jpeg"))):
                raise ValueError
        elif (parsed.netloc, parsed.path) not in {
            ("commons.wikimedia.org", "/w/api.php"),
            ("api.openverse.org", "/v1/images/"),
        }:
            raise ValueError
        if any(ord(char) < 33 or ord(char) > 126 for char in url) or "\\" in url:
            raise ValueError
        return parsed
    except (TypeError, ValueError):
        raise NetworkError("URL is not an approved HTTPS endpoint.") from None


def canonical_media_url(url: str) -> str:
    """Discard only the source API's exact, known original-file tracking tuple."""
    return approved_url(url, media=True)._replace(query="").geturl()


def public_address(host: str) -> str:
    addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(item[4][0]).is_global for item in addresses):
        raise NetworkError("Non-public network destination refused.")
    return addresses[0][4][0]


class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host: str, address: str, timeout: float):
        super().__init__(host, timeout=timeout, context=ssl.create_default_context())
        self.address = address

    def connect(self):
        # Connect to the checked address, preserving the original TLS hostname.
        raw = socket.create_connection((self.address, 443), self.timeout)
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except Exception:
            raw.close()
            raise


def fetch(url: str, *, media: bool = False) -> bytes:
    return _read(approved_url(url, media), media, MAX_MEDIA if media else MAX_METADATA)


def fetch_thumbnail(media_url, discovery_id):
    """Build a display-only derivative URL. Never follow a catalog thumbnail link."""
    try:
        source = approved_url(media_url or "", media=True)
        match = re.fullmatch(r"/wikipedia/commons/([0-9a-f]/[0-9a-f]{2})/([^/]+)", source.path)
        if not match or any(c in unquote(match[2]) for c in "/?#%"):
            raise NetworkError("Unsupported Commons file path.")
        folder, name = match.groups()
        path = f"/wikipedia/commons/thumb/{folder}/{name}/500px-{name}"
        parsed = source._replace(path=path, query="")
    except NetworkError:
        try:
            identifier = UUID(discovery_id or "")
        except (ValueError, TypeError, AttributeError):
            raise NetworkError("No supported preview source.") from None
        parsed = urlsplit(f"https://api.openverse.org/v1/images/{identifier}/thumb/")
    return _read(parsed, True, MAX_METADATA)


def fetch_cc_terms(uri):
    """Only published CC 4.0 and CC0 legal texts, never a user-supplied request target."""
    if not re.fullmatch(r"https://creativecommons\.org/(?:publicdomain/zero/1\.0|"
                        r"licenses/(?:by|by-sa|by-nc|by-nd|by-nc-sa|by-nc-nd)/4\.0)/", uri):
        raise NetworkError("Use an official Creative Commons 4.0 or CC0 1.0 link.")
    return _read(urlsplit(uri + "legalcode.txt"), False, 48000, plain=True)


def _read(parsed, media, maximum, *, plain=False):
    connection = None
    try:
        deadline = time.monotonic() + 15
        address = public_address(parsed.hostname)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError
        connection = PinnedHTTPS(parsed.hostname, address, remaining)
        # Openverse negotiates the thumbnail endpoint before serving the raster.
        # Keep the response type check strict even when the endpoint requires */*.
        accept = "text/plain" if plain else "image/png,image/jpeg" if media else "application/json"
        if media and parsed.hostname == "api.openverse.org":
            accept = "*/*"
        connection.request("GET", parsed.path + ("?" + parsed.query if parsed.query else ""), headers={
            "User-Agent": USER_AGENT,
            "Accept": accept,
            "Accept-Encoding": "identity",
        })
        response = connection.getresponse()
        if 300 <= response.status < 400:
            raise NetworkError("Source redirect refused; exact identity must be reviewed.")
        if parsed.hostname == "api.openverse.org":
            if response.status == 403:
                if response.getheader("cf-mitigated", "") == "challenge":
                    raise NetworkError("Openverse HTTP 403: security challenge. Open in browser, copy the results page, then import from the clipboard.")
                raise NetworkError("Openverse HTTP 403: access blocked. Check for a browser challenge or retry later.")
            if response.status == 429:
                wait = response.getheader("Retry-After", "")
                delay = f"Wait {int(wait)} seconds before searching again." if wait.isascii() and wait.isdecimal() and len(wait) <= 6 else "Wait before searching again."
                raise NetworkError("Openverse HTTP 429: request limit reached. " + delay)
        if response.status != 200:
            raise NetworkError(f"Source HTTP {response.status}; retry later.")
        content_type = response.getheader("Content-Type", "").split(";", 1)[0].strip().lower()
        if plain and content_type != "text/plain":
            raise NetworkError("Creative Commons did not return plain license text.")
        if not plain and content_type not in ({"image/png", "image/jpeg"} if media else {"application/json"}):
            # Do not echo arbitrary response headers, parameters or page contents.
            known = {"text/html", "text/plain", "application/xml", "application/json",
                     "application/octet-stream", "image/webp", "image/gif", "image/svg+xml",
                     "image/jpeg", "image/png"}
            actual = content_type if content_type in known else ("unknown type" if content_type else "no Content-Type")
            expected = "image/png or image/jpeg" if media else "application/json"
            name = "Openverse" if parsed.hostname == "api.openverse.org" else "Wikimedia"
            reason = f"{name} HTTP 200 returned {actual}. Expected {expected}."
            if content_type == "text/html" and not media:
                reason += " Received a web page instead of search data."
            raise NetworkError(reason)
        if response.getheader("Content-Encoding", "identity") != "identity":
            raise NetworkError("Compressed HTTP responses are not accepted.")
        size = response.getheader("Content-Length")
        if size is not None and (not size.isdecimal() or int(size) > maximum):
            raise NetworkError("Source response exceeded the size limit.")
        data = bytearray()
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError
            if connection.sock:
                connection.sock.settimeout(remaining)
            chunk = response.read1(min(65536, maximum + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
            if len(data) > maximum:
                raise NetworkError("Source response exceeded the size limit.")
        if size is not None and len(data) != int(size):
            raise NetworkError("Source response was truncated.")
        return bytes(data)
    except (OSError, http.client.HTTPException, ValueError):
        raise NetworkError("Source unavailable or timed out; retry later.") from None
    finally:
        if connection:
            connection.close()
