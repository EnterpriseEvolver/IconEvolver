"""Explicit opt-in live discovery: python -m iconpress SEARCH --live."""

import argparse
from dataclasses import asdict
import json
import sys

from iconpress.discovery.openverse import DiscoveryError, OpenverseClient


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Search unverified Openverse metadata; no image downloads or AI calls.")
    parser.add_argument("query")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--live", action="store_true", help="allow a free live Openverse request")
    args = parser.parse_args(argv)
    if not args.live:
        parser.error("Pass --live to allow a network request.")
    try:
        results = OpenverseClient().search(args.query, args.limit)
    except (DiscoveryError, ValueError) as exc:
        print(f"Search failed: {exc}", file=sys.stderr)
        return 1
    data = asdict(results)
    data["message"] = "No results found. Try another keyword." if not results.assets else "Discovery claims only; source verification and eligibility are pending M2."
    print(json.dumps(data, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
