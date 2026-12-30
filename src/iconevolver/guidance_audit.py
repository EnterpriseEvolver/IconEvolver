"""Scheduled read-only verification. Log only counts and bounded result codes."""

import os
from pathlib import Path
from iconevolver.providers.pinecone_trademark import TrademarkIndex
from iconevolver.services.guidance_integrity import IntegrityError, trusted_records, verify_namespace


def main():
    try:
        approved = trusted_records(os.environ["ICONEVOLVER_GUIDANCE_BACKUP"])
        key = (Path(os.environ["CREDENTIALS_DIRECTORY"]) / "pinecone-key").read_text().strip()
        index = TrademarkIndex(key)
        count = verify_namespace(index, os.environ["ICONEVOLVER_PINECONE_HOST"], approved)
    except IntegrityError:
        print("Guidance integrity mismatch. Review the protected backup before recovery.")
        return 2
    except Exception:
        print("Guidance integrity check unavailable. Inspect access, limits and provider health.")
        return 1
    print("Verified guidance documents:", count)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
