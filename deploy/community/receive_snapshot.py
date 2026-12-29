"""Short-lived loopback staging. Only preapproved 4 MiB blocks, in order, can be written."""
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path

CHUNK = 4 * 1024 * 1024


class Receive(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        self.connection.settimeout(45)
        target = Path("incoming.gz")
        offset = target.stat().st_size if target.exists() else 0
        size, hashes = self.server.inventory
        if (self.path != "/api/trademark/v1/stage" or offset >= size or offset % CHUNK
                or self.headers.get("Transfer-Encoding")
                or self.headers.get("Content-Length") != str(min(CHUNK, size - offset))):
            self.send_error(400)
            return
        data = self.rfile.read(min(CHUNK, size - offset))
        if hashlib.sha256(data).hexdigest() != hashes[offset // CHUNK]:
            self.send_error(403)
            return
        with target.open("ab") as f:
            f.write(data)
        self.send_response(204)
        self.end_headers()


if __name__ == "__main__":
    with HTTPServer(("127.0.0.1", 8085), Receive) as server:
        server.inventory = json.loads(Path("blocks.json").read_text())
        server.serve_forever()
