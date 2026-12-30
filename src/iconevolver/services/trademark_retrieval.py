"""Shared bounds and response validation for hosted trademark research."""

import math
from iconevolver.domain.intent import bounded_text
from iconevolver.services.trademark_corpus import SOURCE_URLS

HOST = "enterpriseevolver-iconevolver-community.eastus.cloudapp.azure.com"
PATH = "/api/trademark/v1/search"
HEALTH_PATH = "/api/trademark/v1/health"
MAX_BODY = 12_000
MAX_RESPONSE = 100_000
MAX_QUESTION = 2000
MAX_RESULTS = 5


class RetrievalError(Exception):
    """An actionable, credential-free retrieval error."""


def validated_allowance(value):
    if not isinstance(value, dict):
        return None
    limit, remaining = value.get("limit"), value.get("remaining")
    if type(limit) is int and type(remaining) is int and 0 < limit <= 1_000_000 and 0 <= remaining <= limit:
        result = {"limit": limit, "remaining": remaining}
        local = value.get("network")
        if isinstance(local, dict):
            cap, left = local.get("limit"), local.get("remaining")
            if type(cap) is int and type(left) is int and 0 < cap <= 1_000_000 and 0 <= left <= cap:
                result["network"] = {"limit": cap, "remaining": left}
        return result
    return None


def question_text(value):
    return bounded_text(value, MAX_QUESTION)


def validated_passages(records):
    if not isinstance(records, list):
        raise RetrievalError("Trademark service returned an invalid response.")
    passages = []
    for record in records[:MAX_RESULTS]:
        if not isinstance(record, dict):
            continue
        url, text = record.get("source_url"), record.get("chunk_text")
        if url not in SOURCE_URLS or not isinstance(text, str) or not text.strip():
            continue
        passage = {"source_url": url, "chunk_text": text[:4000]}
        for field in ("_id", "retrieved_at"):
            if isinstance(record.get(field), str):
                passage[field] = record[field][:128]
        score = record.get("_score")
        if type(score) in (int, float) and math.isfinite(score):
            passage["_score"] = score
        passages.append(passage)
    return passages
