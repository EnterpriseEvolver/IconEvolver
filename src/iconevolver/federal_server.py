"""Loopback-only, single-worker exact wording search behind the Community HTTPS proxy."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import sqlite3
from datetime import date

from iconevolver.services.federal_snapshot import search


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, result):
        content = json.dumps(result, ensure_ascii=True).encode("ascii")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self):
        self.connection.settimeout(5)
        length = self.headers.get("Content-Length", "")
        if (self.path != "/api/trademark/v1/exact" or self.headers.get("Transfer-Encoding")
                or self.headers.get_content_type() != "application/json"
                or not length.isdecimal() or not 0 < int(length) <= 2048):
            return self.reply(400, {})
        try:
            name = json.loads(self.rfile.read(int(length)))
            day = date.today()
            if day != self.server.day:
                self.server.day, self.server.remaining = day, 5000
            if self.server.remaining <= 0:
                return self.reply(429, {})
            self.server.remaining -= 1
            data = search(self.server.index, name)
        except (ValueError, RecursionError):
            return self.reply(400, {})
        except (OSError, sqlite3.Error, TypeError):
            return self.reply(503, {})
        self.reply(200, data)


if __name__ == "__main__":
    with HTTPServer(("127.0.0.1", 8084), Handler) as service:
        service.index = Path("/var/lib/iconevolver-federal/current.db")
        service.day = None
        service.serve_forever()
