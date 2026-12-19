"""Bounded inert diagnostics. Never copy SDK exception reprs or image payloads."""

import re
import unicodedata
from urllib.parse import quote

REDACTED = "[REDACTED]"


def masked_diagnostic(value, secrets=(), depth=0):
    if depth > 10:
        return "[OMITTED: depth limit]"
    if isinstance(value, dict):
        result = {}
        for name, item in list(value.items())[:40]:
            name = masked_diagnostic(str(name), secrets, depth + 1)
            normalized = re.sub(r"[^a-z0-9]", "", name.lower())
            if normalized not in {"maxoutputtokens", "maxtokens"} and any(word in normalized for word in ("authorization", "apikey", "secret", "password", "cookie", "token", "clientid", "connectingip", "forwardedfor", "realip")):
                result[name] = REDACTED
            elif normalized in {"data", "inlinedata", "contents", "prompt", "editprompt", "text", "metadata", "consumer", "project", "projectid", "subject"}:
                result[name] = "[OMITTED]"
            else:
                result[name] = masked_diagnostic(item, secrets, depth + 1)
        return result
    if isinstance(value, (list, tuple)):
        return [masked_diagnostic(item, secrets, depth + 1) for item in value[:12]]
    if isinstance(value, str):
        # Redact before truncating so a long echoed key cannot leave a partial key.
        for secret in secrets:
            if secret:
                for representation in (secret, quote(secret, safe="")):
                    value = value.replace(representation, REDACTED)
        value = value[:8192]
        value = re.sub(r"(?i)Bearer\s+[^\s\"',;]+", "Bearer " + REDACTED, value)
        value = re.sub(r"(?i)((?:api[_-]?key|key|token|secret|password|authorization|cookie)\s*[=:]\s*)[^\s&,;\"']+", r"\1" + REDACTED, value)
        value = re.sub(r"AIza[0-9A-Za-z_-]+", REDACTED, value)
        value = re.sub(r"[A-Za-z0-9+/_-]{64,}={0,2}", "[OMITTED: encoded data]", value)
        value = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", REDACTED, value)
        value = re.sub(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", REDACTED, value)
        value = re.sub(r"(?i)projects/[A-Za-z0-9_.:-]+", "projects/" + REDACTED, value)
        return "".join(c for c in value if not unicodedata.category(c).startswith("C"))[:2000]
    return value if value is None or type(value) in (bool, int, float) else "[OMITTED]"


def google_failure(exc, request, secrets):
    """Select useful Google API error fields; exclude arbitrary response metadata."""
    details = getattr(exc, "details", None)
    error = details.get("error", details) if isinstance(details, dict) else {}
    if not isinstance(error, dict):
        error = {}
    selected = []
    for item in error.get("details", [])[:12] if isinstance(error.get("details"), list) else []:
        if not isinstance(item, dict):
            continue
        selected.append({name: item[name] for name in ("@type", "fieldViolations", "reason", "domain", "retryDelay") if name in item})
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    try:
        actual_request = getattr(response, "request", None)
    except (RuntimeError, AttributeError):
        actual_request = None
    if actual_request is not None:
        request = {**request, "method": actual_request.method, "endpoint": str(actual_request.url),
                   "headers": dict(actual_request.headers.items())}
    code = getattr(exc, "code", None)
    return masked_diagnostic({
        "request_summary": request,
        "response": {"http_status": code if type(code) is int else None,
                     "headers": dict(headers.items()) if headers is not None else {},
                     "error": {"status": getattr(exc, "status", None),
                               "message": getattr(exc, "message", None), "details": selected}},
        "privacy": "Masked selected error fields and request summary only; prompt, image data and raw SDK exception omitted.",
        "automatic_retry": False,
    }, secrets)
