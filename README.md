# IconPress — implementation starter v0.1.0

M1 implements metadata-only Openverse discovery with a command-line interface and offline tests. Source corroboration and eligibility follow in M2. No image download, AI, GUI or export exists yet. See `docs/STATUS.md` for verified results.

## Run M1 on Windows (PowerShell)

Requires Python 3.12+ and uv. From the repository root:

```powershell
uv sync --locked --inexact --group dev
uv run --no-sync pytest -q
$env:PYTHONPATH = 'src'
uv run --no-sync python -m iconpress 'blue square' --limit 10 --live
```

`--live` explicitly enables one free Openverse metadata request: at most 20 records, 15-second socket timeout and 2 MB response limit. No API key is needed. Redirects and non-search endpoints are refused. Errors go to stderr with exit code 1; empty searches return an explanatory message. Tests use only synthetic metadata and mocked HTTP. Runtime uses Python's standard library; development dependencies are pinned in `uv.lock`. `--inexact` preserves unrelated packages in existing environments.

JSON includes original and normalized license claims, source identity when recognized, attribution, dimensions, restrictions and warnings. Missing values stay null; unsupported versions remain unchanged. Duplicate recognized source files with matching license claims collapse; conflicting claims remain visible with warnings. Unknown source identities remain separate. Discovery identity is a claim, not source corroboration or authorization. Metadata URLs are never downloaded or rendered by M1.

Actual live evidence: [docs/m1-live-search.json](docs/m1-live-search.json), separate from synthetic test fixtures. API reference: [Openverse documentation](https://docs.openverse.org/api/reference/).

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
