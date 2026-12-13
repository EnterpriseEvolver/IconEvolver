"""Auth diagnostics: mocked HTTP, synthetic secrets; never real credentials."""

import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location("auth_probe", Path(__file__).resolve().parents[1] / "tools" / "openverse_auth_probe.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def response(status, challenge=False):
    return {"http_status": status, "json_response": not challenge, "challenge_header": challenge}


def test_success_keeps_credentials_and_token_out_of_report():
    seen = []
    def send(path, **kwargs):
        seen.append((path, kwargs))
        if path == module.TOKEN:
            return response(200), b'{"access_token":"synthetic-token","token_type":"Bearer"}'
        if "token" in kwargs:
            return response(200), b'{"results":[{"id":"synthetic"}]}'
        return response(403, True), b""
    result = module.probe("synthetic-id", "synthetic-secret", send)
    assert result["result_count"] == 1 and result["outcome"] == "Authenticated search succeeded."
    serialized = json.dumps(result)
    assert all(secret not in serialized for secret in ("synthetic-id", "synthetic-secret", "synthetic-token"))
    assert seen[1][1]["form"]["grant_type"] == "client_credentials"
    assert seen[2][1]["token"] == "synthetic-token"


def test_challenged_token_stops_before_search():
    calls = []
    def send(path, **kwargs):
        calls.append(path)
        return response(403, True), b""
    result = module.probe(send=send)
    assert calls == [module.SEARCH, module.TOKEN]
    assert "authenticated_search" not in result
    assert result["credentials_supplied"] is False


def test_remote_exception_secret_never_logged():
    def send(*args, **kwargs):
        raise RuntimeError("synthetic-secret echoed by remote")
    result = module.probe("synthetic-id", "synthetic-secret", send)
    assert "synthetic-secret" not in json.dumps(result)
    assert "could not complete" in result["outcome"]


def test_invalid_or_missing_token_cannot_proceed():
    calls = []
    def send(path, **kwargs):
        calls.append(path)
        return response(200), b'{"access_token":"bad\\r\\ntoken","token_type":"unexpected"}'
    result = module.probe("synthetic-id", "synthetic-secret", send)
    assert calls == [module.SEARCH, module.TOKEN]
    assert "authenticated_search" not in result


def test_probe_refuses_arbitrary_urls_and_header_tokens():
    import pytest
    with pytest.raises(ValueError): module.request("https://evil.invalid/")
    with pytest.raises(ValueError): module.request(module.TOKEN, token="synthetic")
    with pytest.raises(ValueError): module.request(module.SEARCH, token="bad\r\nheader")


def test_existing_token_is_only_sent_to_search_and_never_reported():
    seen = []
    def send(path, **kwargs):
        seen.append((path, kwargs))
        return response(200), b'{"results":[{"id":"synthetic"}]}'
    result = module.probe(send=send, access_token="synthetic-existing-token")
    assert result["existing_token_supplied"] and result["result_count"] == 1
    assert "token_endpoint" not in result
    assert all(path == module.SEARCH for path, _ in seen)
    assert seen[1][1] == {"token": "synthetic-existing-token"}
    assert "synthetic-existing-token" not in json.dumps(result)


def test_bad_existing_token_does_not_reach_authenticated_request():
    seen = []
    def send(path, **kwargs):
        seen.append((path, kwargs))
        return response(200), b'{"results":[]}'
    result = module.probe(send=send, access_token="bad\r\nsecret")
    assert len(seen) == 1 and seen[0][1] == {}
    assert "authenticated_search" not in result
    assert "secret" not in json.dumps(result)


def test_exact_postman_query_is_preserved_with_five_results():
    seen = []
    def send(path, **kwargs):
        seen.append(path)
        return response(200), json.dumps({"results": [{}] * 5}).encode()
    result = module.probe(send=send, access_token="synthetic", search_path=module.POSTMAN_SEARCH)
    assert seen == ["/v1/images/?q=cat&page_size=5"] * 2
    assert result["limit"] == 5 and result["source"] is None
    assert result["url"] == "https://api.openverse.org/v1/images/?q=cat&page_size=5"
    assert result["result_count"] == 5


def test_anonymous_mode_displays_actual_body_but_does_not_save_it():
    displayed, seen = [], []
    body = {"results": [{"id": "synthetic-asset", "title": "Synthetic cat"}], "result_count": 5}
    def send(path, **kwargs):
        seen.append((path, kwargs))
        return response(200), json.dumps(body).encode()
    result = module.probe(send=send, anonymous_only=True, on_response=lambda *args: displayed.append(args))
    assert seen == [(module.SEARCH, {})]
    assert json.loads(displayed[0][3]) == body
    assert result["outcome"] == "Anonymous search succeeded."
    assert "synthetic-asset" not in json.dumps(result)


def test_search_body_redacts_echoed_secrets_and_auth_fields():
    raw = b'{"results":[],"access_token":"unknown-secret","note":"echo synthetic-secret","nested":{"client_secret":"other-secret"}}'
    rendered = module.search_body(raw, ("synthetic-secret",))
    assert all(value not in rendered for value in ("unknown-secret", "synthetic-secret", "other-secret"))
    assert "[REDACTED]" in rendered


def test_token_response_never_sent_to_display_callback():
    displayed = []
    def send(path, **kwargs):
        if path == module.TOKEN:
            return response(200), b'{"access_token":"synthetic-token","token_type":"Bearer"}'
        return response(200), b'{"results":[]}'
    result = module.probe("synthetic-id", "synthetic-secret", send, on_response=lambda *args: displayed.append(args))
    assert len(displayed) == 2 and all(item[1].endswith(module.SEARCH) for item in displayed)
    assert "synthetic-token" not in json.dumps(displayed)


def test_bad_token_keeps_successful_anonymous_body_and_explains_stop():
    displayed = []
    result = module.probe(send=lambda *args, **kw: (response(200), b'{"results":[]}'),
                          access_token="Bearer wrong token", on_response=lambda *args: displayed.append(args))
    assert len(displayed) == 1
    assert "token format invalid" in result["outcome"] and "authenticated_search" not in result


def test_header_masking_preserves_public_and_duplicate_headers():
    pairs = [("Authorization", "Bearer synthetic-token"), ("Set-Cookie", "private-cookie"),
             ("Set-Cookie", "second-cookie"), ("Accept", "application/json"),
             ("X-Api-Key", "private-key"), ("Location", "https://example.invalid/?access_token=private"),
             ("X-Echo", "synthetic-token")]
    masked = module.masked_headers(pairs, ("synthetic-token",))
    assert len(masked) == len(pairs)
    assert masked[0][1] == "Bearer [REDACTED]"
    assert masked[1:3] == [["Set-Cookie", "[REDACTED]"], ["Set-Cookie", "[REDACTED]"]]
    assert masked[3] == ["Accept", "application/json"]
    assert all(secret not in json.dumps(masked) for secret in ("synthetic-token", "private-cookie", "second-cookie", "private-key", "=private"))


def test_transport_inspector_masks_token_exchange_and_keeps_details_local(monkeypatch):
    import io
    captured, displayed = [], []
    class Reply:
        status, reason, version = 200, "OK", 11
        def __init__(self, path):
            self.body = io.BytesIO(b'{"access_token":"synthetic-issued-token","token_type":"Bearer"}'
                                   if path == module.TOKEN else b'{"results":[]}')
        def getheader(self, key, default=""):
            return "application/json" if key == "Content-Type" else default
        def getheaders(self):
            return [("Content-Type", "application/json"), ("Set-Cookie", "private-cookie"), ("X-Test", "visible")]
        def read1(self, size):
            return self.body.read(size)
    class Connection:
        sock = None
        def __init__(self, *args): pass
        def request(self, method, path, **kwargs):
            self.path = path
            captured.append((method, path, kwargs))
        def getresponse(self): return Reply(self.path)
        def close(self): pass
    monkeypatch.setattr(module, "public_address", lambda host: "synthetic-address")
    monkeypatch.setattr(module, "PinnedHTTPS", Connection)
    result = module.probe("synthetic-id", "synthetic-secret", send=module.request,
                          search_path=module.POSTMAN_SEARCH, on_exchange=displayed.append)
    assert result["outcome"] == "Authenticated search succeeded."
    assert len(displayed) == 3
    assert displayed[0]["query_params"] == [["q", "cat"], ["page_size", "5"]]
    token_details = displayed[1]
    assert token_details["method"] == "POST" and token_details["status"] == 200
    assert token_details["request_body"] == {"grant_type": "client_credentials", "client_id": "[REDACTED]", "client_secret": "[REDACTED]"}
    assert dict(token_details["request_headers"])["Content-Length"] == str(len(captured[1][2]["body"]))
    assert dict(displayed[2]["request_headers"])["Authorization"] == "Bearer [REDACTED]"
    assert dict(displayed[0]["response_headers"])["X-Test"] == "visible"
    assert all(item["duration_ms"] >= 0 for item in displayed)
    assert all(secret not in json.dumps(displayed) for secret in ("synthetic-id", "synthetic-secret", "synthetic-issued-token", "private-cookie"))
    assert "request_headers" not in json.dumps(result) and "response_body" not in json.dumps(result)


def test_body_masks_encoded_secrets_and_sensitive_url_parameters():
    rendered = module.search_body(b'{"note":"synthetic%2Fsecret","url":"https://example.invalid/?api_key=hidden&q=cat","password":"hidden"}', ("synthetic/secret",))
    assert "synthetic" not in rendered and "hidden" not in rendered
    assert "cat" in rendered
