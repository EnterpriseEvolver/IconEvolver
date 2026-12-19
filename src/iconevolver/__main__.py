"""Explicit opt-in live discovery: python -m iconevolver SEARCH --live."""

import argparse
from dataclasses import asdict
import json
import sys

from iconevolver.discovery.openverse import DiscoveryError, OpenverseClient
from iconevolver.discovery.commons import CommonsVerifier
from iconevolver.domain.verification import Preferences
from iconevolver.policy.engine import Policy, evaluate


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Search unverified Openverse metadata; no image downloads or AI calls.")
    parser.add_argument("query")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--live", action="store_true", help="allow a free live Openverse request")
    parser.add_argument("--source", choices=["wikimedia"])
    parser.add_argument("--verify", action="store_true", help="corroborate Commons files and evaluate policy")
    parser.add_argument("--use", choices=["private", "noncommercial", "commercial", "brand"], default="private")
    parser.add_argument("--software-license", default="unspecified")
    parser.add_argument("--accept-credit", action="store_true")
    parser.add_argument("--accept-share-alike", action="store_true")
    args = parser.parse_args(argv)
    if not args.live:
        parser.error("Pass --live to allow a network request.")
    try:
        preferences = Preferences(args.use, args.software_license, args.accept_credit, args.accept_share_alike)
        client = OpenverseClient()
        results = client.search(args.query, args.limit, source=args.source) if args.source else client.search(args.query, args.limit)
    except (DiscoveryError, ValueError) as exc:
        print(f"Search failed: {exc}", file=sys.stderr)
        return 1
    data = asdict(results)
    data["message"] = "No results found. Try another keyword." if not results.assets else "Unverified discovery claims; use --verify for source corroboration and policy classification."
    if args.verify:
        policy, verifier = Policy.load(), CommonsVerifier()
        records = []
        counts = {"eligible": 0, "review": 0, "blocked": 0}
        for asset in results.assets:
            evidence = verifier.verify(asset)
            decision = evaluate(asset, evidence, preferences, policy)
            counts[decision.status] += 1
            records.append({"asset": asdict(asset), "evidence": asdict(evidence), "decision": asdict(decision)})
        data.update(records=records, counts=counts, preferences=asdict(preferences),
                    policy_version="0.4.1" if policy.validated() else None)
        if results.assets:
            data["message"] = "Policy classification based on source metadata; not ownership or trademark clearance."
    print(json.dumps(data, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
