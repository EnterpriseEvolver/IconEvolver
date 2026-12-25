# Architecture and portability

## Current runtime architecture — desktop naming and hosted guidance

[Architecture PDF](diagrams/IconEvolver-hosted-architecture.pdf) | [PNG](diagrams/IconEvolver-hosted-architecture.png)

![IconEvolver desktop, Azure services and Pinecone trust boundaries](diagrams/IconEvolver-hosted-architecture.png)

**From product idea to image search.** The desktop naming shortlist reads the bundled Open English Wordnet archive offline. Optional refinement sends the product brief, themes, preferences and shortlist to the selected text provider after consent. The user selects one to five names before an AI assessment of each candidate. Favorable assessments start direct HTTPS queries for public project and domain evidence. For one selected name, local rules suggest three visual themes. Users can choose a style or supply their own terms. The desktop fills the image field and waits for the user to start discovery. See [the first architecture journey](ICONEVOLVER_ARCHITECTURE_JOURNEYS.md#1-describe-an-app-shortlist-names-and-find-a-visual-theme) and [the illustrated brand guide](journeys/01-brand-image-and-trademark-filing.md).

**Guidance retrieval.** The Windows desktop sends trademark guidance questions over HTTPS to the existing Azure Community VM. Nginx routes `/api/trademark/v1/search` to a dedicated Python/Gunicorn service. That service performs semantic retrieval against the fixed USPTO Pinecone index using a server-held credential and returns up to five source passages. The desktop optionally uses LangChain and its existing BYOK AI provider to synthesize a cited answer. License enforcement and image editing retain their existing desktop flows. The gateway shares the VM but runs under a separate account, loopback port, and request budget from the Community publisher. See the [administrator guide](COMMUNITY_ADMIN_GUIDE.md#hosted-trademark-retrieval) and [RAG implementation](TRADEMARK_ADVISOR_RAG.md).

## Historical M6 runtime architecture

[Editable SVG](diagrams/IconPress-M6-architecture.svg) | [Vector PDF](diagrams/IconPress-M6-architecture.pdf) | [High-resolution PNG](diagrams/IconPress-M6-architecture.png)

![IconPress Windows application, external services and local storage boundaries](diagrams/IconPress-M6-architecture.png)

**BYOK (Bring Your Own Key)** applies to optional AI search, license notes, image editing and generation. Supply a provider API key for the session, use an environment variable or opt into Windows Credential Manager. Ordinary search, local styles and exports need no AI key. See the [annotated setup screen](screenshots/m6-advisor/byok-setup.png).

The diagram describes the 0.4.0-M6 desktop build. Solid arrows indicate data flow. Dashed lines mark the network and local storage trust boundaries. The purple path takes a description directly to generation. It supplies no source image or Commons license. The numbered boxes are logical responsibilities within the same Windows process. IconPress operates without an application server.

### Implementation references

- [Intent](../src/iconevolver/orchestration/intent.py) validates structured search suggestions. The user controls intended use and license preferences.
- [Discovery](../src/iconevolver/services/advisor.py) and [HTTPS transport](../src/iconevolver/discovery/network.py) handle catalog queries. The discovery limits are 2 MB of metadata and 10 MB of media. These limits apply to discovery traffic.
- [Policy](../src/iconevolver/policy/engine.py) classifies source records. The [source guard](../src/iconevolver/services/guard.py) rechecks metadata around download and verifies the file against the Commons SHA-1. Only eligible sources can be edited. Brand use requires review.
- [Editing and generation](../src/iconevolver/services/editing.py) use [LangChain orchestration](../src/iconevolver/orchestration/editing.py) for explicit provider calls. The model cannot authorize a source.
- [Credentials](../src/iconevolver/credentials/store.py) are separate from [exports](../src/iconevolver/services/export.py). Treat prompts and source metadata as potentially private. [Re-import](../src/iconevolver/services/saved_bundle.py) verifies hashes against the local manifest. These hashes do not authenticate the author of a bundle.

## Two kinds of portability

Development harness (Codex, Copilot, Claude Code) supplies tools, approvals, context discovery and model selection. Instructions belong to the harness, not GPT or Claude weights. Model switching inside Copilot does not change repo files. Switching harnesses may change context loading, tool access, shell, permissions, sessions and sandbox; do not assume a shared transcript. Use the same checkout, explicit guide read and status log. Avoid simultaneous writes; commit/review first or use separate branches/worktrees. Claude Code import syntax is specific to that harness; other stubs explicitly direct agents to read the shared files.

Runtime models are independent of development tools. Reasoning (OpenAI/Anthropic, optionally Gemini) and image editing (Gemini initially, optional OpenAI image adapter later) are separate. Claude reasoning/vision input is not a replacement for an image-output editor. A paid ChatGPT/Copilot/Claude subscription does not automatically grant runtime API access. Do not hardcode model IDs; verify the selected ID, capability and endpoint against current provider docs and user's account. The previously suggested `gemini-nano-banana-3` ID was initially unverified. On 2026-12-13 its official image-model documentation was checked; it is now the suggested M5 image-model default, separate from the M4 text intent model. The image integration is implemented and mock-tested; live image-model account access remains unverified.

## Source layout

```text
src/iconevolver/
  domain/          # typed dataclasses/contracts; no SDKs or GUI
  policy/          # load rules, validate evidence, pure decision logic
  discovery/       # Openverse adapter, approved source verifier
  providers/       # reasoning factory, Gemini image edit adapter
  orchestration/   # LangChain structured intent and controlled tool calls
  services/        # search/classify, gated transform, export/provenance
  clients/windows/ # UI only, background tasks and user preferences
  credentials/     # keyring adapter, env during development
policy/            # versioned rules (included as package data when built)
tests/             # synthetic fixtures, offline unit/integration tests
```

Keep dependency direction UI -> services -> domain/interfaces; adapters implement interfaces. Domain and policy never import LangChain or provider SDKs. Windows UI stays responsive using worker execution and main-thread updates. Community publishing and trademark retrieval now have hosted APIs. Future iOS can use reviewed server APIs or native implementation. Avoid promising Python reuse on iOS without a separate design decision.

## Contracts (conceptual, implement using typed classes)

- `Intent`: search_terms, edit_prompt, intended_use, software_license_label, accepts_credit, accepts_share_alike.
- `Asset`: discovery_id, canonical_source_id, source_page_url, verified_media_url, creator, title, declared_license_uri, dimensions, media_type.
- `Evidence`: source_id, source revision/version, source license URI, rights/restrictions, retrieved_at_utc, source metadata snapshot or digest with retained snapshot, provider, source media identity; source verification outcome and reason.
- `Decision`: status (eligible/review/blocked), reason_codes, obligations, policy_version, asset_id, evidence reference, intent fingerprint. Only deterministic code constructs authorization.
- `VerifiedAsset`: source bytes and SHA-256, evidence, matching source ID, fresh policy decision. Core service constructs; no user-supplied approved boolean. Reject changed asset/evidence, policy or intent; recheck immediately before sending.
- `ReasoningProvider.parse_intent(text, preferences) -> SearchIntent`: LangChain structured output with schema validation; explicit failure or literal search fallback. No arbitrary tool invocation from remote metadata.
- `ImageEditor.edit(verified_image_bytes, edit_prompt) -> ImageResult`: normalized bytes, media_type, provider, exact model ID, optional request ID. Provider does not authorize image; gated service checks before invoking. No silent fallback, no transfer to another provider without user choice.
- `ExportService`: validates image bytes, creates PNG/ICO, per-file SHA-256, JSON record, applicable license/notice files. Use temporary directory then atomic finalization where practical.

## Runtime implementation

M5 now implements the image path: the UI calls EditingService, which uses the
existing GuardedEditor preparation boundary, then a LangChain RunnableLambda
around the native Google SDK adapter. Exact original PNG/JPEG bytes and the user
prompt are the only model inputs. Generation and export both recheck source,
policy and context; a private service-issued result handle links the immutable
artifact to export. Export retains exact inputs/output, PNG/ICO, source notices,
policy/evidence and hashed provenance. Mocked SDK wire and actual Tk acceptance
passed; live image access is unverified because the user chose offline-first.
See M5_GATED_EDITING.md. No policy expansion or autonomous model tools were added.

Use LangChain `init_chat_model` or explicit `ChatOpenAI` / `ChatAnthropic` adapters with `with_structured_output` if the tested model supports it; validate returned schema. Install only needed provider extras (`langchain-openai`, `langchain-anthropic`); Google reasoning optional (`langchain-google-genai`). Use Google native `google-genai` SDK behind a controlled LangChain tool/service if wrapper cannot return image bytes. LangChain orchestration may be a deterministic sequence; no unrestricted autonomous agent needed. Separate configuration values in `.env.example`. Do not copy a model ID from examples without current documentation and an opt-in smoke test.

## Data and network controls

Bound initial search (e.g. 10–20 records), per-request timeout, total concurrency, maximum response bytes and decoded pixels. Verify exact source file ID/revision and byte identity from original API; validate scheme/host at every redirect, reject private/local IP destinations and non-approved media hosts, disable arbitrary URL downloads. Use approved raster types only for MVP. Do not execute SVG/HTML. Escape metadata in UI and notices; treat all external text as data. No image or key logging. Capture the metadata needed for audit, not entire unrelated responses. Respect rate limits and provider terms; use a suitable User-Agent. If source evidence changes, invalidate approval.

## Testing and dependency policy

Use pytest and injected mock transport/adapters; fixtures synthetic and explicitly labeled. Run offline tests by default, separately gate paid/live calls using opt-in. Test model switching at interface boundaries and verify capability on live services separately. Candidate stack Python 3.12, Tk/CustomTkinter, Pydantic, requests/httpx, Pillow, keyring, LangChain, pytest, PyInstaller. Resolve and pin compatible versions, review licenses and known vulnerabilities, document build commands. Avoid pandas/Matplotlib unless needed for a real feature.

## Text-only license review

The verified Commons revision supplies inert wikitext and rights metadata.
For a corroborated BY or BY-SA file, the advisor offers local acceptance of
the required obligations before any model call. Search and export share the
same exact version mapping with the policy engine. An unresolved Commons
template link can qualify only when a supported grant matches the actual
file section, metadata and exact excerpt. Unknown URLs remain unsupported.

The optional review service rechecks the file, calls the selected text adapter
with a bounded structured request and saves the assessment locally.
The engine checks the exact quote against the current file snapshot and
applies the versioned unconditional grant rules at each authorization.
The report is bound to the revision, file hash, metadata, use and policy.
Its expiry is fixed by the reviewed metadata retrieval time. Federal work
eligibility uses the independent source validator and per-image U.S. scope
confirmation. The advisor offers that confirmation directly from AI review
before any provider request. The edit and export guards recheck the source as before.

If a Commons template query returns a busy error, the adapter can restart
full-text search with local filtering. LocalFilterPage keeps the next offset
bound to that query. The advisor merges previous hits before counting new
rows. Filename search remains the last fallback. Rate limits and maxlag
still stop requests.

## License URL entry

The Windows dialog uses the license_url service to resolve an HTTPS reference
before transport. Commons titles and numeric IDs become parameters to a fixed
API query. The exact returned identity must match before ordinary verification.
Creative Commons links resolve to one of seven fixed English legalcode.txt
resources. The transport pins public DNS results, validates TLS, refuses
redirects, bounds response sizes and rejects unexpected content types.
See the [OWASP SSRF prevention guidance](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html).

Standalone terms (including manually pasted public terms) use a separate
prompt with no browsing tools. They never create an asset report or change
eligibility. An excerpt must match the supplied text for a favorable recommendation.

## Shared Community catalog

Community requires an explicit per-user desktop opt-in and a separately enabled HTTPS publisher. The Windows editor exports a CC0 package with a fixed public provenance schema. The publisher authenticates contributors through itch.io OAuth, verifies hosted archives and rechecks Commons CC0 remix sources. SQLite holds listing ownership, moderator assignments, audit history and pending catalog generations. A repository-scoped GitHub App mirrors public listing metadata to a dedicated repository. Enabled Windows clients read that mirror anonymously and check freshness with the publisher. See the [Community catalog setup](COMMUNITY_CATALOG.md) and [Community threat model](COMMUNITY_THREAT_MODEL.md).
