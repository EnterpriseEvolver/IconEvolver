"""Synthetic file pages, offline transports and mock AI."""
import json
import os
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlsplit

from io import BytesIO
from PIL import Image
import pytest

from iconevolver.discovery.commons_search import CommonsSearch
from iconevolver.discovery.network import NetworkError, fetch_cc_terms
from iconevolver.domain.intent import ReasoningConfig
from iconevolver.services.advisor import AdvisorService
from iconevolver.services.license_url import ReviewError, assess, lookup, resolve
from test_advisor_ui import finish, tk_root
from test_license_review import free_file, model_service
from test_network import response
from test_policy import sample, verifier

FILE = "https://commons.wikimedia.org/wiki/File:Synthetic_square.png"
ID = "https://commons.wikimedia.org/w/index.php?curid=1234"
CC = "https://creativecommons.org/publicdomain/zero/1.0/"
BY = "https://creativecommons.org/licenses/by/4.0/"
CONFIG = ReasoningConfig("google", "test-model")


@pytest.mark.parametrize("url", [
    "file:///C:/secret", "http://127.0.0.1", "https://[::1]/", "https://169.254.169.254/",
    FILE.replace(".org", ".org.evil.test"), FILE.replace(".org", ".org:443"),
    FILE.replace("https://", "https://foo@"), FILE + "?token=secret", FILE + "#section",
    FILE + "%0A.jpg", FILE + "%7CFile:Other.png", FILE + "%2Ffoo.jpg", FILE + "%252f.png",
    FILE + ".svg", ID + "&curid=456", CC + "?next=evil", CC + "\n", CC + "../../",
    "https://example.invalid/license", "https://commons.wikimedia.org/wiki/Category:Test",
])
def test_invalid_urls_never_resolve(url):
    with patch("socket.getaddrinfo") as dns, pytest.raises(ReviewError):
        resolve(url)
    dns.assert_not_called()


@pytest.mark.parametrize("url,key,value", [(FILE, "titles", "File:Synthetic square.png"),
                                           (ID, "pageids", "1234")])
def test_exact_file(sample, url, key, value):
    payload = sample[1]
    payload["query"]["pages"][0]["imageinfo"][0]["size"] = len(sample[2])
    transport = MagicMock(return_value=json.dumps(payload).encode())
    service = AdvisorService(verifier=verifier(payload), commons_search=CommonsSearch(transport))
    result = lookup(service, resolve(url))
    assert result.records[0].evidence.page_id == 1234
    request = urlsplit(transport.call_args.args[0])
    assert request.hostname == "commons.wikimedia.org" and request.path == "/w/api.php"
    assert parse_qs(request.query)[key] == [value]
    with pytest.raises(ReviewError):
        lookup(service, resolve(ID + "1"))
    payload["query"]["redirects"] = [{}]
    transport.return_value = json.dumps(payload).encode()
    with pytest.raises(ReviewError):
        lookup(service, resolve(url))


@pytest.mark.parametrize("status,mime,size", [(302, "text/plain", 4), (200, "text/html", 4),
                                              (200, "text/plain", 48001)])
def test_cc_refuses_unsafe_response(status, mime, size):
    with patch("iconevolver.discovery.network.public_address", return_value="1.1.1.1"), \
            patch("iconevolver.discovery.network.PinnedHTTPS") as conn:
        conn.return_value.getresponse.return_value = response(status, {"Content-Type": mime, "Content-Length": str(size)})
        with pytest.raises(NetworkError):
            fetch_cc_terms(resolve(CC + "deed.en"))
        assert conn.return_value.request.call_args.args[1] == "/publicdomain/zero/1.0/legalcode.txt"


def test_terms_only(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    intent, model = model_service()
    fields = model.return_value["parsed"]
    fields.update(quote="Sample grant", conditions="None")
    fields["permissions"] = dict.fromkeys(fields["permissions"], True)
    with patch("iconevolver.services.license_url.fetch_cc_terms", return_value=b"Creative Commons Legal Code CC0 1.0 Universal " + b"Sample grant " * 100) as fetch:
        def check(**kw):
            return assess(intent, CONFIG, "commercial", confirmed=True, context_valid=lambda: True, **kw)
        with pytest.raises(ReviewError):
            assess(intent, CONFIG, "commercial", confirmed=False, context_valid=lambda: True, uri=CC)
        for pasted in ("synthetic-secret", "x" * 32001):
            with pytest.raises(ReviewError):
                check(pasted=pasted)
        fetch.assert_not_called()
        model.assert_not_called()
        assert "No image has been approved" in check(pasted="Sample grant")
        fetch.assert_not_called()
        assert "recommends" in check(uri=resolve(CC + "legalcode.txt"))
        with pytest.raises(ReviewError, match="verify"):
            check(uri=BY)
        fetch.return_value = b"Attribution 4.0 International " + b"Sample grant " * 100
        assert "Credit required" in check(uri=resolve(BY))
        fields["quote"] = "fabricated"
        with pytest.raises(ReviewError, match="quotation"):
            check(uri=BY)
    assert not list(tmp_path.rglob("*.json"))


@pytest.mark.skipif(os.environ.get("ICONEVOLVER_TEST_TK") != "1", reason="Desktop Tk")
@pytest.mark.parametrize("short_desktop", [False, True])
def test_url_dialog(sample, tmp_path, monkeypatch, tk_root, short_desktop):
    import tkinter as tk
    from iconevolver.clients.windows.app import AdvisorApp
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    sample[1]["query"]["pages"][0]["imageinfo"][0]["size"] = len(sample[2])
    _, source, intent, model = free_file(sample)
    transport = MagicMock(return_value=json.dumps(sample[1]).encode())
    service = AdvisorService(verifier=source, commons_search=CommonsSearch(transport))
    service.viewing_preview = MagicMock(return_value=Image.open(BytesIO(sample[2])).convert("RGB"))
    window = tk.Toplevel(tk_root)
    if short_desktop:
        window.maxsize(1024, 728)
    app = AdvisorApp(window, service, intent)
    try:
        monkeypatch.setattr("tkinter.messagebox.askyesno", MagicMock(return_value=True))
        monkeypatch.setattr("tkinter.messagebox.showinfo", MagicMock())
        app.license_url_button.invoke()
        dialog = app.license_dialog
        dialog.entry.insert(0, "https://localhost/")
        dialog.run.invoke()
        transport.assert_not_called()
        model.assert_not_called()
        dialog.entry.delete(0, "end")
        dialog.entry.insert(0, FILE)
        dialog.run.invoke()
        finish(app, lambda: dialog.closed and not app.busy)
        assert "Policy eligible" in app.tree.item("0", "values")
        split = app.tree.master.master
        initial_sash = split.sashpos(0)
        for sash in (initial_sash, initial_sash + 60):
            split.sashpos(0, sash)
            app.root.update_idletasks()
            x, _, width, _ = app.tree.bbox("0", "status")
            column_end = app.tree.winfo_rootx() + x + width
            button = app.license_url_button
            assert abs(button.winfo_rootx() + button.winfo_width() - column_end) <= 2
            assert button.winfo_rootx() > app.result_label.winfo_rootx()
            assert button.winfo_rooty() < app.tree.winfo_rooty()
            assert abs((button.winfo_rooty() + button.winfo_height() / 2)
                       - (app.result_label.winfo_rooty() + app.result_label.winfo_height() / 2)) <= 1
        assert app.edit_button.instate(["!disabled"])
        model.assert_called_once()
        app.license_url_button.invoke()
        dialog = app.license_dialog
        dialog.text.insert("1.0", model.return_value["parsed"]["quote"])
        dialog.run.invoke()
        finish(app, lambda: dialog.run.instate(["!disabled"]))
        detail, = [w for w in dialog.window.winfo_children() if isinstance(w, tk.Toplevel)]
        assert detail.title() == "AI license assessment"
        assert model.call_count == 2
        assert "Policy eligible" in app.tree.item("0", "values")
        dialog.close()
    finally:
        app.close()
