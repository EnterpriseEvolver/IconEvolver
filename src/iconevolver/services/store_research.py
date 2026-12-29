"""Opt-in software catalog leads. Keep these separate from trademark scores."""
from dataclasses import dataclass
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import urlencode

from iconevolver.domain.intent import bounded_text
from iconevolver.services.name_research import fetch_json


@dataclass(frozen=True)
class Listing:
    title: str
    publisher: str
    url: str


def store_term(name):
    term = bounded_text(name, 120)
    if not any(c.isalnum() for c in term) or not term.isprintable():
        raise ValueError("Enter a name containing letters or digits.")
    return term


def play_url(name):
    return "https://play.google.com/store/search?" + urlencode({"q": store_term(name), "c": "apps"})


def microsoft_url(name):
    return "ms-windows-store://search/?" + urlencode({"query": store_term(name)}).replace("+", "%20")


def apple(name, transport=fetch_json):
    results = {}
    for kind in ("software", "iPadSoftware", "desktopSoftware"):
        params = urlencode({"term": store_term(name), "country": "US", "media": "software",
                            "entity": kind, "limit": 10})
        code, data = transport("https://itunes.apple.com/search?" + params)
        if code != 200 or not isinstance(data, dict) or not isinstance(data.get("results"), list):
            raise ValueError("Apple search unavailable")
        entries = data["results"]
        if data.get("resultCount") != len(entries) or len(entries) > 10:
            raise ValueError("incomplete response")
        for entry in entries:
            if (not isinstance(entry, dict) or type(entry.get("trackId")) is not int
                    or not 0 < entry["trackId"] < 10**17):
                raise ValueError("invalid listing")
            title = bounded_text(entry.get("trackName"), 256)
            publisher = bounded_text(entry.get("sellerName") or entry.get("artistName"), 256)
            app_id = entry["trackId"]
            results[app_id] = Listing(title, publisher, f"https://apps.apple.com/us/app/id{app_id}")
    return tuple(results.values())


def microsoft(name, run=subprocess.run):
    term = store_term(name)
    if term.startswith(("-", "/")):
        raise ValueError("unsupported command argument")
    # Use only the installed Windows app execution alias. Never agree to source terms for the user.
    cli = Path(os.environ["LOCALAPPDATA"]) / "Microsoft/WindowsApps/winget.exe"
    result = run([str(cli), "search", "--source", "msstore", "--name", term,
                  "--count", "15", "--disable-interactivity"], shell=False,
                 stdin=subprocess.DEVNULL, capture_output=True, timeout=18,
                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode or len(result.stdout) > 65536:
        raise ValueError("Microsoft Store unavailable")
    listings = []
    for line in result.stdout.decode("utf-8-sig").splitlines():
        match = re.fullmatch(r"\s*(.+?)\s+([A-Z0-9]{12})\s+.+", line)
        if match:
            title, product = match.groups()
            listings.append(Listing(bounded_text(title, 256), "", "https://apps.microsoft.com/detail/" + product))
    if not listings or len(listings) > 15:
        raise ValueError("no verified Microsoft rows")
    return tuple(listings)
