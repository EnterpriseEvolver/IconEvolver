"""Narrow WSGI gateway for a fixed, public USPTO corpus on the Azure pilot."""

from datetime import datetime, timezone
from contextlib import closing
import json
import hmac
from ipaddress import ip_address, ip_network
import os
from pathlib import Path
import re
import sqlite3
from iconevolver.providers.pinecone_trademark import TrademarkIndex
from iconevolver.services.trademark_retrieval import (
    HEALTH_PATH, MAX_BODY, MAX_RESPONSE, PATH, question_text, validated_passages,
)

DAILY_LIMIT = 1000
NETWORK_LIMIT = 50


def client_network(environ):
    """Only the local Nginx proxy may supply the address. Ignore forwarding chains."""
    peer = ip_address(environ["REMOTE_ADDR"])
    if peer.is_loopback:
        peer = ip_address(environ["HTTP_X_ICONEVOLVER_CLIENT_IP"])
    if peer.version == 6 and peer.ipv4_mapped:
        peer = peer.ipv4_mapped
    prefix = 64 if peer.version == 6 else 32
    return ip_network((peer, prefix), strict=False).network_address.packed


class DailyBudget:
    """Reserve both counters in one SQLite transaction, even across workers."""

    def __init__(self, database, limit=DAILY_LIMIT, network_limit=NETWORK_LIMIT):
        self.database = database
        self.limit = limit
        self.network_limit = network_limit
        with closing(sqlite3.connect(database)) as connection, connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS daily_usage (day TEXT PRIMARY KEY, count INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS daily_salt (day TEXT PRIMARY KEY, salt BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS network_usage (
                    day TEXT NOT NULL, tag BLOB NOT NULL, count INTEGER NOT NULL,
                    PRIMARY KEY(day,tag)
                );
            """)

    @staticmethod
    def today():
        return datetime.now(timezone.utc).date().isoformat()

    def check(self, network, *, charge=False):
        with closing(sqlite3.connect(self.database, timeout=3)) as db, db:
            db.execute("PRAGMA secure_delete=ON")
            db.execute("BEGIN IMMEDIATE")
            day = self.today()
            if db.execute("SELECT 1 FROM daily_salt WHERE day < ?", (day,)).fetchone():
                db.execute("DELETE FROM network_usage WHERE day < ?", (day,))
                db.execute("DELETE FROM daily_salt WHERE day < ?", (day,))
            row = db.execute("SELECT count FROM daily_usage WHERE day=?", (day,)).fetchone()
            shared = max(0, self.limit - (row[0] if row else 0))
            left = self.network_limit
            salt = db.execute("SELECT salt FROM daily_salt WHERE day=?", (day,)).fetchone()
            if salt:
                tag = hmac.digest(salt[0], network, "sha256")
                row = db.execute("SELECT count FROM network_usage WHERE day=? AND tag=?", (day, tag)).fetchone()
                if row:
                    left = max(0, left - row[0])
            if charge and shared and left:
                db.execute("DELETE FROM daily_usage WHERE day < ?", (day,))
                if not salt:
                    key = os.urandom(32)
                    db.execute("INSERT INTO daily_salt VALUES (?, ?)", (day, key))
                    tag = hmac.digest(key, network, "sha256")
                db.execute("""INSERT INTO network_usage VALUES (?,?,1)
                           ON CONFLICT(day,tag) DO UPDATE SET count=count+1""", (day, tag))
                db.execute("""INSERT INTO daily_usage VALUES (?,1)
                           ON CONFLICT(day) DO UPDATE SET count=count+1""", (day,))
                return None
            return {"allowance": {"limit": self.limit, "remaining": shared},
                    "network": {"limit": self.network_limit, "remaining": left}}

    def allowance(self):
        return self.check(b"")["allowance"]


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
        try:
            network = client_network(environ)
        except (KeyError, ValueError, TypeError):
            return response(start_response, "503 Service Unavailable", {"error": "unavailable"})
        if path == HEALTH_PATH and method == "GET":
            try:
                return response(start_response, "200 OK", {"status": "ok", **budget.check(network)})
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
        except (ValueError, TypeError, UnicodeError, RecursionError):
            return response(start_response, "400 Bad Request", {"error": "invalid_question"})
        try:
            denied = budget.check(network, charge=True)
            if denied:
                reason = "daily_limit" if not denied["allowance"]["remaining"] else "network_limit"
                return response(start_response, "429 Too Many Requests", {"error": reason, **denied})
            passages = validated_passages(retrieve(question))
            return response(start_response, "200 OK", {"passages": passages, **budget.check(network)})
        except Exception:
            # Never disclose questions, provider response bodies or credentials.
            error = {"error": "upstream_unavailable"}
            try:
                error.update(budget.check(network))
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
    from iconevolver.services.guidance_integrity import trusted_records, verify_matches
    approved = trusted_records(os.environ["ICONEVOLVER_GUIDANCE_BACKUP"])

    def retrieve(question):
        return verify_matches(index.retrieve_from_host(host, question), approved)

    return application(retrieve, budget)
