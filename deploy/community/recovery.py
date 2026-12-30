"""Offline-verifiable Community recovery, plus fixed status events for Azure Monitor."""

import base64
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import sys
import tempfile
import urllib.request
import zlib

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

CATALOG = Path("/var/lib/iconpress-community/catalog.sqlite3")
GUIDANCE = Path("/opt/iconevolver-trademark/guidance.json")
HERE = Path(__file__).resolve().parent
MAX_BYTES = 12 * 1024 * 1024
MAGIC = b"IECAT001"
REQUIRED = {"listings", "generations", "moderators", "audit"}


def validate(db):
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("integrity")
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("relations")
    names = {v[0] for v in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if names != REQUIRED:
        raise ValueError("schema")
    desired, published = db.execute("SELECT desired,published FROM generations WHERE singleton=1").fetchone()
    if not 1 <= published <= desired:
        raise ValueError("generation")
    return desired, published


def snapshot(path):
    with closing(sqlite3.connect(path.resolve(strict=True).as_uri()+"?mode=ro", uri=True, timeout=5)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        if db.execute("PRAGMA page_count").fetchone()[0] * db.execute("PRAGMA page_size").fetchone()[0] > MAX_BYTES:
            raise ValueError("size")
        with tempfile.TemporaryDirectory() as stage:
            target = Path(stage) / "catalog.sqlite3"
            with closing(sqlite3.connect(target)) as clone:
                db.backup(clone, pages=128)
                clone.execute("PRAGMA trusted_schema=OFF")
                clone.execute("PRAGMA journal_mode=DELETE")
                clone.execute("VACUUM")
                gen = validate(clone)
            data = target.read_bytes()
            if len(data) > MAX_BYTES:
                raise ValueError("size")
            return data, gen


def package(public, source, guidance, expected):
    guidance_bytes = guidance.read_bytes()
    if hashlib.sha256(guidance_bytes).hexdigest() != expected:
        raise ValueError("guidance")
    raw, gen = snapshot(source)
    payload = {"catalog": base64.b64encode(raw).decode(), "guidance": base64.b64encode(guidance_bytes).decode(),
               "created_utc": datetime.now(timezone.utc).isoformat(), "generation": gen,
               "catalog_sha256": hashlib.sha256(raw).hexdigest(), "guidance_sha256": expected}
    packed = zlib.compress(json.dumps(payload).encode(), level=4)
    key = AESGCM.generate_key(bit_length=256)
    pub = serialization.load_der_public_key(public)
    if pub.key_size != 3072:
        raise ValueError("key")
    wrapped = pub.encrypt(key, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),
                                            algorithm=hashes.SHA256(), label=None))
    nonce = os.urandom(12)
    encrypted = MAGIC + wrapped + nonce + AESGCM(key).encrypt(nonce, packed, MAGIC)
    if len(encrypted) > MAX_BYTES:
        raise ValueError("archive size")
    return encrypted, gen


class RejectRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def upload(account, path, data):
    if not re.fullmatch("ievalt[a-f0-9]{10}", account):
        raise ValueError("account")
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), RejectRedirect())
    imds = ("http://169.254.169.254/metadata/identity/oauth2/token?"
            "api-version=2018-02-01&resource=https%3A%2F%2Fstorage.azure.com%2F")
    with client.open(urllib.request.Request(imds, headers={"Metadata": "true"}), timeout=8) as r:
        token = json.loads(r.read(48000))["access_token"]
    name = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(8)
    endpoint = f"https://{account}.blob.core.windows.net/recovery/{path}/{name}.bin"
    req = urllib.request.Request(endpoint, method="PUT", data=data, headers={
        "Authorization": "Bearer " + token, "x-ms-version": "2023-11-03", "x-ms-blob-type": "BlockBlob",
        "Content-Type": "application/octet-stream", "If-None-Match": "*",
    })
    with client.open(req, timeout=35) as response:
        if response.status != 201 or response.headers.get('x-ms-request-server-encrypted') != "true":
            raise ValueError("storage")
    return name


def main(action):
    account = (HERE / "account").read_text().strip()
    if action == "backup":
        data, gen = package((HERE / "public.der").read_bytes(), CATALOG, GUIDANCE,
                            (HERE / "guidance.sha256").read_text().strip())
        name = upload(account, "catalog", data)
        print("Archive", name, "bytes", len(data), "generation", gen, "sha256", hashlib.sha256(data).hexdigest())
    elif action in {"guidance-ok", "guidance-fail", "backup-fail", "drill-fail", "drill-ok"}:
        upload(account, action, b"1")
        print("Published health marker", action)
    else:
        raise ValueError("operation")


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except Exception as exc:
        print("Recovery operation failed", type(exc).__name__, getattr(exc, "code", ""))
        raise SystemExit(1) from None
