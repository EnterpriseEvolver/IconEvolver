"""Pinecone Documents API adapter for the dedicated trademark corpus."""

import json
import re
from iconevolver.credentials.store import valid_key
from iconevolver.discovery.network import PinnedHTTPS, public_address

INDEX = "iconevolver-trademark"
NAMESPACE = "uspto-guidance-v1"


class PineconeError(Exception):
    pass


def request(host, path, key, payload=None):
    if host != "api.pinecone.io" and not re.fullmatch(r"[a-z0-9-]+\.[a-z0-9.-]+\.pinecone\.io", host):
        raise PineconeError("Unexpected Pinecone index host.")
    conn = None
    try:
        conn = PinnedHTTPS(host, public_address(host), 30)
        conn.request("GET" if payload is None else "POST", path,
                     body=None if payload is None else json.dumps(payload).encode(),
                     headers={"Api-Key": valid_key(key), "Content-Type": "application/json",
                              "X-Pinecone-Api-Version": "2026-10"})
        response = conn.getresponse()
        if not 200 <= response.status < 300:
            raise PineconeError(f"Pinecone returned HTTP {response.status}. Check project access and index setup.")
        data = response.read(2_000_001)
        if len(data) > 2_000_000:
            raise PineconeError("Pinecone response exceeds limit.")
        return json.loads(data)
    except PineconeError:
        raise
    except Exception:
        raise PineconeError("Pinecone connection or response failed.") from None
    finally:
        if conn:
            conn.close()


class TrademarkIndex:
    def __init__(self, key, transport=request):
        self.key = valid_key(key)
        self.transport = transport

    def describe(self):
        return self.transport("api.pinecone.io", f"/indexes/{INDEX}", self.key)

    def check(self):
        listing = self.transport("api.pinecone.io", "/indexes", self.key)
        return next((item for item in listing.get("indexes", []) if item.get("name") == INDEX), None)

    def create(self):
        return self.transport("api.pinecone.io", "/indexes", self.key, {
            "name": INDEX,
            "schema": {"fields": {"chunk_text": {"type": "string", "embed": {},
                                                   "full_text_search": {"language": "en"}}}},
        })

    def _host(self):
        info = self.describe()
        if not info.get("status", {}).get("ready"):
            raise PineconeError("Index is still initializing. Try again when it is ready.")
        return info["host"]

    def upsert(self, records):
        host = self._host()
        total = 0
        for start in range(0, len(records), 50):
            batch = records[start:start + 50]
            result = self.transport(host, f"/namespaces/{NAMESPACE}/documents/upsert", self.key,
                                    {"documents": batch})
            count = result.get("upserted_count", result.get("upsertedCount"))
            if count != len(batch):
                raise PineconeError("Pinecone did not confirm the complete batch.")
            total += count
        return total

    def retrieve(self, question):
        return self.retrieve_from_host(self._host(), question)

    def retrieve_from_host(self, host, question):
        """Data-plane-only retrieval with a configured index host."""
        result = self.transport(host, f"/namespaces/{NAMESPACE}/documents/search", self.key, {
            "top_k": 5, "score_by": [{"type": "embed", "fields": ["chunk_text"], "query": question}],
            "include_fields": ["chunk_text", "source_url", "retrieved_at"],
        })
        return result.get("matches", [])
