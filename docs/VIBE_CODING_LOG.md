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

## E002 — 2026-12-11 — M2 — Codex

- Exact user prompt: "Ok- I created and switched to a new branch - let's do m2 now"
- Entry: clean `m2-src-corroboration-and-policy`, commit `cde2f0c`. Read guide and all canonical documents/rules, actual source and tests. No user changes overwritten; no commits/pushes/paid calls.
- Added Commons exact-file verifier, safe shared HTTPS transport, frozen evidence/preferences/decision contracts, strict versioned rules validator and deterministic decisions with human explanations/obligations. Moved license normalization into domain so policy imports no discovery/provider/UI code. Added core editor guard with fresh source/policy checks, source hash, byte/pixel/type/frame/decode validation; synthetic raster bytes reach only injected mock editors. CLI supports `--verify`, `--source wikimedia`, notice/use/software-context preferences, evidence and counts. Runtime dependency: Pillow 13.0.0, verified against official docs/PyPI and successful PNG/JPEG tests.
- Live iterations: Commons Openverse records use numeric `w/index.php?curid=` links, so added exact page-ID support. Initial source responses failed closed because current MediaWiki emits revision-history continuation and known UTM tracking fields on original media URLs. Accept the explicitly requested current revision only; do not follow continuation. Canonicalize only the exact known three tracking values, preserve raw snapshot, and reject other query variants. Added offline regression cases. Source snapshots request only relevant licensing/attribution fields, excluding unrelated GPS/description data.
- Commands: `uv lock`; `uv sync --locked --inexact --group dev`; repeated `uv run --no-sync pytest -q`. First M2 suite: 111 passed; shared transport tests: 139 passed; CLI/JPEG/animation/tampering additions: 143 passed. Final run: 143 passed in 0.47s. `uv lock --check` passed; `git diff --check` passed (LF/CRLF warning only). All automatic tests offline; generated PNG/JPEG fixtures and synthetic metadata only.
- Live evidence command used Python with `PYTHONPATH=src`: `OpenverseClient().search('red panda', 20, source='wikimedia')`, then `CommonsVerifier().verify(asset)` for an exact BY-SA 4.0 raster and `evaluate` with both notice obligations accepted. Page https://commons.wikimedia.org/w/index.php?curid=49492464, revision 1290230660, final metadata retrieval 2026-12-11T22:18:15.530623+00:00, decision eligible. Changing preferences on retained evidence -> blocked (credit/share declined), blocked (share declined), review (brand). Actual evidence and complete snapshots/hashes saved in `docs/m2-live-corroboration.json`. No live image downloaded; no model called.
- Dependency review: queried public PyPI JSON for each lockfile package's exact version, license and known advisories. Old pytest 8.3.5 reported GHSA-6w46-j5rx-g56g / PYSEC-2026-1845, same UNIX temporary-directory issue fixed in >=9.0.3. Updated to current 9.2.0 and reran suite successfully. Final review covers seven third-party packages, zero reported advisories; retained in `docs/m2-dependency-review.json`. Metadata snapshot is not a comprehensive audit. Existing unrelated environment packages preserved with `--inexact`.
- Screenshot attempt: read computer-use skill/guidance/API/confirmations; `@oai/sky` node initialization failed with kernel reset. Alternate supported `cua.getState()` also failed: Windows sandbox `helper_unknown_error: setup refresh had errors`. No UI automation occurred, no screenshot captured or fabricated.
- Outcome: metadata and source identity now drive explainable fail-closed policy; UI approval flags cannot authorize editor calls. Rejected/stale/mutated assets, changed policy/source, unsafe images, redirects/private DNS, unsupported/ambiguous licenses, missing evidence and notice refusals tested. Public domain and AI screening remain unavailable; export notices belong to M5. Policy dataset unchanged, no legal scope expansion. No user correction.
- Next: user reviews/commits, genuine screenshot when runtime is available, then M3 advisor UI. Lesson: check live source URL/metadata variants early; keep exact identity and conservative rejection while handling documented response structure.
- Final end-to-end CLI smoke: `python -m iconpress 'Red Panda at Singalila National Park' --source wikimedia --limit 1 --live --verify --accept-credit --accept-share-alike --use commercial --software-license MIT` -> exit 0; policy 0.1.0; eligible 1/review 0/blocked 0; exact page 49492464 and revision 1290230660. Final offline suite after documentation: 143 passed in 0.39s; lock/diff checks passed.

## E003 — 2026-12-11 — M2 screenshot retry — Codex

- Exact user prompt: "try the M2 screenshot capture test again"
- Read shared guide, canonical specification/architecture/policy/milestones/status/log/baseline and rules; inspected working-tree status and test configuration. Preserved existing M2 changes.
- Retried `cua.getState()`: kernel exited code 1 before UI access; stderr: `windows sandbox failed: helper_unknown_error: setup refresh had errors`.
- Retried computer-use skill initialization via `import('@oai/sky')` in Node: trusted Node process exited unexpectedly; kernel reset. Earlier Node file read and ordinary shell read also failed with sandbox setup errors. Escalated PowerShell access worked.
- Outcome: screenshot capture remains blocked at runtime initialization; no window observed, screenshot saved or fabricated. No application code changed, tests rerun, network/model/paid calls, commits or pushes. Updated STATUS.md and this log only.
- Next action: retry after the host sandbox/UI runtime is repaired or restarted; capture a genuine M2 session in docs/screenshots/ and review it for secrets/personal data. Existing 143-test result remains historical E002 evidence.
## E004 — 2026-12-11 — Screenshot sandbox diagnosis — Codex

- User asked why restarting VS Code did not fix capture and what else to do.
- Read recent local sandbox diagnostic error lines and inspected `.git` ACL/owner with `Get-Acl`; no permission changes made.
- Confirmed underlying error: deny ACE update on `D:\git\IconPress\.git` cannot open target with `READ_CONTROL | WRITE_DAC`, Access denied (OS error 5). Owner is `JONLAPTOP25\CodexSandboxOffline`; shell account is `JONLAPTOP25\jonat`. This is a persistent repository-directory permission issue, rather than a demonstrated screenshot or M2 application defect.
- Public Codex issue reports corroborate that the generic setup-refresh failure can block both shell and UI kernels, but local logs establish this machine's specific ACL failure. No runtime-file sharing violation observed in the selected local errors.
- Updated shared status and evidence. No code/tests/ACL changes, commits or pushes. Next: user repairs ownership/permissions for the specific `.git` directory, then retry ordinary sandbox command and screenshot initialization.
## E005 — 2026-12-11 — M2 screenshot retry after permission repair — Codex

- User prompt: "ok - retry the screenshot capture"
- Ordinary sandbox shell reads and sky initialization/list_windows now succeeded. No ACL changes performed by agent.
- `uv run --no-sync pytest -q` failed opening uv cache lock (Access denied). Direct `.venv/Scripts/python.exe -m pytest -q` yielded 142 passed, 1 setup error from existing pytest temp permissions plus cache warnings.
- Retried `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider --basetemp=<fresh temporary directory>`: exit 0, 143 passed in 0.31s. Saved actual output and scope to docs/screenshots/m2-test-session.txt.
- Tried displaying report in Notepad++ (shell-launched hidden viewer did not appear as a new target), then supported sky launch of Notepad and file-open dialog. Accessibility reported Notepad, but screenshot pixels showed VS Code; click failed with `coordinate input geometry is unavailable`. Stopped rather than save a mislabeled screenshot or continue with unreliable coordinates. No screenshots saved; no user documents modified by typing. No application code changes, paid/model calls, commits or pushes.
- Next: resolve capture/window targeting or manually capture the saved test report. M3 remains next development milestone. Shared status updated.
## E006 — 2026-12-11 — M2 screenshot captured — Codex

- User explained switching foreground to VS Code during an approval, authorized another retry and requested no repeated approval questions for authorized work.
- Re-read guide/canonical state and inspected working tree. Used the computer-use skill and supported sky APIs. Refreshed Node sky binding, selected returned Notepad window, activated and observed its existing file-open dialog, opened the existing test report and captured actual window state.
- Visual inspection confirmed the screenshot matched Notepad's M2 report and showed exit 0 / 143 passed in 0.31s. Saved original screenshot bytes without editing to `docs/screenshots/m2-offline-tests.jpg` (image/jpeg, 75,858 bytes). Saved image shows the test report, no credentials or personal document contents. Other Notepad tabs were preserved.
- Screenshot records the actual E005 offline test run, not a new run. Report remains `docs/screenshots/m2-test-session.txt`. No application code changes, model/paid/network calls, commits or pushes. No permissions changed. Previous claim of a capture/window-targeting defect remains unconfirmed; user foreground switching explains the observed mismatch and this retry succeeded.
- Updated STATUS.md to close M2 screenshot blocker. `git diff --check` run after documentation update. Next milestone: M3 advisor UI following user review/commit of M2.
## E007 — 2026-12-11 — M1/M2 product-owner acceptance evidence — Codex

- User requested no permission questions, actual feature evidence and multiple screenshots as appropriate, tested from a product-owner perspective. Clarified earlier Notepad report was weaker evidence; retained it as historical and superseded it.
- Read shared guide/canonical docs/policy, inspected actual CLI/domain/policy/test sources and working tree. Added `tools/capture_m2_evidence.py`, an explicitly labeled QA execution runner (not M3 product UI). It executes actual discovery CLI, live core verification/policy and pytest; displays returned values and actual subprocess output, retaining full evidence.
- First hidden shell launch yielded no targetable runner. Direct sandbox execution exposed `_tkinter.TclError: Can't find a usable init.tcl`; files existed. Same direct venv command with approved escalation launched successfully. No installations, security/ACL changes or user-document edits.
- Execution: `.venv/Scripts/python.exe tools/capture_m2_evidence.py --live`. Actual CLI subprocess `python -m iconpress cat --limit 3 --live` -> exit 0, three live records with exact unsupported BY 2.0 and BY-NC-SA 2.0 declarations preserved. Live `OpenverseClient.search('Red Panda at Singalila National Park', 1, source='wikimedia')` plus CommonsVerifier -> page 49492464, revision 1290230660, BY-SA 4.0 corroborated, retrieved 2026-12-11T23:25:08.687519+00:00.
- Seven same-asset policy checks matched expected status: eligible with obligations accepted; blocked when credit declined; blocked when share-alike declined; review for brand use; review for controlled missing evidence; review for controlled expired evidence; blocked for controlled invalid policy. Negative alterations explicitly labeled; no source outage claimed.
- Fresh actual subprocess `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider --basetemp=<fresh temporary directory>/tests` -> exit 0, 143 passed in 0.34s. Full exact arguments/stdout retained in session.json. No additional tests added for the QA display.
- Captured real QA window with supported sky APIs. Observed and visually inspected each tab before saving original JPEG bytes: `docs/screenshots/m2-product-owner/01-live-discovery.jpg`, `02-source-corroboration.jpg`, `03-policy-decisions.jpg`, `04-offline-suite.jpg`. No credentials or unrelated personal documents visible. Full source evidence/decisions and raw CLI output retained in `session.json` and `discovery-cli.stdout.json`. Added evidence README with acceptance table, reproduction and limits.
- Product assessment: checked CLI/core behavior passes; user-facing advisor/gallery, LangChain, image editing, export and packaging still unavailable. Source corroboration is not ownership clearance. No live artwork downloads, paid/model calls, commits or pushes. QA window left open for review. M3 is next after M2 review/commit.
- Validation after documentation: Python compile check, retained JSON decision/output assertions and `git diff --check` (results recorded in final response).