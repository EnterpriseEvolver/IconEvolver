"""Narrow WSGI gateway for a fixed, public USPTO corpus on the Azure pilot."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sqlite3
from iconevolver.providers.pinecone_trademark import TrademarkIndex
from iconevolver.services.trademark_retrieval import (
    HEALTH_PATH, MAX_BODY, MAX_RESPONSE, PATH, question_text, validated_passages,
)

DAILY_LIMIT = 100


class DailyBudget:
    """Atomically reserve a small daily request allowance, including failed calls."""

    def __init__(self, database, limit=DAILY_LIMIT):
        self.database = database
        self.limit = limit
        with sqlite3.connect(database) as connection:
            connection.execute("CREATE TABLE IF NOT EXISTS daily_usage (day TEXT PRIMARY KEY, count INTEGER NOT NULL)")

    def reserve(self):
        day = datetime.now(timezone.utc).date().isoformat()
        with sqlite3.connect(self.database, timeout=3) as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("DELETE FROM daily_usage WHERE day < ?", (day,))
            cursor = connection.execute(
                "INSERT INTO daily_usage VALUES (?, 1) ON CONFLICT(day) DO UPDATE SET count=count+1 WHERE count<?",
                (day, self.limit),
            )
            return cursor.rowcount == 1

    def allowance(self):
        day = datetime.now(timezone.utc).date().isoformat()
        with sqlite3.connect(self.database, timeout=3) as connection:
            row = connection.execute("SELECT count FROM daily_usage WHERE day=?", (day,)).fetchone()
        return {"limit": self.limit, "remaining": max(0, self.limit - (row[0] if row else 0))}


def response(start_response, status, value):
    body = json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")
    if len(body) > MAX_RESPONSE:
        status, body = "502 Bad Gateway", b'{"error":"upstream_unavailable"}'
    start_response(status, [("Content-Type", "application/json"), ("Content-Length", str(len(body))),
                            ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff")])
    return [body]


def application(retrieve, budget):
    def app(environ, start_response):
        path, method = environ.get("PATH_INFO"), environ.get("REQUEST_METHOD")
        if path == HEALTH_PATH and method == "GET":
            try:
                return response(start_response, "200 OK", {"status": "ok", "allowance": budget.allowance()})
            except sqlite3.Error:
                return response(start_response, "503 Service Unavailable", {"error": "upstream_unavailable"})
        if path != PATH:
            return response(start_response, "404 Not Found", {"error": "not_found"})
        if method != "POST":
            return response(start_response, "405 Method Not Allowed", {"error": "method_not_allowed"})
        try:
            length = int(environ.get("CONTENT_LENGTH") or 0)
            if (not 0 < length <= MAX_BODY or environ.get("QUERY_STRING")
                    or environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip() != "application/json"):
                raise ValueError
            payload = json.loads(environ["wsgi.input"].read(length))
            if not isinstance(payload, dict) or set(payload) != {"question"}:
                raise ValueError
            question = question_text(payload["question"])
        except (ValueError, TypeError, UnicodeError):
            return response(start_response, "400 Bad Request", {"error": "invalid_question"})
        try:
            if not budget.reserve():
                return response(start_response, "429 Too Many Requests", {"error": "daily_limit", "allowance": budget.allowance()})
            passages = validated_passages(retrieve(question))
            return response(start_response, "200 OK", {"passages": passages, "allowance": budget.allowance()})
        except Exception:
            # Never disclose questions, provider response bodies or credentials.
            error = {"error": "upstream_unavailable"}
            try:
                error["allowance"] = budget.allowance()
            except sqlite3.Error:
                pass
            return response(start_response, "503 Service Unavailable", error)
    return app


def create_app():
    host = os.environ["ICONEVOLVER_PINECONE_HOST"]
    if not re.fullmatch(r"[a-z0-9-]+\.[a-z0-9.-]+\.pinecone\.io", host):
        raise ValueError("Invalid configured Pinecone host.")
    key = (Path(os.environ["CREDENTIALS_DIRECTORY"]) / "pinecone-key").read_text().strip()
    index = TrademarkIndex(key)
    budget = DailyBudget(os.environ["ICONEVOLVER_TRADEMARK_BUDGET_DB"])
    return application(lambda question: index.retrieve_from_host(host, question), budget)
