# IconPress — implementation starter v0.1.0

M1/M2 implement Openverse discovery, exact-file Commons corroboration, deterministic license policy and a command-line interface. A core guard validates source bytes before an injected editor can receive them; no live AI provider, GUI or export exists yet. See `docs/STATUS.md` for verified results.

## Run M1 on Windows (PowerShell)

Requires Python 3.12+ and uv. From the repository root:

```powershell
uv sync --locked --inexact --group dev
uv run --no-sync pytest -q
$env:PYTHONPATH = 'src'
uv run --no-sync python -m iconpress 'blue square' --limit 10 --live
```

`--live` explicitly enables a free Openverse metadata request: at most 20 records and a 2 MB response limit. No API key is needed. Redirects and non-search endpoints are refused. Errors go to stderr with exit code 1; empty searches return an explanatory message. Tests use only synthetic metadata, generated raster images and mocked HTTP. Runtime uses Python's standard library and Pillow 13.0.0; all dependencies are locked in `uv.lock`. `--inexact` preserves unrelated packages in existing environments.

JSON includes original and normalized license claims, source identity when recognized, attribution, dimensions, restrictions and warnings. Missing values stay null; unsupported versions remain unchanged. Duplicate recognized source files with matching license claims collapse; conflicting claims remain visible with warnings. Unknown source identities remain separate. Discovery identity is a claim, not source corroboration or authorization. Metadata URLs are never downloaded or rendered by M1.

Actual live evidence: [docs/m1-live-search.json](docs/m1-live-search.json), separate from synthetic test fixtures. API reference: [Openverse documentation](https://docs.openverse.org/api/reference/).

## M2: corroborate and classify

```powershell
$env:PYTHONPATH = 'src'
uv run --no-sync python -m iconpress 'red panda' --source wikimedia --limit 5 --live --verify --accept-credit --accept-share-alike --use commercial --software-license MIT
```

`--verify` makes at most one Commons metadata request per returned record, sequentially, and prints evidence, policy version, counts, status, reasons, explanations and obligations. The CLI does not download images or call models. Without `--verify`, records remain unverified. To see rejected notice preferences, omit `--accept-credit` or `--accept-share-alike`; `--use brand` always prevents editing. Private use applies the same conservative rules. `--software-license` is context only; it does not clear EULA, DRM or trademark issues or relicense artwork.

Supported conditional licenses are CC0 1.0, CC BY 4.0 and CC BY-SA 4.0. Public Domain Mark requires review; unsupported licenses/versions are blocked. Missing/ambiguous licenses, creator conflicts, restrictions, source errors and mismatched or replaced files cannot authorize editing. Commons title links and exact numeric `curid` links are supported. Metadata snapshots retain relevant attribution and licensing fields with SHA-256, page ID, description revision, upload timestamp and file SHA-1. HTML metadata stays inert text. A snapshot corroborates source assertions, not ownership.

Policy comes from `policy/license_rules.v0.1.0.json`. Missing, malformed, duplicate-key or unsupported policy disables approval. The schema validator accepts only the documented v0.1.0 semantics; policy expansion requires a reviewed new version. Evidence expires after 15 minutes; changing preferences re-evaluates retained evidence without refetching. AI screening is explicitly **not screened**.

`GuardedEditor` ignores caller approval flags: it evaluates policy, refreshes exact source evidence, downloads only eligible original PNG/JPEG bytes, verifies their source SHA-1, type, dimensions, single-frame format and decode integrity, then refreshes source evidence and checks policy again before invoking an injected editor. It returns source SHA-256 alongside the result and decision. This is a tested core boundary for M5, not a connected AI editing feature. Later export must use the same policy/source checks.

Network requests use fixed HTTPS hosts, public DNS address validation, a pinned connection with certificate/hostname verification, no ambient proxies, and no redirects. Only the Commons API's exact known original-file tracking parameters may be discarded when matching media identity. Other URL parameters fail closed. Requests use 15-second socket timeouts and a 15-second body deadline; system DNS lookup duration is OS-controlled. Metadata is capped at 2 MB; original rasters at 10 MB and 16 million pixels. SVG, HTML, animation, thumbnails as originals, bad content types, private IPs and malformed images are refused.

Evidence: [live corroboration and preference examples](docs/m2-live-corroboration.json), [dependency license/advisory review](docs/m2-dependency-review.json). Live data is historical evidence, not an offline fixture or permanent eligibility guarantee. PyPI advisory metadata led to upgrading pytest from 8.3.5 to 9.2.0; all seven locked third-party packages reported no current advisories at the recorded check. This is not a comprehensive dependency audit. The project's proposed code license has not been finalized.

Official implementation references: [Commons imageinfo](https://www.mediawiki.org/wiki/API:Imageinfo), [CommonsMetadata](https://www.mediawiki.org/wiki/Extension:CommonsMetadata), [Pillow image validation](https://pillow.readthedocs.io/en/stable/reference/Image.html).

## Start here
1. Initialize Git if needed; commit this starter as a baseline. Configure your own remote later; do not publish secrets or unreviewed assets.
2. Open the same checkout in your coding harness. Paste `docs/START_PROMPT.md` as the first task. Check that it actually reads `docs/AGENT_GUIDE.md` and `docs/STATUS.md`.
3. Complete one milestone at a time. Commit reviewed changes and update the status + evidence log before switching agents.
4. Capture real screenshots, prompts, bugs, tests and demo observations as you work. Do not invent results.

## Canonical files
- `docs/DESIGN_BASELINE_v0.1.0.md`: dated design record, immutable after publication.
- `docs/PROJECT_SPEC.md`: functional requirements and testable acceptance criteria.
- `docs/ARCHITECTURE.md`: contracts, data flow and runtime provider portability.
- `docs/LICENSE_POLICY.md` and `policy/license_rules.v0.1.0.json`: conservative draft policy and machine-readable rules.
- `docs/MILESTONES.md`, `docs/STATUS.md`: execution plan and actual handoff state.
- `docs/AGENT_GUIDE.md`: shared agent instructions; `AGENTS.md`, `CLAUDE.md`, `.github/copilot-instructions.md` are thin entrypoints.
- `docs/VIBE_CODING_LOG.md`, `docs/SUBMISSION.md`: coursework evidence and submission checklist.
- `docs/SOURCES.md`: official references, verification tasks, and uncertainty.
- `.env.example`, `.gitignore`: safe configuration scaffolding; no real credentials.

No harness's chat history is required. Keep the repository as the source of truth. Development AI subscription access is separate from runtime API access and billing.
