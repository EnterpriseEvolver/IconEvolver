# M5: gated image editing and export

**December 14 update (E034)** A later user-run edit exposed Google's HTTP 400
reason. Nano Banana 3 rejects max_output_tokens. The adapter omits it for this
model and keeps the single-image and transport bounds. The SDK request body was
tested offline. The user subsequently reported a successful Google edit.
Restart IconPress before trying the corrected request.

Source **0.3.0 / M5**, branch `M5_Gated_image_editing`. Implemented and tested
offline on December 13, 2026 Eastern. The user chose offline testing because paid
Gemini access is not enabled. **No live image-model request, billing change or
M5 executable build was made.** Earlier Google text-intent acceptance does not
establish image-model access.

**December 14 live update:** the user reports $20 prepaid credit and a $5 cap.
The first controlled real image request returned HTTP400 after source/policy
checks; no image or export was accepted and no retry was made. A separate model
metadata GET recognized the key/model and generateContent capability, but does
not verify paid project access. Current error handling discarded the detailed
Google reason, so the cause remains unknown. See
[failed live report](m5-live-acceptance.json),
[model metadata check](m5-model-metadata-check.json) and
[actual failure screenshot](screenshots/m5-edit-export/02-live-google-http400.png).
Actual charges were not inspected. Offline success below remains distinct from
this failed live attempt; detailed masked provider diagnostics are needed next.

**Diagnostic update (E030):** the adapter/service now retain a bounded masked
Google API failure instead of replacing it twice with generic messages. A failed
request enables **Error details** in the edit window. It shows HTTP status,
Google's status/message and supplied field violations, selected structured error
details, masked request/response headers, the actual SDK request endpoint, model,
generation options and input MIME/byte count. Missing fields remain absent/null.
The request summary is not a raw request-body dump.

The read-only panel has **Copy masked report**. It stays in local memory unless
you explicitly copy it; no automatic error-report file, telemetry or retry is
introduced. API keys, auth/cookies, known prompt echoes and common personal
identifiers are masked; image payloads and arbitrary provider metadata are
omitted. Depth/list/string limits apply. The service masks again before passing
data to the UI. Generic unexpected local exceptions still hide their raw details.
Review before sharing; masking cannot identify every arbitrary sensitive phrase.

Full offline/Tk regression after this update: **283 passed in 15.98s**, command
`$env:ICONPRESS_TEST_TK='1'; .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider --basetemp=build/test-m5-diagnostics-full`.
Mocked native SDK400/403/429 checks retain actual field violations/endpoint and
prove one request. Real Tk checks open/read the panel and clear diagnostics on
the next attempt. The app-owned HTTP transport now closes explicitly because SDK
close leaves an externally supplied client open. No dependency/policy change or
new paid request was used to test this update.

Restart source windows to load the change. A fresh **IconPress M5 - Updated
diagnostics** window was launched without search/inference. The prior one-live-test
window remains an old loaded process; its original detailed error cannot be
recovered by installing this update. Another real attempt requires separate opt-in.

## Using the source application

```powershell
uv sync --locked --inexact --extra ai --group dev
$env:PYTHONPATH = 'src'
.venv/Scripts/python.exe -m iconpress.clients.windows
```

1. Start with **Commons direct** for Wikimedia search without Openverse or
   **Find for editing** for Openverse discovery. Each requests up to 20
   candidates and verifies up to the selected limit (1-20) with separate
   Commons file requests. If Openverse is unavailable, choose **Commons direct**
   and click **Find & modify**. No automatic transfer to another service.
   CC0 1.0 is included by default. Accept attribution for BY 4.0 and both
   obligations for BY-SA 4.0 only if you can meet them. Changes reclassify
   existing results immediately. Search again to update the candidate pool.
   The broader scopes remain available. Brand use always needs review.
2. To skip editing, click **Save original + ICO + Teams** on an eligible record. To edit instead, click **Edit & export…**.
3. For a free first edit, leave **Local** selected. Choose Rounded square,
   Circle or Square crop and click **Apply style (free)**. These center crop to
   1024 x 1024 on your PC. Compare the two images, then skip to step 6.
   The app still verifies the source over the internet. No key or AI upload.
   For a custom edit, choose **Google** or **OpenAI** independently of text intent.
   **Set up key** links to API keys, billing and pricing. Existing provider keys
   are reused. Keys are shared with text requests for that same provider and
   stay in memory unless explicitly saved in Windows Credential Manager.
   Configuring a key makes no API call. Check API billing separately for each provider.
4. Choose an image model from the editable dropdown or type its exact ID. The
   suggested Nano Banana 3 ID is `gemini-nano-banana-3`; check current account
   access and costs first. The app does not enable billing.
5. Enter instructions and click the selected provider's **Edit** button (paid) when ready to send
   the verified original and prompt to that provider. Each edit starts from the original.
   Compare both displayed images.
6. Click **Save all** for the full-size result, Windows icon and Teams background.
   **Teams options** lets you crop or skip the background. Choose a permanent parent folder. A new uniquely
   named subfolder is created. Changing prompt/model requires regeneration or
   restoring the original fields before export.

Keyword search works without AI. Review/blocked records retain their online link
but cannot enter the editor. Search, selection and preference changes revoke the
editing context. Closing rejects a late response; it cannot undo an already sent
request or its possible cost.

## Enforced boundaries

`EditingService` evaluates deterministic policy, refreshes Commons evidence,
downloads only the approved original and verifies its source hash, dimensions,
type and raster integrity. It rechecks source, policy and context before the
exact bytes reach the selected AI adapter through a controlled LangChain runnable.
Local styles use the same checks and export path with Pillow rendering on the PC.
The provenance records the local style and the attribution describes the crop.
Metadata is inert data, not instructions or model input. Domain/policy/UI do not
import the provider SDK.

The [OpenAI Images API](https://developers.openai.com/api/docs/guides/image-generation)
adapter posts one multipart original to https://api.openai.com/v1/images/edits
and requests one 1024-square PNG. It accepts one inline base64 PNG, never
fetches output URLs and keeps selected masked HTTP error fields in memory.
A Google spend cap does not set an OpenAI budget. OpenAI has been tested offline only.

The Google adapter uses the fixed Google Developer API endpoint, inline bytes, one
candidate and one request attempt. Redirects, ambient proxies, automatic function
calls, SDK automatic continuation, fallback and tracing are disabled. Timeout is
120 seconds, with a 120-second body deadline and 20 MB response cap. Accepted
images are single-frame PNG/JPEG, at most 10 MB and 16 million pixels. Safety
rejection, incomplete output, multiple images, file URLs, SVG and malformed
rasters fail closed. Requested/reported model IDs remain separate; missing
reported metadata stays absent.

After generation and during export, source identity, policy and preferences must
still match. Source refresh errors refuse export. Only service-issued in-memory
handles can export (up to four retained results). Temporary bundles publish as a
new folder only after final authorization; existing destinations are refused.

## Export contents

- `icon.png`: 1024 × 1024 RGBA, aspect ratio preserved with transparent padding.
- `icon.ico` includes 16, 24, 32, 48, 64, 128 and 256 pixel images. Windows
  selects a size. In shortcut properties select Change Icon and browse to this file.
- Optional `teams-background.png` is an opaque 1920 x 1080 RGB PNG. Fit preserves
  the whole edit with blurred edge fill. Crop fills the frame from the center.
  Transparent regions are composited on a dark neutral background. In Teams,
  choose Video effects > Add new and upload this PNG alone.
- **Import… > Saved IconPress export…** accepts a complete M5 export folder. The app checks
  hashes, source and policy again and writes to a new folder. Use only your own
  trusted exports. Hashes detect accidental changes and do not authenticate the
  person who created a bundle. Imported provider history is marked in provenance.
  Re-exporting never invokes the image model.
- `original.png`/`.jpg`, `edited.png`/`.jpg`: exact source/provider bytes.
- `ATTRIBUTION.txt`, `ARTWORK_LICENSE.txt`: source credit/link, modification
  disclosure, supplied notices and applicable artwork terms, including BY-SA
  obligations. Software licensing remains separate.
- `source-evidence.json`, `policy.json`, `provenance.json`: source identity,
  edit/export evidence and decisions, policy, preferences, prompt, provider,
  requested/reported model, available request ID and hashes.
- `SHA256SUMS.json`: hashes of all other bundle files; `README.txt` explains use.

No API key or authorization header is exported. Prompts are recorded: review
them before sharing. Supplied source notices/HTML remain inert text/JSON. Source
assertions do not prove ownership; AI screening remains **not screened**. The UI
accepts text instructions, without a paintable mask or guaranteed exact overlay
placement. Existing transparency is preserved, not guaranteed by the model.

## Verification actually performed

```powershell
$env:ICONPRESS_TEST_TK = '1'
.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider --basetemp=build/test-m5-final
# 276 passed in 14.99s
```

Tests use synthetic fixtures/mocked providers, including actual Google SDK HTTP
conversion and real Tk widgets. They cover blocked transmission, stale/replaced/
conflicting evidence, missing keys, unsafe output, late responses, revoked context,
export refusal, source notices, alpha/aspect ratio, ICO sizes and hashes. Model
IDs cannot supply an endpoint URL or traversal path. SDK wire tests caught an
enterprise-only MIME option and continuation behavior; the Developer API request
now omits that option and explicitly disables continuation.

Reproduce the offline desktop acceptance with:

```powershell
$env:PYTHONPATH = 'src'
.venv/Scripts/python.exe tools/m5_offline_demo.py
```

Injected synthetic discovery, verification, media and editor adapters use no real
key, model or network request. A prebuilt orange circle is added to a synthetic
blue rectangle; export goes under ignored `exports/`.
[Acceptance report](m5-offline-acceptance.json) records one mocked edit, exact
original bytes, displayed images, PNG/ICO sizes and ten verified file hashes.
[Actual UI screenshot](screenshots/m5-edit-export/01-offline-synthetic-edit-export.png)
captures the running demo, not a composed mockup or Google output.

The user reported successful Google editing. Export of that particular
result has not been independently verified. OpenAI editing remains mock-tested. M6 covers Windows packaging and clean-machine checks. Existing M3 ZIPs
remain preserved; source changes do not update those executables.

References checked during implementation:
[Google image generation](https://ai.google.dev/gemini-api/docs/image-generation),
[Google Python SDK](https://googleapis.github.io/python-genai/),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/legalcode.en),
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/legalcode.en),
[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/legalcode.en).


## Subject and style search and text-only generation

A style search can run up to four bounded requests on the selected editing
source. The UI lists the variants. The result limit applies to files taken
through source verification. The local graphic score uses verified previews
of up to four eligible candidates for selected illustration styles. It detects
flat areas and edge contrast, without identifying the subject or licensing it.
Automatic previews download approved originals for local checks. No candidate
image goes to a model during discovery. On a source error, additional queries
stop. Earlier candidates can still be verified with a partial-results warning.

Create from scratch opens a separate text-only mode. The provider receives
one user-confirmed prompt without source bytes. No automatic fallback from
search or failed edits. Brand use remains review-only. Generated exports
identify text_to_image in provenance.json and include the generated file,
policy, prompt, provider metadata, icon files, optional Teams PNG and hashes.
They carry no Commons evidence, attribution or verified source license. This
workflow is mock-tested. The image APIs are described in the
[Google image guide](https://aistudio.google.com/docs/image-generation) and
[OpenAI image guide](https://developers.openai.com/api/docs/guides/image-generation).
