"""Offline pagination using synthetic assets and source metadata."""

from dataclasses import replace
import json
import os
import threading
from unittest.mock import MagicMock
from urllib.parse import parse_qs, urlsplit

from io import BytesIO
from PIL import Image
import pytest

from iconevolver.discovery.commons_search import CommonsSearch
from iconevolver.discovery.openverse import DiscoveryError, OpenverseClient
from iconevolver.domain.assets import SearchResults
from iconevolver.domain.verification import utcnow
from iconevolver.services.advisor import AdvisorError, AdvisorService
from test_advisor import record


def page(row, start, count, cursor):
    assets = tuple(replace(row.asset, title=f"Image {i}", canonical_source_id=f"commons:{i}",
                           media_url=f"https://upload.wikimedia.org/wikipedia/commons/a/ab/{i}.png")
                   if i else row.asset for i in range(start, start + count))
    return SearchResults("test", assets, count, 0, utcnow().isoformat(), continuation=cursor)


def test_pages_over_100_and_remainder(record):
    client, verifier = MagicMock(), MagicMock()
    verifier.verify.return_value = None
    client.search.side_effect = [page(record[0], i, 20, i // 20 + 2 if i < 140 else None)
                                 for i in range(0, 160, 20)]
    service = AdvisorService(client, verifier)
    with pytest.raises(AdvisorError):
        service.search("test", 101)
    updates = []
    result = service.search("test", 100, on_results=lambda r: updates.append(len(r.records)))
    assert updates == list(range(1, 101))
    assert client.search.call_count == 5
    assert client.search.call_args.kwargs["page"] == 5
    result = service.load_more(result, 50)
    assert len(result.records) == 150 and len(result.pages.buffered) == 10
    result = service.load_more(result, 20)
    assert len(result.records) == 160 and not result.pages
    assert len({r.asset.media_url for r in result.records}) == 160
    assert verifier.verify.call_count == 160 and client.search.call_count == 8


def test_all_sources_retry_conflict_and_buffer(record):
    client, direct, verifier = MagicMock(), MagicMock(), MagicMock()
    verifier.verify.return_value = None
    direct.search.side_effect = [page(record[0], 0, 20, 20), page(record[0], 40, 10, None)]
    duplicate = replace(record[0].asset, license_version="3.0")
    client.search.side_effect = [page(record[0], 20, 20, 2), DiscoveryError("HTTP 429"),
                                 replace(page(record[0], 0, 1, None), assets=(duplicate,))]
    service = AdvisorService(client, verifier, commons_search=direct)
    result = service.search("test", 20, None)
    first = result.records[0]
    result = service.load_more(result, 20)
    assert result.records[0] is first and direct.search.call_count == client.search.call_count == 1
    result = service.load_more(result, 20)
    assert direct.search.call_args.kwargs["offset"] == 20
    assert len(result.records) == 50 and "429" in result.partial_error
    result = service.load_more(result, 20)
    assert not result.partial_error and not result.pages
    assert result.records[0].asset is not first.asset
    assert "LICENSE_CONFLICT" in result.records[0].asset.warnings
    assert verifier.verify.call_count == 50 and result.duplicates_removed == 1


def test_source_cursors():
    transport = MagicMock(return_value=json.dumps({"query": {"pages": []},
                          "continue": {"gsroffset": 40, "untrusted": "secret"}}).encode())
    result = CommonsSearch(transport).search("test", (), offset=20)
    assert result.continuation == 40
    params = parse_qs(urlsplit(transport.call_args.args[0]).query)
    assert params["gsroffset"] == ["20"] and "untrusted" not in params
    api = MagicMock(return_value=b'{"page":2,"page_count":2,"result_count":21,"results":[]}')
    result = OpenverseClient(api).search("test", page=2)
    assert result.catalog_total == 21 and result.continuation is None
    assert parse_qs(urlsplit(api.call_args.args[0]).query)["page"] == ["2"]
    with pytest.raises(DiscoveryError):
        OpenverseClient(api).search("test", page=3)


@pytest.mark.skipif(os.environ.get("ICONEVOLVER_TEST_TK") != "1", reason="Desktop Tk")
def test_stream_and_keep_selection(record):
    import tkinter as tk
    from test_advisor_ui import finish
    from iconevolver.clients.windows.app import AdvisorApp
    client, verifier = MagicMock(), MagicMock()
    client.search.side_effect = [page(record[0], 0, 20, 2), page(record[0], 20, 3, None)]
    gate = threading.Event()

    def verify(asset):
        if asset.title == "Image 1":
            gate.wait(5)
        return record[0].evidence if asset is record[0].asset else None

    verifier.verify.side_effect = verify
    service = AdvisorService(client, verifier)
    service.viewing_preview = MagicMock(return_value=Image.open(BytesIO(record[1])).convert("RGB"))
    app = AdvisorApp(tk.Tk(), service)
    try:
        app.source.set("Openverse Commons")
        app.search()
        finish(app, lambda: len(app.tree.get_children()) == 1)
        assert app.busy
        gate.set()
        finish(app, lambda: not app.busy)
        assert app.more.winfo_manager() and app.selected() == 0
        app.toggle_acceptance()
        accepted = app.session.preferences_for(0)
        assert accepted is not app.session.preferences
        app.tree.selection_set("4")
        app.query.set("different")
        app.more_buttons[0].invoke()
        assert not app.busy and client.search.call_count == 1
        app.query.set("red panda")
        app.more_buttons[0].invoke()
        finish(app, lambda: not app.busy)
        assert len(app.tree.get_children()) == 23 and not app.more.winfo_manager()
        assert app.session.preferences_for(0) is accepted and app.selected() == 4
    finally:
        gate.set()
        app.close()
