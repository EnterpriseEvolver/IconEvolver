# Current development state

Updated: 2026-12-11 | Baseline v0.1.0 | Codex

- Current milestone: M1 implementation and automated/live checks complete; screenshot evidence outstanding. M2 not started.
- Branch/commit: `feature/m0-m1`, `d88b2f4` (Initialize IconPress project). Clean tree at entry; agent made no commits or pushes.
- Environment: Windows, uv-managed CPython 3.12.16 and pre-existing `.venv`. Bare `python`/`py` unavailable. Windows sandbox setup failed; shell commands used approved escalation.
- Files: `pyproject.toml`, `uv.lock`, `src/iconpress/` domain/discovery/CLI, `tests/test_discovery.py`, README, `docs/m1-live-search.json`, status and evidence log.
- Implemented: bounded keyword discovery; nullable normalized metadata; exact CC license versions; Commons/Flickr discovery identities; deduplication and visible conflicting claims; CLI empty/error messages. No images downloaded or sent to models.
- Verification: `uv run --no-sync pytest -q` -> 43 passed in 0.21s; `uv lock --check` -> passed; `git diff --check` -> passed (Git LF/CRLF warning only). `.venv\Scripts\python.exe --version` -> Python 3.12.16.
- Live command: `$env:PYTHONPATH='src'; .venv\Scripts\python.exe -m iconpress 'cat' --limit 3 --live` -> exit 0, three real records; preserved CC BY 2.0 and BY-NC-SA 2.0. Evidence: `docs/m1-live-search.json`, captured 2026-12-11T21:51:14.563552+00:00. No paid/model calls.
- Iterations: first tests -> 37 passed, 4 setup errors from oversized pytest parameter IDs on Windows. Compact IDs -> 39 passed; endpoint guard tests -> 43 passed. `uv venv --python 3.12` refused to replace existing environment. `uv sync --group dev` removed five unrelated packages; restored at recorded versions. README uses `uv sync --locked --inexact --group dev` to preserve them.
- Limitations: no source corroboration, eligibility, UI, AI, export or packaging. Only canonical Commons `/wiki/File:` and Flickr photo identities recognized; other identities stay unknown. Conflicting claims retained separately. Redirects refused outright; timeout is per socket operation. Full dependency vulnerability audit and screenshot outstanding. No clean-machine test claimed.
- Next action: capture real CLI/test screenshot for M1, user review/commit, then M2 exact-file Commons corroboration and fail-closed policy. Evidence log: E001.

## Handoff template (replace current state at each stop)
Date/time; harness/model (if known); branch/commit; milestone; completed changes/files; exact commands and actual results; known failures/risks; user decisions; next smallest task; evidence log entry IDs. Never include credentials.
