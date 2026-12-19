"""All DNS, sockets and HTTP responses are mocked; no network calls."""

from unittest.mock import MagicMock, patch
import socket

import pytest

from iconevolver.discovery.network import NetworkError, PinnedHTTPS, approved_url, canonical_media_url, fetch, public_address


@pytest.mark.parametrize("url,media", [
    ("https://127.0.0.1/w/api.php", False),
    ("http://commons.wikimedia.org/w/api.php", False),
    ("https://commons.wikimedia.org.evil.test/w/api.php", False),
    ("https://user@commons.wikimedia.org/w/api.php", False),
    ("https://commons.wikimedia.org:444/w/api.php", False),
    ("https://upload.wikimedia.org/wikipedia/commons/a/ab/file.svg", True),
    ("https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/file.png", True),
    ("https://upload.wikimedia.org/wikipedia/commons/a/ab/file.png?url=http://localhost", True),
    ("https://upload.wikimedia.org/wikipedia/commons/%2e%2e/file.png", True),
    ("https://upload.wikimedia.org/wikipedia/commons/a/ab/file.png#fragment", True),
    ("https://upload.wikimedia.org/wikipedia/commons/a/ab/file.png\n", True),
])
def test_url_refusals(url, media):
    with pytest.raises(NetworkError): approved_url(url, media)


def test_known_tracking_only():
    url = "https://upload.wikimedia.org/wikipedia/commons/a/ab/file.png"
    assert canonical_media_url(url + "?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original") == url
    with pytest.raises(NetworkError):
        canonical_media_url(url + "?utm_source=other&utm_campaign=imageinfo&utm_content=original")


@pytest.mark.parametrize("address", ["127.0.0.1", "10.0.0.1", "169.254.169.254", "::1", "fe80::1", "::ffff:127.0.0.1"])
def test_nonpublic_dns_rejected(address):
    with patch("socket.getaddrinfo", return_value=[(None, None, None, None, (address, 443))]):
        with pytest.raises(NetworkError, match="Non-public"):
            public_address("commons.wikimedia.org")


def test_mixed_dns_rejected():
    with patch("socket.getaddrinfo", return_value=[(None, None, None, None, ("1.1.1.1", 443)), (None, None, None, None, ("10.0.0.1", 443))]):
        with pytest.raises(NetworkError): public_address("commons.wikimedia.org")


def test_pinned_connection_keeps_tls_hostname():
    conn = PinnedHTTPS("commons.wikimedia.org", "1.1.1.1", 15)
    conn._context = MagicMock()
    with patch("socket.create_connection") as connect:
        conn.connect()
        connect.assert_called_once_with(("1.1.1.1", 443), 15)
        conn._context.wrap_socket.assert_called_once_with(connect.return_value, server_hostname="commons.wikimedia.org")


def response(status=200, headers=None, data=b"{}"):
    result = MagicMock()
    result.status = status
    result.getheader.side_effect = lambda key, default=None: (headers or {"Content-Type": "application/json"}).get(key, default)
    result.read1.side_effect = [data, b""]
    return result


@pytest.mark.parametrize("status,headers,data", [
    (302, {"Location": "http://127.0.0.1"}, b""),
    (429, {}, b""), (503, {}, b""),
    (200, {"Content-Type": "text/html"}, b"<html>"),
    (200, {"Content-Type": "application/json", "Content-Encoding": "gzip"}, b"data"),
    (200, {"Content-Type": "application/json", "Content-Length": "2000001"}, b"data"),
    (200, {"Content-Type": "application/json", "Content-Length": "nonsense"}, b"data"),
    (200, {"Content-Type": "application/json", "Content-Length": "30"}, b"{}"),
], ids=["redirect", "rate-limit", "server", "html", "encoding", "oversized", "bad-size", "truncated"])
def test_bad_http_fail_closed(status, headers, data):
    with patch("iconevolver.discovery.network.public_address", return_value="1.1.1.1"), patch("iconevolver.discovery.network.PinnedHTTPS") as conn:
        conn.return_value.getresponse.return_value = response(status, headers, data)
        with pytest.raises(NetworkError): fetch("https://commons.wikimedia.org/w/api.php?action=query")
        conn.return_value.request.assert_called_once()  # redirect never followed
        conn.return_value.close.assert_called_once()


def test_response_size_without_header():
    with patch("iconevolver.discovery.network.public_address", return_value="1.1.1.1"), patch("iconevolver.discovery.network.PinnedHTTPS") as conn, patch("iconevolver.discovery.network.MAX_METADATA", 1):
        conn.return_value.getresponse.return_value = response(data=b"{}")
        with pytest.raises(NetworkError, match="size limit"):
            fetch("https://commons.wikimedia.org/w/api.php")


def test_success_and_timeout():
    with patch("iconevolver.discovery.network.public_address", return_value="1.1.1.1"), patch("iconevolver.discovery.network.PinnedHTTPS") as conn:
        conn.return_value.getresponse.return_value = response()
        assert fetch("https://commons.wikimedia.org/w/api.php") == b"{}"
        conn.return_value.request.side_effect = TimeoutError("sensitive details")
        with pytest.raises(NetworkError, match="unavailable or timed out"):
            fetch("https://commons.wikimedia.org/w/api.php")


def test_deadline_rejected():
    with patch("iconevolver.discovery.network.public_address", return_value="1.1.1.1"), patch("iconevolver.discovery.network.time.monotonic", side_effect=[0, 16]):
        with pytest.raises(NetworkError): fetch("https://commons.wikimedia.org/w/api.php")


def test_openverse_headers_support_anonymous_json_search():
    with patch("iconevolver.discovery.network.public_address", return_value="1.1.1.1"), patch("iconevolver.discovery.network.PinnedHTTPS") as conn:
        conn.return_value.getresponse.return_value = response(data=b'{"results":[]}')
        assert fetch("https://api.openverse.org/v1/images/?q=cat&page_size=5") == b'{"results":[]}'
        headers = conn.return_value.request.call_args.kwargs["headers"]
        assert headers["User-Agent"].startswith("IconEvolver/")
        assert headers["Accept"] == "application/json"
        assert "Authorization" not in headers and "Cookie" not in headers


@pytest.mark.parametrize("status,headers,message", [
    (403, {"cf-mitigated": "challenge"}, "security challenge"),
    (403, {}, "access blocked"),
    (429, {"Retry-After": "45"}, "Wait 45 seconds"),
    (429, {"Retry-After": "sensitive remote text"}, "Wait before searching"),
])
def test_openverse_actionable_access_errors(status, headers, message):
    with patch("iconevolver.discovery.network.public_address", return_value="1.1.1.1"), patch("iconevolver.discovery.network.PinnedHTTPS") as conn:
        reply = response(status, headers)
        conn.return_value.getresponse.return_value = reply
        with pytest.raises(NetworkError, match=message):
            fetch("https://api.openverse.org/v1/images/?q=cat")
        reply.read1.assert_not_called()
        conn.return_value.request.assert_called_once()


@pytest.mark.parametrize("media,host,path,kind", [
    (False, "commons.wikimedia.org", "/w/api.php?pageids=123", "application/json"),
    (True, "upload.wikimedia.org", "/wikipedia/commons/a/ab/Example.png", "image/png"),
])
def test_individual_file_request_headers(media, host, path, kind):
    from iconevolver.version import VERSION
    with patch("iconevolver.discovery.network.public_address", return_value="1.1.1.1"), patch("iconevolver.discovery.network.PinnedHTTPS") as conn:
        conn.return_value.getresponse.return_value = response(headers={"Content-Type": kind})
        fetch("https://" + host + path, media=media)
        headers = conn.return_value.request.call_args.kwargs["headers"]
        assert headers["User-Agent"].startswith("IconEvolver/" + VERSION)
        assert kind in headers["Accept"]
        assert "Authorization" not in headers and "Cookie" not in headers


def test_view_only_uses_fixed_thumbnail_paths(monkeypatch):
    from iconevolver.discovery import network
    seen = []
    monkeypatch.setattr(network, "_read", lambda url, media, maximum: seen.append((url.geturl(), media, maximum)))
    network.fetch_thumbnail("https://upload.wikimedia.org/wikipedia/commons/a/ab/Test.jpg", None)
    key = "12345678-1234-4234-8234-123456789abc"
    network.fetch_thumbnail("https://evil.invalid/image.png", key)
    assert seen == [
        ("https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Test.jpg/500px-Test.jpg", True, 2_000_000),
        (f"https://api.openverse.org/v1/images/{key}/thumb/", True, 2_000_000)]
    for bad in ("https://evil.invalid", "https://upload.wikimedia.org/wikipedia/commons/a/ab/a%2fb.png"):
        with pytest.raises(NetworkError):
            network.fetch_thumbnail(bad, "https://evil.invalid")
    assert len(seen) == 2


def test_commons_busy_is_distinct_from_bad_metadata():
    from iconevolver.discovery.commons_search import CommonsSearch
    from iconevolver.discovery.openverse import DiscoveryError
    client = CommonsSearch(lambda _: b'{"error":{"code":"cirrussearch-too-busy-error","info":"private"}}')
    with pytest.raises(DiscoveryError, match="Wikimedia Commons is busy") as exc:
        client.search("panda", ())
    assert "private" not in str(exc.value)


def test_commons_busy_uses_filename_index_once():
    from iconevolver.discovery.commons_search import CommonsSearch
    transport = MagicMock(side_effect=[b'{"error":{"code":"cirrussearch-too-busy-error"}}', b'{"batchcomplete":true}'])
    found = CommonsSearch(transport).search("red panda", ())
    assert found.filename_only and not found.assets
    assert transport.call_count == 2
    assert "gsrlimit=20" in transport.call_args_list[0].args[0]
    second = transport.call_args_list[1].args[0]
    assert "gaiprefix=Red+panda" in second and "generator=allimages" in second and "gsr" not in second


@pytest.mark.parametrize("content,shown", [("text/html; private=secret", "text/html"),
                                           ("secret/value", "unknown type"), ("", "no Content-Type")])
def test_openverse_unexpected_format(content, shown):
    with patch("iconevolver.discovery.network.public_address", return_value="1.1.1.1"), patch(
            "iconevolver.discovery.network.PinnedHTTPS") as conn:
        reply = response(200, {"Content-Type": content}, b"secret")
        conn.return_value.getresponse.return_value = reply
        with pytest.raises(NetworkError) as err:
            fetch("https://api.openverse.org/v1/images/?q=secret&format=json")
        assert f"Openverse HTTP 200 returned {shown}. Expected application/json" in str(err.value)
        assert "secret" not in str(err.value)
        reply.read1.assert_not_called()
