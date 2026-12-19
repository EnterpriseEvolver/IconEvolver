"""All records are synthetic. No HTTP, artwork or model calls in these tests."""

import json
from unittest.mock import MagicMock, patch

import pytest

from iconevolver.__main__ import main
from iconevolver.discovery.normalize import license_uri, normalize, source_identity
from iconevolver.discovery.openverse import DiscoveryError, MAX_BYTES, OpenverseClient, fetch
from iconevolver.discovery.network import NetworkError


@pytest.fixture
def record():
    return {"id": "synthetic-1", "title": "Synthetic square", "creator": "Test creator",
            "foreign_landing_url": "https://commons.wikimedia.org/wiki/File:Test_square.png",
            "license_url": "https://creativecommons.org/licenses/by/4.0/",
            "license": "by", "license_version": "4.0", "width": 100, "height": 100}


def client(records):
    return OpenverseClient(lambda url, timeout: json.dumps({"results": records}).encode())


def test_search_and_bounds(record):
    transport = MagicMock(return_value=json.dumps({"results": [record]}).encode())
    result = OpenverseClient(transport).search(" blue & square ", 1)
    assert result.assets[0].creator == "Test creator"
    assert result.returned_count == 1
    assert result.retrieved_at_utc.endswith("+00:00")
    url, timeout = transport.call_args.args
    assert url == "https://api.openverse.org/v1/images/?q=blue+%26+square&page_size=1&page=1"
    assert timeout == 15


def test_empty():
    assert client([]).search("square").assets == ()


@pytest.mark.parametrize("query,limit", [("", 1), ("x" * 201, 1), ("a\n", 1), ("x", 0), ("x", 21), ("x", True)])
def test_invalid_inputs(query, limit):
    transport = MagicMock()
    with pytest.raises(ValueError):
        OpenverseClient(transport).search(query, limit)
    transport.assert_not_called()


@pytest.mark.parametrize("raw", [b"<html>", b"[]", b"{}", b'{"results":null}', b'{"results":[1]}', b"x" * (MAX_BYTES + 1)], ids=["html", "array", "missing", "null", "bad-record", "oversized"])
def test_bad_responses(raw):
    with pytest.raises(DiscoveryError):
        OpenverseClient(lambda *args: raw).search("square")


def test_excess_results(record):
    with pytest.raises(DiscoveryError):
        client([record, record]).search("square", 1)


def test_missing_fields_not_fabricated():
    asset = normalize({})
    assert asset.creator is None and asset.width is None
    assert asset.discovery_id is None and asset.canonical_source_id is None
    assert "LICENSE_MISSING" in asset.warnings
    assert len(client([{}, {}]).search("square").assets) == 2


@pytest.mark.parametrize("suffix", ["/", "", "/legalcode", "/deed.en"])
def test_license_variants(suffix):
    assert license_uri("http://www.creativecommons.org/licenses/by/4.0" + suffix) == "https://creativecommons.org/licenses/by/4.0/"


@pytest.mark.parametrize("uri", ["https://creativecommons.org.evil.test/licenses/by/4.0/", "https://creativecommons.org/licenses/by/4.0/?x=1", "https://creativecommons.org/licenses/by/4.1/", "by", "https://creativecommons.org/licenses/by/4.0/ + cc0", None])
def test_unknown_licenses(uri):
    assert license_uri(uri) is None


def test_versions_and_restrictions_preserved(record):
    record.update(license="by-nc-nd", license_version="2.0", license_url="https://creativecommons.org/licenses/by-nc-nd/2.0/")
    asset = normalize(record)
    assert asset.normalized_license_uri.endswith("/by-nc-nd/2.0/")
    assert asset.restrictions == ("nc", "nd")
    assert not hasattr(asset, "eligible")


def test_license_conflict(record):
    record["license_version"] = "3.0"
    assert "LICENSE_CONFLICT" in normalize(record).warnings


def test_dedupe_and_identity(record):
    second = {**record, "id": "synthetic-2", "foreign_landing_url": "http://commons.wikimedia.org/wiki/File:Test%20square.png"}
    result = client([record, second]).search("square")
    assert len(result.assets) == 1 and result.duplicates_removed == 1
    assert source_identity("https://flickr.com/photos/test/123/") == "flickr:123"
    assert source_identity("https://commons.wikimedia.org.evil.test/wiki/File:Test.png") is None
    assert source_identity("https://commons.wikimedia.org/wiki/File:") is None


def test_duplicate_conflicting_claims_remain_visible(record):
    second = {**record, "license_url": "https://creativecommons.org/licenses/by/3.0/", "license_version": "3.0"}
    result = client([record, second]).search("square")
    assert len(result.assets) == 2
    assert all("LICENSE_CONFLICT" in asset.warnings for asset in result.assets)


@pytest.mark.parametrize("message", ["Source unavailable or timed out", "Source HTTP 429", "Source HTTP 503", "Source redirect refused"])
def test_transport_errors(message):
    with patch("iconevolver.discovery.openverse.bounded_fetch", side_effect=NetworkError(message)):
        with pytest.raises(DiscoveryError, match=message):
            fetch("https://api.openverse.org/v1/images/", 15)


@pytest.mark.parametrize("url", ["http://api.openverse.org/v1/images/", "https://api.openverse.org.evil.test/v1/images/", "http://127.0.0.1/", "https://api.openverse.org/v1/images/1/thumb/"])
def test_arbitrary_endpoints_refused(url):
    with patch("iconevolver.discovery.openverse.bounded_fetch") as opener:
        with pytest.raises(DiscoveryError, match="approved"):
            fetch(url, 15)
        opener.assert_not_called()


def test_cli_empty_and_error(capsys):
    with patch("iconevolver.__main__.OpenverseClient", return_value=client([])):
        assert main(["square", "--live"]) == 0
        assert "No results found" in capsys.readouterr().out
    with patch("iconevolver.__main__.OpenverseClient") as factory:
        factory.return_value.search.side_effect = DiscoveryError("Openverse timed out")
        assert main(["square", "--live"]) == 1
        assert "timed out" in capsys.readouterr().err


def test_cli_requires_opt_in():
    with pytest.raises(SystemExit):
        main(["square"])


@pytest.mark.parametrize("credit,share,expected", [(False, False, "cc0"), (False, True, "cc0"),
                                                  (True, False, "cc0,by"), (True, True, "cc0,by,by-sa")])
def test_editing_search_matches_preferences_before_verification(record, credit, share, expected):
    from urllib.parse import parse_qs, urlsplit
    from iconevolver.services.advisor import AdvisorService, Preferences
    rows = [dict(record, license_version="2.0"),
            dict(record, license="cc0", license_version="1.0", width=20000, height=20000,
                 foreign_landing_url="https://commons.wikimedia.org/wiki/File:Large.png"),
            dict(record, license="cc0", license_version="1.0",
                 license_url="https://creativecommons.org/publicdomain/zero/1.0/",
                 foreign_landing_url="https://commons.wikimedia.org/wiki/File:Small.png")]
    transport = MagicMock(return_value=json.dumps({"results": rows}).encode())
    verifier = MagicMock()
    service = AdvisorService(discovery=OpenverseClient(transport), verifier=verifier)
    prefs = Preferences(accepts_credit=credit, accepts_share_alike=share)
    results = service.search("test", 1, editing_preferences=prefs)
    params = parse_qs(urlsplit(transport.call_args.args[0]).query)
    assert params["license"] == [expected] and params["source"] == ["wikimedia"]
    assert len(results.records) == 1 and results.records[0].asset.width == 100
    verifier.verify.assert_called_once_with(results.records[0].asset)


def test_broad_search_omits_license_parameter_and_preserves_other_versions(record):
    from iconevolver.services.advisor import AdvisorService, Preferences
    rows = [dict(record, license_version="2.0")]
    transport = MagicMock(return_value=json.dumps({"results": rows}).encode())
    service = AdvisorService(discovery=OpenverseClient(transport), verifier=MagicMock())
    results = service.search("test", 1, editing_preferences=Preferences(), all_licenses=True)
    assert "license=" not in transport.call_args.args[0]
    assert results.records[0].asset.license_version == "2.0"


def test_anonymous_app_requests_json_without_changing_browser_link():
    from iconevolver.discovery.openverse import search_url
    with patch("iconevolver.discovery.openverse.bounded_fetch", return_value=b'{"results":[]}') as transport:
        OpenverseClient().search("red & blue", 20, source="wikimedia", licenses=("cc0",))
        browser = search_url("red & blue", 20, "wikimedia", ("cc0",))
        assert "format=" not in browser
        transport.assert_called_once_with(browser + "&format=json")
