"""Offline tests of the anonymous, bounded retrieval gateway and client."""

from io import BytesIO
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
import pytest
from iconevolver.providers.hosted_trademark import HostedTrademarkIndex
from iconevolver.services.trademark_corpus import SOURCE_URLS
from iconevolver.services.trademark_retrieval import PATH, RetrievalError
from iconevolver.trademark_server import application, DailyBudget, HEALTH_PATH


def call(app, payload=None, method="POST", path=PATH, raw=None, address="192.0.2.1", **headers):
    body = raw if raw is not None else json.dumps(payload).encode()
    status = []
    result = app({"REMOTE_ADDR": address, **headers, "PATH_INFO": path, "REQUEST_METHOD": method,
                  "CONTENT_LENGTH": str(len(body)), "CONTENT_TYPE": "application/json",
                  "wsgi.input": BytesIO(body)}, lambda value, _: status.append(value))
    return status[0], json.loads(b"".join(result))


def test_fixed_contract_and_response_filter(tmp_path):
    good = {"source_url": SOURCE_URLS[0], "chunk_text": "Synthetic guidance", "private": "not returned"}
    seen = []

    def retrieve(question):
        seen.append(question)
        return [good, {"source_url": "https://example.com", "chunk_text": "untrusted"}]

    budget = DailyBudget(tmp_path / "quota.sqlite3", limit=1)
    app = application(retrieve, budget)
    assert call(app, method="GET", path=HEALTH_PATH)[1]["allowance"] == {"limit": 1, "remaining": 1}
    assert call(app, {"question": "filing", "index": "arbitrary"})[0] == "400 Bad Request"
    assert call(app, {"question": "x" * 2001})[0] == "400 Bad Request"
    assert call(app, raw=b"x" * 12001)[0] == "400 Bad Request"
    assert call(app, {"question": " filing "}) == ("200 OK", {"passages": [{
        "source_url": SOURCE_URLS[0], "chunk_text": "Synthetic guidance"}], "allowance": {"limit": 1, "remaining": 0}, "network": {"limit": 50, "remaining": 49}})
    assert seen == ["filing"]
    assert call(app, {"question": "again"}) == ("429 Too Many Requests", {"error": "daily_limit", "allowance": {"limit": 1, "remaining": 0}, "network": {"limit": 50, "remaining": 49}})
    assert call(app, method="GET", path=HEALTH_PATH)[1]["allowance"]["remaining"] == 0


def test_budget_survives_restart_and_concurrent_requests(tmp_path):
    path = tmp_path / "quota.sqlite3"
    budget = DailyBudget(path, limit=4)
    with ThreadPoolExecutor(max_workers=8) as executor:
        assert sum(executor.map(lambda _: budget.check(b"test", charge=True) is None, range(20))) == 4
    assert DailyBudget(path, limit=4).check(b"test", charge=True) is not None
    assert DailyBudget(path, limit=4).allowance() == {"limit": 4, "remaining": 0}


def test_allowance_ignores_previous_utc_day(tmp_path):
    path = tmp_path / "quota.sqlite3"
    budget = DailyBudget(path, limit=4)
    with sqlite3.connect(path) as connection:
        connection.execute("INSERT INTO daily_usage VALUES ('2000-01-01', 4)")
    assert budget.allowance() == {"limit": 4, "remaining": 4}
    assert budget.check(b"test", charge=True) is None
    assert budget.allowance() == {"limit": 4, "remaining": 3}


def test_provider_failure_sanitized_and_budget_charged(tmp_path):
    def fail(_):
        raise RuntimeError("sensitive provider error")

    app = application(fail, DailyBudget(tmp_path / "quota.sqlite3", limit=1))
    assert call(app, {"question": "filing"}) == ("503 Service Unavailable", {"error": "upstream_unavailable", "allowance": {"limit": 1, "remaining": 0}, "network": {"limit": 50, "remaining": 49}})
    assert call(app, {"question": "filing"})[0] == "429 Too Many Requests"


def test_hosted_client_uses_question_only_and_validates_response():
    def transport(question):
        assert question == "filing"
        return 200, {"passages": [{"source_url": SOURCE_URLS[0], "chunk_text": "Synthetic"}] * 6,
                     "allowance": {"limit": 100, "remaining": 93}}

    index = HostedTrademarkIndex(transport)
    assert len(index.retrieve(" filing ")) == 5
    assert index.allowance == {"limit": 100, "remaining": 93}
    with pytest.raises(RetrievalError):
        HostedTrademarkIndex(lambda _: (200, {"wrong": []})).retrieve("filing")


def test_allowance_refresh_and_quota_errors():
    def transport(question):
        if question is None:
            return 200, {"status": "ok", "allowance": {"limit": 100, "remaining": 8}}
        return 429, {"error": "daily_limit", "allowance": {"limit": 100, "remaining": 0}}

    index = HostedTrademarkIndex(transport)
    assert index.refresh_allowance() == {"limit": 100, "remaining": 8}
    with pytest.raises(RetrievalError, match="midnight UTC"):
        index.retrieve("filing")
    assert index.allowance["remaining"] == 0
    assert HostedTrademarkIndex(lambda _: (200, {"allowance": {"limit": 100, "remaining": 101}})).refresh_allowance() is None
    with pytest.raises(RetrievalError, match="try again later"):
        HostedTrademarkIndex(lambda _: (429, {})).retrieve("filing")


def test_distinct_networks_keep_their_share_and_no_raw_addresses(tmp_path):
    path = tmp_path / "net.sqlite3"
    budget = DailyBudget(path)
    app = application(lambda _: [], budget)
    peer = "192.0.2.25"
    body = {"question": "Synthetic question"}
    for _ in range(50):
        assert call(app, body, address=peer)[0].startswith("200")
    status, denial = call(app, body, address=peer, HTTP_X_FORWARDED_FOR="192.0.2.5",
                          HTTP_X_ICONEVOLVER_CLIENT_IP="192.0.2.8")
    assert status.startswith("429") and denial["error"] == "network_limit"
    assert denial["allowance"]["remaining"] == 950
    assert denial["network"]["remaining"] == 0
    assert call(app, body, address="127.0.0.1", HTTP_X_ICONEVOLVER_CLIENT_IP=peer)[0].startswith("429")
    assert call(app, body, address="127.0.0.1")[0].startswith("503")
    assert call(app, body, address="192.0.2.5")[0].startswith("200")
    assert DailyBudget(path).allowance()["remaining"] == 949
    assert peer.encode() not in path.read_bytes() and b"Synthetic question" not in path.read_bytes()


def test_ipv6_group_and_rollover(tmp_path, monkeypatch):
    from iconevolver.trademark_server import client_network
    def group(ip):
        return client_network({"REMOTE_ADDR": ip})
    assert group("::ffff:192.0.2.25") == group("192.0.2.25")
    assert group("2001:db8::1") == group("2001:db8::2")
    assert group("2001:db8::1") != group("2001:db8:1::1")
    path = tmp_path / "net.sqlite3"
    budget = DailyBudget(path, network_limit=1)
    monkeypatch.setattr(budget, "today", lambda: "2026-12-29")
    assert budget.check(b"x", charge=True) is None
    with sqlite3.connect(path) as db:
        old = db.execute("SELECT tag FROM network_usage").fetchone()
    monkeypatch.setattr(budget, "today", lambda: "2026-12-30")
    assert budget.check(b"x")["network"]["remaining"] == 1
    assert budget.check(b"x", charge=True) is None
    with sqlite3.connect(path) as db:
        current = db.execute("SELECT tag FROM network_usage").fetchall()
        assert len(current) == 1 and old != current[0]


def test_migration_and_races(tmp_path):
    path = tmp_path / "net.sqlite3"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE daily_usage(day TEXT PRIMARY KEY, count INTEGER NOT NULL)")
        db.execute("INSERT INTO daily_usage VALUES(?,995)", (DailyBudget.today(),))
    budget = DailyBudget(path, network_limit=2)
    with ThreadPoolExecutor(max_workers=6) as workers:
        assert sum(workers.map(lambda _: budget.check(b"a", charge=True) is None, range(12))) == 2
        assert sum(workers.map(lambda i: budget.check(bytes([i]), charge=True) is None, range(10))) == 3
    assert budget.check(b"a")["allowance"]["remaining"] == 0


def test_client_receives_network_cap():
    client = HostedTrademarkIndex(lambda _: (429, {"error": "network_limit",
        "network": {"limit": 50, "remaining": 0}, "allowance": {"limit": 1000, "remaining": 950}}))
    with pytest.raises(RetrievalError, match="network"):
        client.retrieve("Synthetic question")
    assert client.allowance["network"]["remaining"] == 0


def test_shared_limit_at_the_full_pilot_scale(tmp_path):
    seen = []
    api = application(lambda q: seen.append(q) or [], DailyBudget(tmp_path / "pilot.db"))
    for user in range(20):
        address = f"192.0.2.{user + 1}"
        for _ in range(50):
            status, result = call(api, {"question": "Synthetic only"}, address=address)
            assert status.startswith("200")
        assert result["network"]["remaining"] == 0
        assert result["allowance"]["remaining"] == 1000 - (user + 1) * 50
    assert call(api, {"question": "Another example"}, address="192.0.2.31")[1]["error"] == "daily_limit"
    assert len(seen) == 1000


def test_validation_precedes_reservation(tmp_path):
    budget = DailyBudget(tmp_path / "invalid.db")
    app = application(lambda _: pytest.fail("unexpected lookup"), budget)
    assert call(app, raw=b"[" * 5200 + b"]" * 5200)[0].startswith("400")
    assert budget.allowance()["remaining"] == 1000
