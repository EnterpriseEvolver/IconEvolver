# Openverse authentication diagnostic

This is a local diagnostic, not production credential setup. The M3 ZIP and
application transport are unchanged. No credentials should be pasted into chat,
committed, included in screenshots or distributed with the executable.

## Current masked HTTP inspector (December 13)

Launch `.venv/Scripts/python.exe tools/openverse_auth_probe.py`. The window titled
**Openverse HTTP inspector (masked)** defaults to No Auth and the exact five-cat
Postman query. Select **Test access**, then use these tabs:

- **Openverse search responses**: actual pretty-printed API JSON, executed URL
  and HTTP status for each anonymous/authenticated search.
- **Request / response details**: method, full fixed URL, query parameters,
  outgoing headers, form fields, response status/reason/protocol, response
  headers (including repeated headers), elapsed milliseconds, captured body size
  and masked JSON body. Token exchanges appear here with credentials masked.
- **Diagnostic summary (saved)**: status/count/outcome only. Detailed exchanges
  and response bodies stay in memory and are not written to the report.

Authorization values, client IDs/secrets, token fields, cookies, passwords and
API keys are masked. Known supplied secrets echoed elsewhere are also masked.
This is a focused fixed-endpoint HTTP inspector; it does not implement all
Postman features. Non-JSON bodies are omitted, JSON is bounded to 2 MB for search
and 64 KiB for token responses, and there are no redirects or arbitrary URLs.
Historical notes below describe the earlier diagnostic versions.

Validation: 21 mocked diagnostic/registration tests passed in 0.58s. Live anonymous
search returned HTTP 200 and five results with header/parameter/timing/body
capture verified; see [sanitized inspector check](openverse-http-inspector-check.json).

## Actual preflight result (December 12, 2026)

Two requests, no credentials supplied:

- Anonymous `GET /v1/images/?q=cat&page_size=1&page=1&source=wikimedia`:
  **403**, non-JSON, `cf-mitigated: challenge`.
- `POST /v1/auth_tokens/token/`, form containing only
  `grant_type=client_credentials`: **403**, non-JSON,
  `cf-mitigated: challenge`.

See [sanitized actual result](openverse-auth-preflight.json).
Without credentials an accessible OAuth endpoint would ordinarily reject the
incomplete request with a JSON client error. Instead the requests are being
challenged at the edge. This is evidence of a challenge on both paths, not a
completed authenticated test and not proof that a valid bearer request fails.
Registration alone may therefore leave the app unable to obtain tokens.

## Manual registration step needed for a definitive test

The user has now registered using Postman and reports possessing a client ID and
secret. Do not register again. The historical setup steps below predate that
success. The agent's attempted registration POSTs were rejected; user registration
was completed separately.

1. Open the [official Openverse API guide](https://api.openverse.org/v1/#tag/auth)
   in your browser. Complete any human verification yourself.
2. Read **register**, `POST /v1/auth_tokens/register/`. It requires a unique
   application name, description and contact email. The reference page is not
   an observed signup form. A later registration attempt confirmed both standard
   POST clients were challenged; see [registration status and prepared helper](OPENVERSE_REGISTRATION.md).
3. Once a supported registration request can succeed, keep the returned client ID and secret
   privately: Openverse says they cannot be retrieved later. Verify the email
   using its verification message. No mailbox access by the agent is needed.
4. Enter the two values in the **local masked-entry diagnostic window**, not
   chat or the browser address bar, then select **Test access**.

Launch/reopen that window from the repository root:

```powershell
.venv/Scripts/python.exe tools/openverse_auth_probe.py
```

It requests an access token with the documented form encoding, then sends that
token only to the fixed Openverse image-search endpoint. It compares the same
one-record query anonymously and with authentication. All response bodies and
credentials stay in process memory; only HTTP status/challenge flags, result
count and a controlled outcome string are saved to `docs/openverse-auth-probe.json`.
Input fields clear when testing starts. Nothing is stored in the OS keyring yet.
There are no browser cookies, automatic challenge completion or provider fallbacks.

The token exchange may still get the confirmed challenge. If so, it stops and
does not claim an authenticated search occurred. Supported client access needs
to be resolved with Openverse before building an installer/setup wizard around it.
No support email or other third-party message has been sent by the agent.

Credential-free preflight can be reproduced explicitly with:

```powershell
.venv/Scripts/python.exe tools/openverse_auth_probe.py --preflight --output docs/openverse-auth-preflight.json
```

Requests reuse pinned public-DNS/TLS connections, fixed endpoints, no redirects,
15-second time bounds (OS DNS duration remains OS-controlled) and a 64 KiB success
body limit. Error bodies are not read/logged; credentials/tokens are never reported.
The helper does not modify production policy, discovery adapters or the M3 build.

Validation: five mocked tests passed in 0.09s (successful token/search redaction,
challenge stop, exception redaction, malformed token stop and endpoint/header
restrictions). No actual credentials supplied; authenticated success remains pending.

References: [Openverse register/token documentation](https://api.openverse.org/v1/),
[official API client credential/token lifecycle](https://docs.openverse.org/packages/js/api_client/index.html).

## Actual credentialed test and Postman token isolation

At `2026-12-12T18:46:07.791852+00:00`, the user entered the newly obtained ID/secret
in the local masked-entry diagnostic and selected Test access. No value was exposed
to the agent, logs, screenshot or plaintext persistence. Both anonymous search and
the token POST returned 403/non-JSON/`cf-mitigated: challenge`. No token was issued;
authenticated search was not attempted. This does not establish whether the
credentials themselves are valid. Sanitized result retained as
[openverse-auth-credentials-result.json](openverse-auth-credentials-result.json).

Because Postman registration succeeded, use it to isolate token issuance:

```text
POST https://api.openverse.org/v1/auth_tokens/token/
Body: x-www-form-urlencoded
grant_type=client_credentials
client_id=<your client ID, enter locally>
client_secret=<your secret, enter locally>
```

If it returns 200, enter only the returned access_token in the updated local
diagnostic's **Access token** field, select **Existing access token**, and Test
access. It performs the same anonymous and bearer-authenticated one-record search,
skipping the token POST. Tokens stay in memory; only statuses/counts/outcome are
saved. No browser clearance cookies, redirects or production fallback are involved.
Use the window with the third Access token field; the older two-field window may
still be open.

```powershell
.venv/Scripts/python.exe tools/openverse_auth_probe.py --output docs/openverse-bearer-probe.json
```

Updated diagnostic tests: **7 passed in 0.08s**, including direct-token redaction,
fixed search-only destination and invalid header-token rejection. Production app
and M3 ZIP are unchanged; a successful test would still require implementing
credential storage/refresh in the app before rebuilding a new snapshot.
