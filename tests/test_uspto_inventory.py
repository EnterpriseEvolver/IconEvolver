"""Synthetic inventory and offline feed tests only."""
from datetime import date
import json
from io import BytesIO
from urllib.error import HTTPError
from zipfile import ZipFile

import pytest

from deploy.community import uspto_download as client, uspto_inventory as inv

FIRST = date(2026, 12, 22)
LAST = date(2026, 12, 23)
DAY = "apc261222.zip"
PART = "apc18840407-20251231-02.zip"


def test_browser_catalog_and_existing_reuse(tmp_path):
    staged = tmp_path / "stage"
    data = tmp_path / DAY
    with ZipFile(data, "w") as z:
        z.writestr(data.stem + ".xml", "<test/>")
    manifest = tmp_path / "review.json"
    info = {PART: {"bytes": 307601074}, DAY: {"bytes": data.stat().st_size}}
    manifest.write_text(json.dumps(info))
    rows = client.portal_inventory(manifest)
    assert client.missing(staged, rows, tmp_path) == {PART: rows[PART]}
    data.write_bytes(b"invalid")
    with pytest.raises(ValueError):
        client.missing(staged, rows, tmp_path)
    for bad in ("../" + DAY, "other.zip"):
        manifest.write_text(json.dumps({bad: info[DAY]}))
        with pytest.raises(ValueError):
            client.portal_inventory(manifest)


def test_insufficient_disk_stops_before_first_download(monkeypatch, tmp_path):
    from types import SimpleNamespace

    monkeypatch.setattr(client.shutil, "disk_usage", lambda _: SimpleNamespace(free=100 * 1024**3 + 100))
    monkeypatch.setattr(client, "fetch", lambda *args: pytest.fail("download started"))
    with pytest.raises(ValueError, match="insufficient"):
        client.stage(tmp_path, {DAY: {"bytes": 101}}, "synthetic")


def test_interrupted_transfer_retries_in_private_folder(tmp_path, monkeypatch):
    from urllib.error import URLError

    buf = BytesIO()
    with ZipFile(buf, "w") as archive:
        archive.writestr(DAY[:-4]+".xml", "<synthetic/>")
    data = buf.getvalue()
    dest = tmp_path / DAY
    waits = []
    def download(product, name, key, out, limit):
        assert not dest.exists()
        if not waits:
            out.write(data[:8])
            raise URLError("synthetic connection failure")
        return out.write(data)

    monkeypatch.setattr(client.time, "sleep", waits.append)
    monkeypatch.setattr(client, "fetch", download)
    client.stage_one(dest, {"bytes": len(data), "product": client.PRODUCTS[1]}, "synthetic")
    assert waits == [15]
    assert dest.read_bytes() == data
    assert list(tmp_path.iterdir()) == [dest]


def test_rate_limit_is_not_retried(tmp_path, monkeypatch):
    def limited(*a):
        raise HTTPError("https://api.uspto.gov/", 429, "wait", {}, None)

    monkeypatch.setattr(client, "fetch", limited)
    monkeypatch.setattr(client.time, "sleep", lambda _: pytest.fail("unexpected retry"))
    with pytest.raises(HTTPError):
        client.stage_one(tmp_path / DAY, {"bytes": 30, "product": client.PRODUCTS[1]}, "synthetic")
    assert not list(tmp_path.iterdir())


def catalog(entries):
    return {"productFileBag": {"count": len(entries), "fileDataBag": entries}}


def test_catalog_validation_and_private_link_filter():
    row = {"fileName": DAY, "fileSize": 6, "fileDownloadURI": "https://example.invalid/private"}
    assert inv.catalog_rows(catalog([row])) == {DAY: {"bytes": 6, "release": ""}}
    for items in ([], [row, row], [dict(row, fileSize=-2)], [dict(row, fileName="../"+DAY)]):
        with pytest.raises(ValueError):
            inv.catalog_rows(catalog(items))
    with pytest.raises(ValueError):
        inv.catalog_rows({"productFileBag": {"count": 2, "fileDataBag": [row]}})


def test_calendar_vs_missing_download_and_annual_drift(tmp_path):
    part = tmp_path / PART
    with ZipFile(part, "w") as z:
        z.writestr(part.stem+".xml", "<creation-datetime>202611132204</creation-datetime>")
    plan = {PART: {"bytes": part.stat().st_size}, DAY: {"bytes": 134}}
    report = inv.reconcile(tmp_path, plan, FIRST, LAST)
    assert report["coverage"] == "partial"
    assert report["issues"]["missing_calendar"] == ["apc261223.zip"]
    assert report["issues"]["missing_parts"] == [1]
    assert report["issues"]["missing_local"] == [DAY]
    assert report["issues"]["date_review"] == [PART]
    assert len(report["sha256"][PART]) == 64
    with pytest.raises(ValueError):
        inv.reconcile(tmp_path, {"../" + DAY: {}}, FIRST, LAST)
    (tmp_path / DAY).write_bytes(b"truncated")
    assert inv.reconcile(tmp_path, plan, FIRST, LAST)["issues"]["unverified"] == [DAY]


def test_never_forward_key_to_redirect(monkeypatch):
    calls = []

    def open_url(request, timeout):
        calls.append(request)
        if len(calls) == 1:
            raise HTTPError(request.full_url, 302, "", {"Location": "https://data.uspto.gov/fixture"}, None)
        r = BytesIO(b"example")
        r.status = 200
        return r

    monkeypatch.setattr(client, "build_opener", lambda *a: type("Mock", (), {"open": staticmethod(open_url)}))
    assert client.fetch(client.PRODUCTS[1], DAY, "synthetic-value", BytesIO(), 10) == 7
    assert calls[0].get_header("X-api-key") == "synthetic-value"
    assert not calls[1].headers


def test_block_unknown_redirect_and_oversize_response(monkeypatch):
    def blocked(request, timeout):
        raise HTTPError(request.full_url, 302, "", {"Location": "https://api.uspto.gov.example.invalid/f"}, None)

    monkeypatch.setattr(client, "build_opener", lambda *a: type("Mock", (), {"open": staticmethod(blocked)}))
    with pytest.raises(ValueError, match="redirect"):
        client.fetch(client.PRODUCTS[1], DAY, "synthetic-value", BytesIO(), 7)
    reply = BytesIO(b"12345678")
    reply.status = 200
    monkeypatch.setattr(client, "build_opener", lambda *a: type("Mock", (), {"open": lambda *a, **k: reply}))
    with pytest.raises(ValueError):
        client.fetch(client.PRODUCTS[1], DAY, "synthetic-value", BytesIO(), 7)
