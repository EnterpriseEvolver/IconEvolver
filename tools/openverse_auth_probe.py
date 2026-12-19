"""Local diagnostic: search bodies displayed in memory; only summaries saved.

--preflight makes one anonymous search and one credential-free token request.
Without it, a local masked-entry window tests user-supplied credentials in memory.
This is not production credential setup and does not alter/rebuild the M3 ZIP.
"""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import queue
import re
import sys
import threading
import time
from urllib.parse import urlencode, parse_qsl, urlsplit, urlunsplit, quote
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from iconevolver.discovery.network import PinnedHTTPS, public_address, USER_AGENT

HOST = "api.openverse.org"
SEARCH = "/v1/images/?q=cat&page_size=1&page=1&source=wikimedia"
POSTMAN_SEARCH = "/v1/images/?q=cat&page_size=5"
SEARCHES = {SEARCH: (1, "wikimedia"), POSTMAN_SEARCH: (5, None)}
TOKEN = "/v1/auth_tokens/token/"


def sensitive(name):
    name = name.lower().replace("-", "_")
    return any(part in name for part in ("authorization", "token", "secret", "password", "cookie", "api_key", "client_id", "forwarded_for", "connecting_ip"))


def masked_text(value, secrets=()):
    value = str(value)
    for secret in secrets:
        if secret:
            for representation in (secret, quote(secret, safe="")):
                value = value.replace(representation, "[REDACTED]")
    if value.startswith(("https://", "http://")):
        parts = urlsplit(value)
        if parts.query:
            value = urlunsplit(parts._replace(query=urlencode([(key, "[REDACTED]" if sensitive(key) else item)
                                                              for key, item in parse_qsl(parts.query, keep_blank_values=True)])))
    return value


def masked_headers(pairs, secrets=()):
    return [[key, "Bearer [REDACTED]" if key.lower() == "authorization" and str(value).startswith("Bearer ")
             else "[REDACTED]" if sensitive(key) else masked_text(value, secrets)] for key, value in pairs]


def request(path, *, form=None, token=None):
    if path not in {*SEARCHES, TOKEN} or (token is not None and path not in SEARCHES):
        raise ValueError("Only the exact diagnostic endpoints are allowed.")
    if token is not None and not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", token):
        raise ValueError("Unexpected token format.")
    connection = None
    started = time.monotonic()
    try:
        deadline = time.monotonic() + 15
        address = public_address(HOST)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError
        connection = PinnedHTTPS(HOST, address, remaining)
        headers = {"User-Agent": USER_AGENT,
                   "Accept": "application/json", "Accept-Encoding": "identity"}
        if token is not None:
            headers["Authorization"] = "Bearer " + token
        body = None
        if form is not None:
            if path != TOKEN:
                raise ValueError("Credentials may only go to the token endpoint.")
            body = urlencode(form).encode("utf-8")
            headers["Content-Type"] = "application/x-www-form-urlencoded"
            headers["Content-Length"] = str(len(body))
        headers["Host"] = HOST
        connection.request("POST" if form is not None else "GET", path, body=body, headers=headers)
        response = connection.getresponse()
        info = {"http_status": response.status,
                "json_response": response.getheader("Content-Type", "").split(";", 1)[0].lower().strip() == "application/json",
                "challenge_header": response.getheader("cf-mitigated", "").lower() == "challenge"}
        # JSON is displayed only after masking; raw token bodies stay private.
        raw = bytearray()
        if info["json_response"]:
            if response.getheader("Content-Encoding", "identity") != "identity":
                raise ValueError("Compressed response refused.")
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError
                if connection.sock:
                    connection.sock.settimeout(remaining)
                maximum = 2_000_000 if path in SEARCHES else 65536
                chunk = response.read1(min(16384, maximum + 1 - len(raw)))
                if not chunk:
                    break
                raw.extend(chunk)
                if len(raw) > maximum:
                    raise ValueError("Diagnostic response too large.")
        secrets = tuple(value for key, value in (form or {}).items() if sensitive(key)) + ((token,) if token else ())
        info["_exchange"] = {
            "method": "POST" if form is not None else "GET", "url": "https://" + HOST + path,
            "query_params": [[key, "[REDACTED]" if sensitive(key) else value] for key, value in parse_qsl(urlsplit(path).query)],
            "request_headers": masked_headers(headers.items(), secrets),
            "request_body": {key: "[REDACTED]" if sensitive(key) else value for key, value in (form or {}).items()} if form else None,
            "status": response.status, "reason": masked_text(response.reason, secrets),
            "http_version": {10: "HTTP/1.0", 11: "HTTP/1.1"}.get(response.version, str(response.version)),
            "response_headers": masked_headers(response.getheaders(), secrets),
            "duration_ms": round((time.monotonic() - started) * 1000, 1), "captured_body_bytes": len(raw),
            "response_body": search_body(bytes(raw), secrets),
        }
        return info, bytes(raw)
    finally:
        if connection is not None:
            connection.close()


def search_body(raw, secrets=()):
    """Pretty-print API JSON for local display, redacting auth fields."""
    def clean(value):
        if isinstance(value, dict):
            return {key: "[REDACTED]" if sensitive(key) else clean(item) for key, item in value.items()}
        if isinstance(value, list):
            return [clean(item) for item in value]
        if isinstance(value, str):
            return masked_text(value, secrets)
        return value
    try:
        rendered = json.dumps(clean(json.loads(raw)), indent=2, ensure_ascii=True)
    except (ValueError, UnicodeError):
        return "No valid JSON search body available. Non-JSON challenge HTML is not displayed."
    for secret in secrets:
        if secret:
            rendered = rendered.replace(json.dumps(secret, ensure_ascii=True)[1:-1], "[REDACTED]")
    return rendered


def probe(client_id=None, client_secret=None, send=request, *, access_token=None, search_path=SEARCH,
          anonymous_only=False, on_response=None, on_exchange=None):
    if search_path not in SEARCHES:
        raise ValueError("Only the two explicit diagnostic queries are allowed.")
    limit, source = SEARCHES[search_path]
    result = {"tested_at_utc": datetime.now(timezone.utc).isoformat(), "query": "cat",
              "url": "https://" + HOST + search_path,
              "limit": limit, "source": source, "credentials_supplied": bool(client_id and client_secret) and access_token is None,
              "existing_token_supplied": access_token is not None}
    stage = "Anonymous search"
    def exchange(path, **kwargs):
        info, raw = send(path, **kwargs)
        details = info.pop("_exchange", None)
        if details is not None and on_exchange:
            on_exchange(details)
        return info, raw
    def display_response(label, info, raw, token=None):
        if on_response:
            on_response(label, result["url"], info, search_body(raw, (client_id, client_secret, access_token, token)))
    try:
        result["anonymous_search"], raw = exchange(search_path)
        display_response("Anonymous search", result["anonymous_search"], raw)
        if anonymous_only:
            if result["anonymous_search"]["http_status"] == 200:
                data = json.loads(raw)
                if not isinstance(data.get("results"), list) or len(data["results"]) > limit:
                    raise ValueError("Invalid search response")
                result["result_count"] = len(data["results"])
                result["outcome"] = "Anonymous search succeeded."
            else:
                result["outcome"] = "Anonymous search failed; see HTTP status."
            return result
        token = access_token
        if token is None:
            stage = "Token request"
            form = {"grant_type": "client_credentials"}
            if result["credentials_supplied"]:
                form.update(client_id=client_id, client_secret=client_secret)
            result["token_endpoint"], raw = exchange(TOKEN, form=form)
            if result["token_endpoint"]["http_status"] != 200:
                result["outcome"] = ("Token endpoint blocked/challenged; authenticated search not attempted."
                                     if result["token_endpoint"]["http_status"] == 403
                                     else "Token not issued. Preflight without credentials normally returns 400/401; real credentials and email verification are needed.")
                return result
            if not result["credentials_supplied"]:
                result["outcome"] = "Unexpected token response during credential-free preflight; no token used."
                return result
            payload = json.loads(raw)
            token = payload.get("access_token")
            if payload.get("token_type", "").lower() != "bearer":
                raise ValueError("Invalid token response")
        stage = "Access-token validation"
        if not isinstance(token, str) or not 1 <= len(token) <= 8192 or not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", token):
            result["outcome"] = "Anonymous request completed; authenticated request not sent: token format invalid. Paste only the token value, without Bearer, quotes or JSON."
            return result
        stage = "Authenticated search"
        result["authenticated_search"], raw = exchange(search_path, token=token)
        display_response("Authenticated search", result["authenticated_search"], raw, token)
        if result["authenticated_search"]["http_status"] == 200:
            data = json.loads(raw)
            if not isinstance(data.get("results"), list) or len(data["results"]) > limit:
                raise ValueError("Invalid search response")
            result["result_count"] = len(data["results"])
            result["outcome"] = "Authenticated search succeeded."
        else:
            result["outcome"] = "Bearer-authenticated search failed; inspect its HTTP/challenge flags."
    except Exception:
        # Deliberately omit exceptions, body, headers and locals: any can contain
        # credentials from an injected HTTP library or a remote error message.
        result["outcome"] = f"Diagnostic could not complete during {stage}; credential/error details omitted. Any earlier HTTP 200 applies only to its labeled request."
    return result


def show_window(output):
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title("IconEvolver · Openverse HTTP inspector (masked)")
    root.geometry("1000x740")
    ttk.Label(root, text="Openverse request & response", font=("Segoe UI", 17, "bold"), padding=12).pack(anchor="w")
    ttk.Label(root, text="Actual search JSON appears below, labeled by request. Secrets are redacted.\nSearch bodies stay in this window; only the diagnostic summary is saved.", padding=12).pack(anchor="w")
    ttk.Button(root, text="Open official registration guide", command=lambda: webbrowser.open("https://api.openverse.org/v1/#tag/auth")).pack(anchor="w", padx=12)
    frame = ttk.Frame(root, padding=12)
    frame.pack(fill="x")
    entries = []
    mode = tk.StringVar(value="Anonymous (No Auth)")
    selected_path = tk.StringVar(value=POSTMAN_SEARCH)
    ttk.Label(frame, text="Test mode").grid(row=0, column=0, sticky="w")
    mode_box = ttk.Combobox(frame, textvariable=mode, values=("Anonymous (No Auth)", "Client ID + secret", "Existing access token"), state="readonly", width=30)
    mode_box.grid(row=0, column=1, sticky="w", padx=12)
    ttk.Label(frame, text="Exact API path").grid(row=1, column=0, sticky="w")
    path_box = ttk.Combobox(frame, textvariable=selected_path, values=tuple(reversed(SEARCHES)), state="readonly", width=78)
    path_box.grid(row=1, column=1, sticky="w", padx=12)
    for row, label in enumerate(("Client ID", "Client secret", "Access token"), 2):
        ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=8)
        entry = ttk.Entry(frame, show="*", width=70)
        entry.grid(row=row, column=1, padx=12, pady=8)
        entries.append(entry)
    outcome = tk.StringVar(value="Choose No Auth for a simple public search, then Test access.")
    ttk.Label(root, textvariable=outcome, wraplength=950, padding=12).pack(fill="x")
    tabs = ttk.Notebook(root)
    tabs.pack(fill="both", expand=True, padx=12, pady=8)
    texts = []
    for title in ("Openverse search responses", "Request / response details", "Diagnostic summary (saved)"):
        panel = ttk.Frame(tabs)
        tabs.add(panel, text=title)
        widget = tk.Text(panel, wrap="none", height=14, font=("Consolas", 10))
        horizontal = ttk.Scrollbar(panel, orient="horizontal", command=widget.xview)
        widget.configure(xscrollcommand=horizontal.set)
        horizontal.pack(side="bottom", fill="x")
        bar = ttk.Scrollbar(panel, command=widget.yview)
        widget.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        widget.pack(fill="both", expand=True)
        texts.append(widget)
    text, inspector, summary = texts
    events = queue.Queue()

    def start():
        values = [entry.get().strip() for entry in entries]
        selected = mode.get()
        path = selected_path.get()
        valid = selected == "Anonymous (No Auth)" or (bool(values[2]) if selected == "Existing access token" else all(values[:2]))
        if not valid or any(len(value) > 8192 for value in values):
            text.delete("1.0", "end")
            text.insert("end", "Enter the selected mode's credentials/token in this local window, not in chat.")
            return
        for entry in entries:
            entry.delete(0, "end")
        button.configure(state="disabled")
        mode_box.configure(state="disabled")
        path_box.configure(state="disabled")
        text.delete("1.0", "end")
        summary.delete("1.0", "end")
        inspector.delete("1.0", "end")
        outcome.set("Running: https://" + HOST + path)
        def work():
            options = dict(search_path=path, on_response=lambda *args: events.put(("body", args)),
                           on_exchange=lambda details: events.put(("exchange", details)))
            if selected == "Anonymous (No Auth)":
                result = probe(anonymous_only=True, **options)
            elif selected == "Existing access token":
                result = probe(access_token=values[2], **options)
            else:
                result = probe(*values[:2], **options)
            values.clear()
            events.put(("done", result))
        threading.Thread(target=work, daemon=True).start()

    button = ttk.Button(frame, text="Test access", command=start)
    button.grid(row=5, column=1, sticky="w", padx=12, pady=8)
    def poll():
        while not events.empty():
            kind, value = events.get_nowait()
            if kind == "body":
                label, url, info, body = value
                text.insert("end", f"{label} — HTTP {info['http_status']}\nGET {url}\n\n{body}\n\n")
            elif kind == "exchange":
                inspector.insert("end", json.dumps(value, indent=2, ensure_ascii=True) + "\n\n")
            else:
                output.write_text(json.dumps(value, indent=2), encoding="utf-8")
                summary.insert("end", json.dumps(value, indent=2))
                outcome.set(value["outcome"])
                button.configure(state="normal")
                mode_box.configure(state="readonly")
                path_box.configure(state="readonly")
        root.after(100, poll)
    root.after(100, poll)
    root.mainloop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preflight", action="store_true")
    parser.add_argument("--output", type=Path, default=ROOT / "docs" / "openverse-auth-probe.json")
    args = parser.parse_args()
    if args.preflight:
        result = probe()
        args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(json.dumps(result, indent=2))
    else:
        show_window(args.output)
