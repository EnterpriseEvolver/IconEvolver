"""Verify a downloaded archive in memory. Never connect to or modify a running publisher."""

import argparse
import base64
from contextlib import closing
import ctypes
from ctypes import wintypes
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys
import zlib

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "deploy" / "community"))
from recovery import MAGIC, MAX_BYTES, validate
from iconevolver.community_server.store import CatalogStore
from iconevolver.services.guidance_integrity import SNAPSHOT_SHA256


def owner_key():
    """Unwrap only in the owner's Windows profile. Keep the key out of argv and logs."""
    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.c_void_p)]

    path = Path(os.environ["LOCALAPPDATA"]) / "IconEvolver/Backups/Community/owner-v1.dpapi"
    buf = ctypes.create_string_buffer(path.read_bytes())
    source = Blob(len(buf) - 1, ctypes.addressof(buf))
    result = Blob()
    if not ctypes.windll.crypt32.CryptUnprotectData(
            ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
        raise ValueError("Windows profile")
    try:
        return serialization.load_der_private_key(ctypes.string_at(result.data, result.size), password=None)
    finally:
        ctypes.memset(result.data, 0, result.size)
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(result.data))


def verify(raw, private, expected_guidance=SNAPSHOT_SHA256):
    if not raw.startswith(MAGIC) or len(raw) > MAX_BYTES or private.key_size != 3072:
        raise ValueError("format")
    end = len(MAGIC) + private.key_size // 8
    key = private.decrypt(raw[len(MAGIC):end], padding.OAEP(
        mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
    packed = AESGCM(key).decrypt(raw[end:end+12], raw[end+12:], MAGIC)
    stream = zlib.decompressobj()
    payload = json.loads(stream.decompress(packed, 2 * MAX_BYTES))
    if not stream.eof or stream.unused_data:
        raise ValueError("payload")
    catalog = base64.b64decode(payload["catalog"], validate=True)
    guidance = base64.b64decode(payload["guidance"], validate=True)
    if (len(catalog) > MAX_BYTES or sha256(catalog).hexdigest() != payload["catalog_sha256"]
            or sha256(guidance).hexdigest() != expected_guidance or payload["guidance_sha256"] != expected_guidance):
        raise ValueError("digest")
    with closing(sqlite3.connect(":memory:")) as db:
        db.deserialize(catalog)
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        if list(validate(db)) != payload["generation"]:
            raise ValueError("generation")
        desired, published, public = CatalogStore.snapshot(db)
    return catalog, guidance, public, (desired, published)


def compare(public):
    # Fetch only known public endpoints. No archive data is sent.
    from urllib.request import Request, build_opener
    from iconevolver.services.community import PILOT_CATALOG, PILOT_PORTAL, NoRedirect
    from iconevolver.services.community_pack import MAX_CATALOG
    client = build_opener(NoRedirect())
    with client.open(Request(PILOT_CATALOG, headers={"Cache-Control": "no-cache"}), timeout=12) as response:
        cloud = json.loads(response.read(MAX_CATALOG + 1))
    with client.open(PILOT_PORTAL + "/catalog-generation", timeout=12) as response:
        live = json.loads(response.read(32))
    if json.loads(public) != cloud or live != cloud["generation"]:
        raise ValueError("publication drift")


def offline_key(path, prompt):
    """Only accept encrypted PKCS#8 exports. No Windows key fallback."""
    with path.open("rb") as handle:
        encrypted = handle.read(8193)
    if not 0 < len(encrypted) <= 8192:
        raise ValueError("key size")
    password = prompt()
    if not password:
        raise ValueError("cancelled")
    return serialization.load_der_private_key(encrypted, password=password.encode("utf-8"))


def ask_password():
    # Avoid getpass fallback to echoed stdin on a non-interactive console.
    import tkinter as tk
    from tkinter import simpledialog
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        return simpledialog.askstring("IconEvolver | Verify offline key",
                                      "Enter the offline recovery passphrase to test the encrypted copy.",
                                      show="*", parent=root)
    finally:
        root.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--offline-key", type=Path, help="Use the password-encrypted PKCS#8 copy independently of Windows DPAPI")
    parser.add_argument("--compare-public", action="store_true")
    parser.add_argument("--extract", type=Path, help="New private staging directory only, never a live database")
    args = parser.parse_args()
    with args.archive.open("rb") as f:
        raw = f.read(MAX_BYTES + 1)
    private = offline_key(args.offline_key, ask_password) if args.offline_key else owner_key()
    database, guidance, public, gen = verify(raw, private)
    print("Verified encrypted archive SHA256", sha256(raw).hexdigest())
    print("Generation", gen, "visible listings", len(json.loads(public)["listings"]), "guidance", len(json.loads(guidance)))
    if args.compare_public:
        if gen[0] != gen[1]:
            raise ValueError("unpublished changes")
        compare(public)
        print("Public catalog and live generation match")
    if args.extract:
        args.extract.mkdir(mode=0o700, exist_ok=False)
        for name, data in (("catalog.sqlite3", database), ("guidance.json", guidance)):
            with (args.extract / name).open("xb") as f:
                f.write(data)
        print("Private staging files created. Review moderation and roles before use.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        raise SystemExit("Check failed: " + type(exc).__name__ + ". Review key, archive and publication state.") from None
