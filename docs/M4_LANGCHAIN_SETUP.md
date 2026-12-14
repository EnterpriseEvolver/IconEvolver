# M4: LangChain intent setup

Source version 0.2.0 / M4 on `M4_LANGCHAIN_SETUP`. Implementation and offline
acceptance are available; a real Google Gemini intent-to-search smoke check has passed (E026). Other providers remain mock-tested.
Existing M3 ZIPs are preserved. No M4 executable was built in this task.

## Run

```powershell
uv sync --locked --inexact --extra ai --group dev
$env:PYTHONPATH = 'src'
.venv/Scripts/python.exe -m iconpress.clients.windows
```

The optional `ai` extra installs pinned LangChain Core, OpenAI, Anthropic and
Google adapters, plus Windows keyring support. Keyword-only searches work
without this extra. No autonomous agent or unrestricted tools are enabled.

1. Open **AI settings**. Its four-step guide covers access/costs, key creation,
   model selection and local entry/testing, with official sign-in, plan/credit,
   key and pricing links. Google starts with its Free-tier path.
   Choose google/openai/anthropic and enter an exact
   text-model ID available to your account that supports function calling.
   The editable intent-model dropdown offers reviewed suggestions; a custom ID may be typed. Google defaults to gemini-4-hydrogen. No automatic fallback is used. **Provider setup guide** opens official
   help. Google image-only models are not the intent parser.
2. Enter a key in the masked local field. **Apply settings** keeps it in memory
   and makes no API call. To persist it, explicitly select **Save this key in
   Windows Credential Manager**. Never put keys in chat, source or screenshots.
3. Type a description, e.g. “Find a red panda for my commercial app and make a
   square icon.” Select **Search with AI**. This sends the typed description
   to the chosen provider and may incur usage charges. No images, source
   metadata, browser cookies or other provider keys are sent.
4. The app searches the selected source with the extracted keywords. The AI line records provider,
   requested/reported model (when supplied), suggested use and future edit text.
   These suggestions cannot accept notice obligations or change eligibility.
5. To inspect keywords before sharing them with a search source, check
   **Review keywords first**, click **Suggest keywords**, then **Search & verify**.
   **Restore description** returns your original text without another AI call.
   Literal keyword search needs no key. No search starts an edit.

Provider/model selections last for the session. For development, set
`ICONPRESS_REASONING_PROVIDER`, `ICONPRESS_REASONING_MODEL` and the matching
`GEMINI_API_KEY`, `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` in the launch environment.
`.env` is not automatically loaded. Blank key entry reuses that provider's
session key, then environment key, then Windows key. Provider changes clear typed
key/model to prevent accidental transfer. **Forget saved key** removes the
session/vault entry; environment keys must be removed separately. Session
dictionaries clear on close; this does not guarantee memory zeroization.

## Boundaries

IntentService -> explicit provider factory -> LangChain prompt/structured-output
chain -> strict domain SearchIntent validation -> optional user review -> existing search.
Input is capped at 2,000 characters, keywords at 200, future edit text at 1,000.
Unexpected fields, controls, invalid enums and known-key echoes are rejected.
No generated approval flag, preference mutation, arbitrary endpoint or tool call.
Future edit text is retained for review only. M5 editing/export remain future work.

SDK timeout 30 seconds, retries disabled, output capped at 1,024 tokens; OS DNS
and SDK transport behavior still apply. No active-request cancel button. Raw
SDK errors/bodies never reach UI/logs. No alternate-provider fallback. Explicit
provider endpoints; no UI endpoint override. LangSmith tracing is disabled even
if enabled in the environment; model caching disabled. Domain/policy have no
SDK imports. License rules and preview/edit guards are unchanged.

## Evidence

- Full offline/Tk suite: **214 passed in 7.69s** with ICONPRESS_TEST_TK=1,
  disabled pytest cache and fresh `--basetemp=build/test-m4-final`.
- Same LangChain workflow with three injected adapters; real OpenAI/Anthropic
  SDK wire contracts exercised with mocked HTTP, real Google response conversion
  with mocked generation; real constructors/structured binding smoke-tested.
  Current Anthropic requires httpx2 for its injected HTTP client.
- Invalid/extra output, key echoes, missing keys, provider isolation, no fallback,
  disabled tracing, masked settings, provider-switch clearing, review-before-search
  and stale AI-result rejection tested. No real AI key or inference used.
- Unique synthetic Windows vault write/read/delete succeeded; no real credential
  accessed. [Vault evidence](m4-vault-check.json).
- Real M4 keyword search: red panda / Commons / limit10 -> ten evaluated,
  one review/nine blocked with notices declined. All results displayed ten rows.
  No image downloads. [Actual UI screenshot](screenshots/m4-intent/README.md).
- [Public PyPI exact-version review](m4-dependency-review.json): 72 locked packages,
  no listed advisories at check time; license metadata/files and missing fields
  recorded. This is not a comprehensive audit. Lock/diff checks passed.

For the user-operated live AI check, launch:

```powershell
.venv/Scripts/python.exe tools/m4_live_check.py
```

That window is currently open. No AI call is automatic. Enter your key locally,
interpret, then search the extracted terms. `docs/m4-live-check.json` is written
only after valid AI output: provider/model, completion flags and result counts.
No keys, descriptions, raw responses or images are saved. Live AI success remains
unverified until this check runs. No new binary, clean-machine, M5 editing or
export acceptance is claimed.

References: [LangChain OpenAI](https://docs.langchain.com/oss/python/integrations/chat/openai),
[Anthropic](https://docs.langchain.com/oss/python/integrations/chat/anthropic),
[Google](https://docs.langchain.com/oss/python/integrations/chat/google_generative_ai).

## Guided account and key onboarding (December 13 update)

The guide includes links to check your existing chat plan and any claimable API
benefits. IconPress cannot inspect subscriptions, balances or credit eligibility.
Google new accounts start on the Free tier with selected models/limits and may
require verification; paid billing is a separate decision. Free-tier prompts
may be used to improve Google's products. Choose nonsensitive test text.
ChatGPT Plus and Claude Pro do not include ordinary Console/API usage. Some
eligible ChatGPT Pro/Business and Claude Max/Ultra/Team plans offer API credits
that require activation/linking. API billing remains separate; check the linked
organization before purchasing credits. The guide does not guarantee any offer.

The source guide uses reviewed fixed official links and was checked 2026-12-13:
[Google keys](https://ai.google.dev/gemini-api/docs/api-key),
[Google free tier/billing](https://ai.google.dev/gemini-api/docs/billing),
[Google pricing/data use](https://ai.google.dev/gemini-api/docs/pricing),
[eligible ChatGPT API credits](https://help.openai.com/en/articles/20001626-api-credits-benefit-for-eligible-chatgpt-subscriptions),
[Claude API/subscription distinction](https://support.claude.com/en/articles/9876003-why-is-claude-api-usage-billed-separately-from-my-paid-claude-plan).

To open directly into onboarding with sanitized acceptance recording:
`.venv/Scripts/python.exe tools/m4_live_check.py --setup-guide`.
The final window titled **IconPress M4 - Guided setup** is open. Sign-in, account
creation, terms, keys and billing choices are completed by the user in their
browser. Nothing is submitted automatically. Applying settings does not validate
a key; the guide explains the explicit Interpret-with-AI verification step.

Full suite after guide implementation:217passed in10.92s. Final focused guide/UI
checks after centering/account-link refinements:12passed in3.11s. Tests mock
browser launches and verify provider-specific link destinations, all four steps,
reset on provider switch and secret clearing. No real signup, key generation,
billing change or AI call performed. Actual blank-key guide screenshot:
[screenshot](screenshots/m4-intent/02-google-guided-setup.png).

## Editable model dropdowns

Intent model IDs now use an editable dropdown with provider-specific suggestions:
Google defaults to `gemini-4-hydrogen`; OpenAI to `gpt-6-luna`; Anthropic to
`claude-haiku-5-5`. Configured custom IDs are preserved when reopening settings.
Changing providers resets to that provider's suggested default and clears the
key field. These are reviewed suggestions, not a live account-model inventory
or proof of entitlement. No request is made by selecting/applying a model.

A separate **Google image editing model - M5 (not active yet)** dropdown defaults
to Nano Banana 3, `gemini-nano-banana-3`, at the user's request. It also accepts
custom IDs and keeps its session value on Apply. `ICONPRESS_IMAGE_MODEL` can
supply an initial choice. It never reaches the M4 reasoning adapter; no image
editing or image API call is enabled. A Google key will be needed for M5 even
if the intent provider is OpenAI or Anthropic. Nano Banana 3 currently has no
API free tier; a Gemini text free tier does not imply free image editing.

Model IDs/capabilities verified in official docs on 2026-12-13:
[Gemini 4 Hydrogen text/function calling](https://ai.google.dev/gemini-api/docs/models/gemini-4-hydrogen),
[Nano Banana 3 image editing](https://ai.google.dev/gemini-api/docs/models/gemini-nano-banana-3),
[Google pricing](https://ai.google.dev/gemini-api/docs/pricing),
[OpenAI model catalog](https://platform.openai.com/docs/models),
[Claude model catalog](https://platform.claude.com/docs/en/about-claude/models/overview).
Known image models are excluded from intent suggestions. Actual account/model
access remains unverified until the user-operated live check.

## Real Google acceptance completed

User explicitly authorized testing the key entered privately in the app. One
actual Interpret with AI call used and reported `gemini-4-hydrogen`, successfully
turning ?Find a red panda? into `red panda`. A subsequent fresh Search & verify
returned10 Commons records; All results displayed10. Existing notices remained
declined:0eligible/1review/9blocked. No key values were read or saved by the agent,
no image bytes downloaded/sent, and no other provider or image model was tested.
Billing/free-quota status was not inspected.

[Sanitized final acceptance](m4-google-live-acceptance.json),
[automatic point-in-time report](m4-live-check.json),
[actual screenshot](screenshots/m4-intent/03-live-google-intent-results.png).
Earlier pending-live notes are historical and superseded by this check.

During verification, the older recorder initially counted retained same-query
results as a match before a new search. The agent explicitly ran a new search
and observed it complete. Source recorder now requires retrieval after the
accepted intent and refreshes displayed-row counts when filters change.
15 mocked recorder/Tk regression checks passed in3.77s. Running app was not
restarted or hot-patched; fresh acceptance was confirmed by UI actions/screenshot,
not assumed from the older recorder. Only one agent-triggered AI request made.
