"""Synthetic registration responses and mocked vault; no real contacts or secrets."""

import importlib.util
import json
from pathlib import Path
from unittest.mock import MagicMock

spec = importlib.util.spec_from_file_location("registration", Path(__file__).resolve().parents[1] / "tools" / "register_openverse.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_registration_stores_secret_but_report_omits_personal_data():
    send, vault = MagicMock(), MagicMock()
    send.return_value = ({"http_status": 201}, {"client_id": "synthetic-id", "client_secret": "synthetic-secret"})
    report = module.register("synthetic@example.invalid", vault, send, name="IconEvolver-synthetic")
    assert report["registration_created"] and report["credentials_stored"]
    assert report["email_verification_required"]
    assert all(value not in json.dumps(report) for value in ("synthetic-id", "synthetic-secret", "synthetic@example.invalid"))
    vault.save.assert_called_once()
    assert send.call_args[0][0]["email"] == "synthetic@example.invalid"


def test_challenge_does_not_claim_registration_or_store_credentials():
    vault = MagicMock()
    report = module.register("synthetic@example.invalid", vault, lambda _: ({"http_status": 403, "challenge_header": True}, None))
    assert not report["registration_created"] and not report["credentials_stored"]
    vault.save.assert_not_called()


def test_storage_failure_prevents_contact_submission():
    vault, send = MagicMock(), MagicMock()
    vault.check.side_effect = RuntimeError("synthetic secret echoed")
    report = module.register("synthetic@example.invalid", vault, send)
    send.assert_not_called()
    assert "synthetic secret" not in json.dumps(report)


def test_bad_email_prevents_vault_or_registration():
    vault, send = MagicMock(), MagicMock()
    report = module.register("bad\nemail", vault, send)
    assert not report["registration_created"]
    send.assert_not_called()
    vault.check.assert_not_called()


def test_documented_curl_transport_has_no_cookie_or_redirect_flags(monkeypatch):
    run = MagicMock(return_value=module.subprocess.CompletedProcess([], 0,
        stdout=b'HTTP/2 201\r\ncontent-type: application/json\r\n\r\n{"client_id":"synthetic","client_secret":"synthetic"}\n201', stderr=b""))
    monkeypatch.setattr(module.subprocess, "run", run)
    info, payload = module.curl_registration_request({"email": "synthetic@example.invalid"})
    assert info["http_status"] == 201 and payload["client_secret"] == "synthetic"
    command = run.call_args[0][0]
    assert all(flag not in command for flag in ("--location", "--cookie", "--insecure", "-k"))
    assert "synthetic@example.invalid" not in " ".join(command)
    assert b"synthetic@example.invalid" in run.call_args.kwargs["input"]


def test_curl_challenge_body_not_retained(monkeypatch):
    monkeypatch.setattr(module.subprocess, "run", MagicMock(return_value=module.subprocess.CompletedProcess([], 0,
        stdout=b'HTTP/2 403\r\ncontent-type: text/html\r\ncf-mitigated: challenge\r\n\r\nsensitive-body\n403', stderr=b"")))
    info, payload = module.curl_registration_request({})
    assert info["challenge_header"] and payload is None
    assert "sensitive-body" not in json.dumps(info)
