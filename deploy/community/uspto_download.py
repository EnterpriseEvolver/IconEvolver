"""Operator-only Open Data Portal inventory. Download missing XML in a private staging folder."""
from argparse import ArgumentParser
from getpass import getpass
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from zipfile import BadZipFile

from deploy.community.uspto_inventory import catalog_rows, inspect_zip, MAX_ZIP
from deploy.community.uspto_index_pilot import ANNUAL, DAILY

API = "https://api.uspto.gov/api/v1/datasets/products/"
PRODUCTS = ("TRTYRAP", "TRTDXFAP")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(product, filename, key, output, limit):
    if product not in PRODUCTS or (filename and not (DAILY.fullmatch(filename) or ANNUAL.fullmatch(filename))):
        raise ValueError("unexpected file or source")
    url = API + ("files/" + product + "/" + filename if filename else product)
    opener = build_opener(ProxyHandler({}), NoRedirect())
    request = Request(url, headers={"X-API-KEY": key, "User-Agent": "IconEvolver-USPTO-inventory/1"})
    try:
        response = opener.open(request, timeout=30)
    except HTTPError as err:
        if not filename or err.code not in (301, 302, 303, 307, 308):
            raise
        location = err.headers.get("Location", "")
        parsed = urlsplit(location)
        if (parsed.scheme != "https" or parsed.hostname not in {"api.uspto.gov", "data.uspto.gov",
                "bulkdata.uspto.gov", "downloads.uspto.gov", "bulkdata-cdn.uspto.gov", "bulkdata-api.uspto.gov"}
                or parsed.port not in (None, 443) or parsed.username is not None or parsed.fragment
                or len(location) > 9000 or key in location):
            raise ValueError("unexpected redirect")
        response = opener.open(Request(location), timeout=30)
    started = time.monotonic()
    size = 0
    with response:
        if response.status != 200:
            raise ValueError("unexpected status")
        while chunk := response.read(131072):
            size += len(chunk)
            if size > limit or time.monotonic() - started > 240:
                raise ValueError("size or time exceeded")
            output.write(chunk)
    return size


def inventory(key):
    from io import BytesIO
    catalog = {}
    for product in PRODUCTS:
        body = BytesIO()
        fetch(product, "", key, body, 8 * 1024**2)
        obj = json.loads(body.getvalue())
        item = obj.get("bulkDataProductBag", [obj])[0]
        if item["productIdentifier"] != product:
            raise ValueError("product mismatch")
        for name, entry in catalog_rows(obj).items():
            if bool(ANNUAL.fullmatch(name)) != (product == PRODUCTS[0]):
                raise ValueError("unexpected product files")
            if name in catalog:
                raise ValueError("product overlap requires review")
            catalog[name] = dict(entry, product=product)
    if not any(ANNUAL.fullmatch(f) for f in catalog) or not any(DAILY.fullmatch(f) for f in catalog):
        raise ValueError("missing feed")
    return catalog


def portal_inventory(path):
    """Validate the reviewed browser inventory, including the last part and size bounds."""
    if path.stat().st_size > 8 * 1024**2:
        raise ValueError("oversized manifest")
    raw = json.loads(path.read_text(encoding="utf8"))
    rows = {}
    for name, record in raw.items():
        if not (DAILY.fullmatch(name) or ANNUAL.fullmatch(name)):
            raise ValueError("unknown catalog name")
        size = record["bytes"]
        if type(size) is not int or not 0 < size <= MAX_ZIP:
            raise ValueError("unexpected catalog size")
        product = PRODUCTS[0] if ANNUAL.fullmatch(name) else PRODUCTS[1]
        rows[name] = {"product": product, "bytes": size}
    if not rows:
        raise ValueError("empty manifest")
    return rows


def missing(folder, rows, existing=None):
    """Reuse verified files without copying them or trusting a filename alone."""
    queue = {}
    for name, info in rows.items():
        if not (ANNUAL.fullmatch(name) or DAILY.fullmatch(name)):
            raise ValueError("unsafe catalog filename")
        for root in (folder, existing):
            if root and (root / name).is_file():
                inspect_zip(root / name, info["bytes"])
                break
        else:
            queue[name] = info
    return queue


def stage_one(dest, info, key):
    """Retry only interrupted reads and transient upstream errors; never log URLs or headers."""
    for attempt in range(4):
        try:
            with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
                part = Path(tmp) / dest.name
                with part.open("xb") as out:
                    got = fetch(info["product"], dest.name, key, out, info["bytes"])
                    if got < info["bytes"]:
                        raise http.client.IncompleteRead(b"")
                inspect_zip(part, info["bytes"])
                # Windows rename fails if the target exists; POSIX rename would replace it.
                if os.name == "nt":
                    os.rename(part, dest)
                else:
                    os.link(part, dest)
                return
        except (URLError, http.client.IncompleteRead, TimeoutError, ConnectionError) as exc:
            if attempt == 3 or (isinstance(exc, HTTPError) and exc.code not in (502, 503, 504)):
                raise
            delay = 15 * (2 ** attempt)
            print("Interrupted", dest.name, "retry in", delay, "seconds", flush=True)
            time.sleep(delay)


def stage(folder, rows, key):
    # Process only names returned by the official catalog. No generated download URLs for missing dates.
    folder.mkdir(exist_ok=True, parents=True)
    if len(rows) > 1800 or sum(row["bytes"] for row in rows.values()) > 64 * 1024**3:
        raise ValueError("review catalog before large import")
    free_floor = 100 * 1024**3
    if shutil.disk_usage(folder).free < free_floor + sum(info["bytes"] for info in rows.values()):
        raise ValueError("insufficient space")
    def priority(name):
        if DAILY.fullmatch(name):
            return 0, -int(name[3:9])
        return 1, int(name.rsplit("-", 1)[1][:-4])

    for name in sorted(rows, key=priority):
        info = rows[name]
        dest = folder / name
        if dest.exists():
            inspect_zip(dest, info["bytes"])
            continue
        if shutil.disk_usage(folder).free < free_floor + info["bytes"]:
            raise ValueError("insufficient space")
        stage_one(dest, info, key)
        print("Staged", name, flush=True)
        time.sleep(2)


def main():
    ap = ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--existing", type=Path, help="Additional directory of previously downloaded ZIPs")
    ap.add_argument("--portal-inventory", type=Path, help="Reviewed Open Data Portal directory export")
    ap.add_argument("--masked", action="store_true", help="Read once in a masked desktop window")
    a = ap.parse_args()
    if a.masked:
        from tkinter import Tk, simpledialog
        root = Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        try:
            key = simpledialog.askstring("IconEvolver | USPTO inventory", "Open Data Portal API key for this run only.\n"
                "Reads the application file catalogs and stages missing ZIPs locally.\n"
                "Cancel to stop. No key is saved.", show="*", parent=root)
        finally:
            root.destroy()
    else:
        if not sys.stdin.isatty():
            raise SystemExit("Use a local terminal or --masked.")
        key = getpass("One-run USPTO Open Data Portal key: ")
    if not key or not re.fullmatch(r"[!-~]{12,244}", key.strip()):
        raise SystemExit("Canceled or invalid entry.")
    key = key.strip()
    rows = portal_inventory(a.portal_inventory) if a.portal_inventory else inventory(key)
    a.folder.mkdir(parents=True, exist_ok=True)
    dest = a.folder / ("inventory-" + str(time.time_ns()) + ".json")
    with dest.open("x", encoding="utf8") as out:
        json.dump(rows, out, indent=2, sort_keys=True)
    print("Catalog", dest.name, "annual", sum(bool(ANNUAL.fullmatch(x)) for x in rows),
          "daily", sum(bool(DAILY.fullmatch(x)) for x in rows),
          "total ZIP bytes", sum(i["bytes"] for i in rows.values()), flush=True)
    if a.download:
        queue = missing(a.folder, rows, a.existing)
        print("Missing ZIPs", len(queue), "bytes", sum(i["bytes"] for i in queue.values()), flush=True)
        stage(a.folder, queue, key)


if __name__ == "__main__":
    try:
        main()
    except HTTPError as error:
        raise SystemExit(f"USPTO HTTP {error.code}. Check access and rate limits before resuming.") from None
    except (KeyError, IndexError, TypeError, ValueError, BadZipFile, OSError, URLError, http.client.HTTPException) as error:
        reason = str(error) if type(error) is ValueError and str(error) in {
            "unexpected redirect", "catalog size differs", "unexpected member", "product mismatch",
            "truncated inventory", "invalid size or oversized ZIP", "unexpected product files",
            "no application XML archives in catalog", "duplicate filename; review reissues",
            "review catalog before large import", "size or time exceeded", "insufficient space"
        } else type(error).__name__
        raise SystemExit(f"Stopped ({reason}). Check catalog and ZIPs before retrying.") from None
