# IconPress API client registration history

**Update:** the user subsequently registered successfully using Postman and now
has a client ID/secret. The attempts below describe the earlier agent-side failures,
not the current registration state. No replacement registration should be made.
The agent has not seen either credential. Email-verification status is unconfirmed.
The following credentialed Python diagnostic still received a token-endpoint
challenge; see [authentication testing](OPENVERSE_AUTH_TEST.md).

The user explicitly authorized registration and supplied a contact email in chat.
That email is intentionally omitted from repository files and diagnostic output.
No extended-access request or third-party message has been sent.

## Prepared application description

IconPress is a Windows desktop prototype helping individual developers find
candidate images for application/shortcut icons and understand licensing
obligations. It uses bounded interactive Openverse metadata searches (1–20
records, no bulk scraping), corroborates exact file-level Commons licenses, and
shows creator/source, exact license/version, credit/share-alike obligations,
evidence and deterministic eligibility/review/block explanations based on use.
It does not claim ownership verification or legal clearance. Initial use is
personal/course evaluation. A future standalone release is under evaluation;
client secrets will not be bundled/shared. Expanded access would be a separate
request after actual usage needs are established.

The full submitted description is the `DESCRIPTION` constant in
`tools/register_openverse.py`. Names included a unique random suffix.

## What was actually attempted

1. Verified Windows Credential Manager storage with a uniquely named synthetic
   credential; read it back and deleted only that newly created test entry.
2. Sent an authorized JSON POST to the documented endpoint using pinned public
   DNS/TLS. At `2026-12-12T18:15:53.297617+00:00`, it returned **HTTP 403**,
   non-JSON, `cf-mitigated: challenge`. No client created or credentials returned.
3. Inspected the user's existing Edge API documentation page. Native navigation
   to the registration endpoint succeeded but showed **405 Method Not Allowed**
   for GET, with `Allow: POST, OPTIONS`, and no registration form. This is an API
   endpoint, not an HTML signup form. The documentation is reference material,
   not an observed interactive “Try it out” registration console; earlier generic
   instructions suggesting such a control should not be relied on.
4. Tried the official documentation's standard Windows cURL POST, once, with JSON
   supplied via stdin. No cookies, redirects, browser impersonation, TLS disabling
   or IP changes. At `2026-12-12T18:19:25.600223+00:00`, the same challenge/403
   prevented registration. See [sanitized latest result](openverse-registration-result.json).

Browser-host automation is unavailable in this session; only native Edge UI
inspection/navigation worked. No human-verification box was clicked by the agent,
and no browser cookies or credentials were copied. No verification email is
expected from these rejected attempts. Successful registration is **not** claimed.

## Next concrete blocker

Openverse must allow a supported registration POST from this connection, or
provide an alternate supported signup route. Clearing a browser challenge does
not automatically authorize Python/cURL. The existing browser GET result is not
evidence of successful registration. Do not distribute a shared secret or build
user onboarding around a flow that has not succeeded.

The user can contact the API's published support address, **openverse@wordpress.org**,
with the description above and these sanitized status observations. Suggested
request: “Could you help me register this low-volume desktop prototype? Both the
documented registration POST and token endpoint receive Cloudflare managed
challenges, while the API documentation loads in my browser. Is there a supported
registration route or client configuration for this situation?” No support
message was sent by the agent, and expanded access is not being requested yet.

## Ready-to-run secure helper

Once supported POST access is available, run `tools/register_openverse.py` with
`build/.venv-packaging/Scripts/python.exe`, providing the contact email over stdin.
`--curl` selects the documented standard cURL client. The helper checks secure
storage before making the request, retains successful ID/secret only in Windows
Credential Manager, emits a redacted report, and stops duplicate registration if
the report already records a created client. It does not modify/rebuild M3 or
integrate production authentication.

If registration eventually returns 201, the report names the vault target and
marks email verification required. The user must complete the received email
verification link before registered-tier access is assumed. Credentials are
not printed, placed in chat, written to a plaintext file or captured in screenshots.
No real credential entry was created in the current blocked attempts.

Reference: [official register/token documentation](https://api.openverse.org/v1/#tag/auth),
[Windows credential storage API](https://learn.microsoft.com/en-us/windows/win32/api/wincred/nf-wincred-credwritew).
