"""Only synthetic catalogs. No external queries or store agreements."""
from types import SimpleNamespace
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

import pytest

from iconevolver.services import store_research as stores


def test_apple_catalog_scope_and_safe_link():
    row = {"trackId": 123, "trackName": "Demo Game", "sellerName": "Demo",
           "trackViewUrl": "https://example.invalid/"}
    fetch = Mock(return_value=(200, {"resultCount": 1, "results": [row]}))
    results = stores.apple("Tea & AI+", fetch)
    assert len(results) == 1 and results[0].url == "https://apps.apple.com/us/app/id123"
    queries = [parse_qs(urlsplit(call.args[0]).query) for call in fetch.call_args_list]
    assert {q["entity"][0] for q in queries} == {"software", "iPadSoftware", "desktopSoftware"}
    assert all(q["term"] == ["Tea & AI+"] and q["country"] == ["US"] for q in queries)


@pytest.mark.parametrize("reply", [(429, None), (200, {}), (200, {"results": [], "resultCount": 1}),
                                   (200, {"results": [{"trackId": "../bad"}], "resultCount": 1})])
def test_apple_unavailable_or_invalid(reply):
    with pytest.raises(ValueError):
        stores.apple("Example", lambda url: reply)


def test_msstore_uses_only_supplied_term_and_no_implicit_terms(monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", "synthetic")
    run = Mock(return_value=SimpleNamespace(returncode=0, stdout=b"Test App    9ABC1234ABCD   Unknown\n"))
    assert stores.microsoft("Test App", run)[0].url == "https://apps.microsoft.com/detail/9ABC1234ABCD"
    args = run.call_args.args[0]
    assert args[args.index("--name")+1] == "Test App"
    assert "msstore" in args and "--accept-source-agreements" not in args
    assert run.call_args.kwargs["shell"] is False
    for name in ("--help", "/?", " "):
        with pytest.raises(ValueError):
            stores.microsoft(name, run)
    run.assert_called_once()
    for code, body in ((1,b"error"), (0,b"unrecognized output")):
        run.return_value = SimpleNamespace(returncode=code, stdout=body)
        with pytest.raises(ValueError):
            stores.microsoft("Test", run)


def test_manual_links_encode_names():
    for fn, field in [(stores.microsoft_url, "query"), (stores.play_url, "q")]:
        assert parse_qs(urlsplit(fn("X&Y+ Z?")).query)[field] == ["X&Y+ Z?"]
    assert parse_qs(urlsplit(stores.play_url("Test")).query)["c"] == ["apps"]
