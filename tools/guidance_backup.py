"""Read-only audit and explicit, operator-led recovery of the public guidance index."""

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from iconevolver.services.guidance_integrity import trusted_records, verify_namespace
from iconevolver.providers.pinecone_trademark import TrademarkIndex, INDEX, NAMESPACE


def restore(index, records):
    # No delete or implicit cleanup. Unexpected records require a separate review.
    if index.upsert(list(records.values())) != len(records):
        raise ValueError("Restore incomplete.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["offline", "verify", "restore"])
    parser.add_argument("file", type=Path)
    parser.add_argument("--confirm-target")
    args = parser.parse_args()
    rows = trusted_records(args.file)
    if args.action == "offline":
        print("Verified approved backup:", len(rows))
        return
    from iconevolver.clients.windows.trademark_setup import saved_key
    index = TrademarkIndex(saved_key())
    if args.action == "restore":
        if args.confirm_target != f"{INDEX}/{NAMESPACE}":
            parser.error("Confirm the expected index and namespace to write the approved records.")
        restore(index, rows)
        print("Restore submitted. Wait for indexing, then run verify.")
        return
    print("Verified remote records:", verify_namespace(index, index._host(), rows))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        raise SystemExit(f"Guidance operation failed ({type(error).__name__}). Check access and integrity.") from None
