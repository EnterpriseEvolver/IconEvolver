"""Synthetic passages and mocked Pinecone data plane only."""

from copy import deepcopy
import hashlib
import json
from types import SimpleNamespace

import pytest

from iconevolver.providers.pinecone_trademark import NAMESPACE
from iconevolver.services import guidance_integrity as gi
from iconevolver.services.trademark_corpus import SOURCE_URLS
from iconevolver.services.trademark_retrieval import validated_passages


@pytest.fixture
def approved():
    return {str(n): {"_id": str(n), "source_url": url, "chunk_text": "Synthetic passage",
                     "retrieved_at": "2026-12-21T00:00:00+00:00"}
            for n, url in enumerate(SOURCE_URLS)}


def test_backup_is_independent(tmp_path, approved, monkeypatch):
    file = tmp_path / "backup.json"
    file.write_text(json.dumps(list(approved.values())), encoding="utf8")
    monkeypatch.setattr(gi, "SNAPSHOT_SHA256", hashlib.sha256(file.read_bytes()).hexdigest())
    assert gi.trusted_records(file) == approved
    file.write_bytes(file.read_bytes() + b" ")
    with pytest.raises(gi.IntegrityError):
        gi.trusted_records(file)


@pytest.mark.parametrize("bad", ["_id", "source_url", "retrieved_at", "chunk_text"])
def test_unapproved_text_never_becomes_guidance(bad, approved):
    row = dict(approved["0"], _score=0.7)
    assert validated_passages(gi.verify_matches([row], approved))[0]["chunk_text"] == "Synthetic passage"
    row[bad] = "synthetic change"
    with pytest.raises(gi.IntegrityError):
        gi.verify_matches([row], approved)


def test_full_read_rejects_insertions_deletions_and_rewrites(approved):
    docs = deepcopy(approved)
    stats = {"namespaces": {NAMESPACE: {"vectorCount": len(docs)}}}

    def transport(host, path, key, body):
        if path == "/describe_index_stats":
            return stats
        assert path == f"/namespaces/{NAMESPACE}/documents/fetch"
        return {"documents": docs}

    index = SimpleNamespace(transport=transport, key="synthetic")
    assert gi.verify_namespace(index, "test", approved) == len(docs)
    stats["namespaces"][NAMESPACE]["vectorCount"] += 1
    with pytest.raises(gi.IntegrityError):
        gi.verify_namespace(index, "test", approved)
    stats["namespaces"][NAMESPACE]["vectorCount"] -= 1
    docs["0"]["chunk_text"] = "Rewritten synthetic passage"
    with pytest.raises(gi.IntegrityError):
        gi.verify_namespace(index, "test", approved)
    del docs["0"]
    with pytest.raises(gi.IntegrityError):
        gi.verify_namespace(index, "test", approved)
