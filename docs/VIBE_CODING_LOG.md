# Vibe-coding evidence log

Record actual prompts, responses, iterations and tests. This is a factual record, not a synthetic transcript. Screenshots belong in `docs/screenshots/` after reviewing for credentials and personal data. Include failed iterations and rationale.

## E000 — 2026-12-10 — planning in ChatGPT
- User goal: build a small LangChain Windows icon tool using openly licensed images, with source licensing as critical path for Week 1.
- Decisions: renamed IconForge to IconPress; EnterpriseEvolver.ai publishing; future iOS; rejected a generic analytics dashboard as low-value; adopted License Compatibility Advisor; separate shared specs from coding harness entrypoints.
- Result: versioned design and starter specification; no app implementation or tests yet.
- Lesson: prioritize data operations with genuine user value, deterministic fail-closed policy, and explicit runtime vs coding-model separation.
- Evidence: this planning conversation (user can capture relevant screenshots); no screenshots claimed yet.

## Entry template (append, do not erase previous evidence)
- ID / date / milestone / agent harness / model if known:
- Exact user prompt (redact credentials):
- Agent proposal / changed files:
- User correction or iteration and why:
- Commands / actual results / test counts / failures:
- Before/after observation:
- Screenshot path or evidence link:
- Git commit (if available):
- Learning / next action:

## E001 — 2026-12-11 — M1 — Codex

- Exact user prompt: "Let's continue IconPress development with stage M1"
- Read shared guide, all listed canonical requirements, design baseline and policy JSON. Entry branch `feature/m0-m1`, commit `d88b2f4`, clean tree; no application or tests existed.
- Added domain discovery contracts, exact CC URI normalization, source identity/deduplication, visible license conflicts, injectable bounded Openverse client, explicit opt-in live CLI, synthetic offline tests and locked development dependencies. Updated README, status and log. Policy and agreed scope unchanged.
- Environment: shell and node kernel failed with sandbox setup errors; approved escalated shell worked. `uv python list --only-installed` found CPython 3.12.16. `uv venv --python 3.12` refused an existing `.venv`. `uv sync --group dev` removed unrelated packages; restored with `uv pip install lxml==6.2.1 pdf2image==1.17.1 pillow==13.0.0 python-docx==1.2.0 typing-extensions==4.16.0`. Instructions now use `--inexact`.
- Test iteration: `uv run pytest -q` -> 37 passed, 4 setup errors (oversized pytest parameter IDs exceeded Windows path limits). Compact IDs -> `uv run --no-sync pytest -q`: 39 passed. Added endpoint guard/tests -> final 43 passed in 0.21s. `uv lock --check` passed. `git diff --check` passed with Git LF/CRLF warning only.
- Live: free PowerShell `Invoke-WebRequest` to Openverse returned actual metadata. `$env:PYTHONPATH='src'; .venv\Scripts\python.exe -m iconpress 'cat' --limit 3 --live` -> exit 0, three records. Stored actual metadata output in `docs/m1-live-search.json`, UTC retrieval 2026-12-11T21:51:14.563552+00:00. Preserved unsupported BY 2.0 and NC terms; nothing marked eligible.
- Reference consulted: https://docs.openverse.org/api/reference/ and actual API response schema. Runtime uses standard library only; no third-party HTTP/model SDK. Full dependency audit deferred.
- No artwork downloads, credentials, model calls, paid calls, commits or pushes. No screenshots captured; screenshot evidence outstanding. Live JSON is evidence, separate from synthetic fixtures. No user correction or scope expansion.
- Next: finish screenshot evidence and user review/commit; M2 source corroboration and policy. Learning: inspect existing environments before syncing, and keep pytest parameter IDs short on Windows.
