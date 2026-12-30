"""Independent, reviewed digest of the public USPTO guidance, outside the index."""

import hashlib
import json
from pathlib import Path

from iconevolver.services.trademark_corpus import SOURCE_URLS

# Change only after an independent source review and an offline restore rehearsal.
SNAPSHOT_SHA256 = "34a74f1033636854cd44a5d16a16030405d27bb96e09527b572c1de095782956"
FIELDS = ("_id", "source_url", "chunk_text", "retrieved_at")


class IntegrityError(ValueError):
    """Never include unverified document contents in diagnostics."""


def trusted_records(path):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != SNAPSHOT_SHA256:
        raise IntegrityError("Local guidance digest mismatch.")
    records = json.loads(raw)
    trusted = {row["_id"]: row for row in records}
    if len(trusted) != len(records) or {r["source_url"] for r in records} != set(SOURCE_URLS):
        raise IntegrityError("Incomplete source coverage.")
    return trusted


def verify_matches(matches, trusted):
    if not isinstance(matches, list) or len(matches) > 5:
        raise IntegrityError("Unexpected search response.")
    seen = set()
    for row in matches:
        if not isinstance(row, dict) or not isinstance(row.get("_id"), str):
            raise IntegrityError("Missing document ID.")
        expected = trusted.get(row["_id"])
        if (not expected or row["_id"] in seen or any(row.get(k) != expected[k] for k in FIELDS)):
            raise IntegrityError("Unexpected guidance passage.")
        seen.add(row["_id"])
    return matches


def verify_namespace(index, host, trusted):
    """A filtered read plus an independent count catches unknown source URLs too."""
    from iconevolver.providers.pinecone_trademark import NAMESPACE

    totals = index.transport(host, "/describe_index_stats", index.key, {})
    count = totals["namespaces"][NAMESPACE]["vectorCount"]
    result = index.transport(host, f"/namespaces/{NAMESPACE}/documents/fetch", index.key, {
        "filter": {"source_url": {"$in": list(SOURCE_URLS)}}, "limit": len(trusted) + 1,
    })
    docs = result.get("documents")
    if (set(totals["namespaces"]) != {NAMESPACE} or result.get("pagination")
            or count != len(trusted) or docs != trusted):
        raise IntegrityError("Remote guidance differs from the approved snapshot.")
    return count
