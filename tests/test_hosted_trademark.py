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


def call(app, payload=None, method="POST", path=PATH, raw=None):
    body = raw if raw is not None else json.dumps(payload).encode()
    status = []
    result = app({"PATH_INFO": path, "REQUEST_METHOD": method,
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
    assert call(app, method="GET", path=HEALTH_PATH) == ("200 OK", {"status": "ok", "allowance": {"limit": 1, "remaining": 1}})
    assert call(app, {"question": "filing", "index": "arbitrary"})[0] == "400 Bad Request"
    assert call(app, {"question": "x" * 2001})[0] == "400 Bad Request"
    assert call(app, raw=b"x" * 12001)[0] == "400 Bad Request"
    assert call(app, {"question": " filing "}) == ("200 OK", {"passages": [{
        "source_url": SOURCE_URLS[0], "chunk_text": "Synthetic guidance"}], "allowance": {"limit": 1, "remaining": 0}})
    assert seen == ["filing"]
    assert call(app, {"question": "again"}) == ("429 Too Many Requests", {"error": "daily_limit", "allowance": {"limit": 1, "remaining": 0}})
    assert call(app, method="GET", path=HEALTH_PATH)[1]["allowance"]["remaining"] == 0


def test_budget_survives_restart_and_concurrent_requests(tmp_path):
    path = tmp_path / "quota.sqlite3"
    budget = DailyBudget(path, limit=4)
    with ThreadPoolExecutor(max_workers=8) as executor:
        assert sum(executor.map(lambda _: budget.reserve(), range(20))) == 4
    assert not DailyBudget(path, limit=4).reserve()
    assert DailyBudget(path, limit=4).allowance() == {"limit": 4, "remaining": 0}


def test_allowance_ignores_previous_utc_day(tmp_path):
    path = tmp_path / "quota.sqlite3"
    budget = DailyBudget(path, limit=4)
    with sqlite3.connect(path) as connection:
        connection.execute("INSERT INTO daily_usage VALUES ('2000-01-01', 4)")
    assert budget.allowance() == {"limit": 4, "remaining": 4}
    assert budget.reserve()
    assert budget.allowance() == {"limit": 4, "remaining": 3}


def test_provider_failure_sanitized_and_budget_charged(tmp_path):
    def fail(_):
        raise RuntimeError("sensitive provider error")

    app = application(fail, DailyBudget(tmp_path / "quota.sqlite3", limit=1))
    assert call(app, {"question": "filing"}) == ("503 Service Unavailable", {"error": "upstream_unavailable", "allowance": {"limit": 1, "remaining": 0}})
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
