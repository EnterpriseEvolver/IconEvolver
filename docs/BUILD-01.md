# BUILD-01 â€” release security checks

**Owner** â€” release maintainer. An independent human maintainer other than the change author is the default reviewer. [BUILD-01 v3](#solo-maintainer-procedure) adds an owner-signed alternative for one named finding. Review the exact source, actual Windows payload and applicable operational evidence. A preview is never a release approval. [Standing decisions](#standing-decisions) are an opt-in local alternative for three exact findings.

## Windows x64 setup

Use a fresh, isolated checkout on a disposable Windows x64 worker with Git, PowerShell 7, Python 3.12, Windows SDK tools and a working Tk desktop. Keep signing credentials, app profiles, customer material and deployment secrets off untrusted workers. Review the workflow, scanner pins and policy changes before trusting the result. Run CodeQL only where licensed. Use the public project's hosted job or a licensed private runner.

```powershell
py -3.12 -m pip install --only-binary=:all: --require-hashes --no-deps -r security/uv.txt
uv sync --locked --python 3.12 --group dev --extra ai --extra community
.venv/Scripts/python.exe security/bootstrap.py
.venv/Scripts/python.exe -m venv --without-pip build/build01-tools/extractor
$env:PATH = "$pwd/build/build01-tools/extractor/Scripts;" + $env:PATH
$env:CODEQL_EXTRACTOR_PYTHON_OPTION_PYTHON_EXECUTABLE_NAME = 'python'
$env:CODEQL_EXTRACTOR_PYTHON_PYTHON_PATH = "$pwd/build/build01-tools/extractor/Scripts/python.exe"
.venv/Scripts/python.exe tools/security_gate.py source
```

Bootstrap installs the Windows scanner kit in the ignored build directory. It checks downloaded archives against `security/scanners.json`, installs a separate, hash-locked scanner environment and refreshes the Grype database. Keep the extraction interpreter separate from the test interpreter to avoid treating dependencies as application code. Refresh an existing kit with `build/build01-tools/grype/grype.exe db update`. Keep the database validation and five-day age bound enabled. Review trusted upstream releases, cross-check hashes, refresh the locked tools and repeat the negative tests when rotating pins. Tool locks are separate from the application lock. Regenerate Python scanner pins on Windows x64 with `uv pip compile security/requirements.in --python-version 3.12 --generate-hashes --no-header -o security/requirements.txt`.

## Runbook

| When | Required evidence | Decision |
|---|---|---|
| Pull request, protected branch, daily or advisory response | Source mode on the exact checkout. Compare previous reports and review changed data paths, permissions and warning deltas. | Require the BUILD-01 check for the exact merge SHA. Repeat after any change. A nightly failure reopens triage on shipped versions. |
| Before signing | Prepare a fresh folder build. Run desktop mode on that exact directory. Recheck approved native input hashes, SBOM, supplier notices and previous release coverage. | Stop on incomplete inventory, missing probes, serious matches or changed bytes. |
| After signing, before distribution | Rehash and repackage the signed folder. Run release mode against the final ZIP and the Store candidate when applicable. | Verify chain, publisher, timestamp, smoke result, complete payload and hashes. Promote only the hashes in the reviewed receipt. |
| Before hosting changes and during monthly recovery drill | Host mode on a fresh, private deployed inventory. Compare with approved service versions. Verify service health, network rules, Pinecone integrity, encrypted backup age, tamper detection, alert delivery and controlled restoration. | Require independent operational evidence. Hold promotion on drift, missing evidence or failed recovery. |

The read-only workflow runs source checks on Windows. It has no release step or Azure access. The scheduled job runs on the default branch after adoption. A maintainer must require this check in the repository ruleset, protect changes to checks and pins, and require review of warnings. Keep a protected copy of detailed evidence in a restricted runner or local release workspace. Hosted logs intentionally expose only the decision and build identifiers. No automatic upload of diagnostic files, source archives, detected strings or databases.

### Native build inputs

Use the locked build group and an empty, trusted work area. Place the three exact files from [native-sources.json](../tools/native-sources.json) under `build/native-cache/`. For the compiler select the exact Windows wheel from the linked PyPI files page. The packager verifies all SHA-256 pins before extraction, compiles SQLite without FTS5 and builds zlib from upstream source. A separate interpreter tests the DLL versions, SQL read/write and the absence of the FTS5 module. The spec selects those binaries before freezing. The build rejects duplicates and verifies the archived bytes, then records versions and hashes in build information and CycloneDX. Rebuild in an empty trusted workspace after any tooling change. Never reuse a mutable compiler cache from an untrusted job.

```powershell
# Isolated unsigned preview
python tools/build_portable.py --preview
python tools/verify_portable.py --preview --report build/preview-smoke.json
python tools/security_gate.py desktop --bundle "dist/preview/<release>"

# Trusted release builder with clean source and the same tools and dependencies
python tools/security_gate.py release --bundle "dist/<release>" --archive "dist/<release>-windows-x64.zip" --msix "dist/store/<release>-x64.msix"

# Private, recently exported CycloneDX with Ubuntu debs and installed application wheels, metadata.timestamp in UTC within 24 hours
python tools/security_gate.py host --inventory "build/private/installed.cdx.json" --distro ubuntu:22.04
```

Replace placeholders with the actual release folder and Ubuntu version. Omit `--msix` only for ZIP-only review. Release mode supports the folder-based x64 ZIP. The self-extracting variant needs its own full nested inventory before promotion. The Store input is verified before Microsoft's signature. Record the Store submission identifier and final certification separately. Host mode expects a fresh, independently collected software inventory. It does not request VM credentials, retrieve private records or establish restore success.

### Policy and evidence

Each run starts at **HOLD**. A missing tool, malformed or skipped scan, stale advisory database, missing first-party language or incomplete inventory must fail the check. Any secret finding, Medium or higher Bandit result, CodeQL security result or error, script analyzer error, Python advisory, or High, Critical or unknown Grype severity requires review. A scanner exit indicating findings is parsed, never silently converted to success. Test failures also block. Warnings and lower-severity findings are retained for review. Review the actual affected component, aliases, threat boundary and reachability. Avoid counting the same issue from two feeds twice.

No blanket exception is enabled. Under the default procedure, an exception request must identify the advisory, tool/rule, exact artifact and component version, scope, evidence, compensating controls, accountable owner, independent reviewer, decision and expiry. Initial High review on the default path is limited to 30 days. The separately versioned standing path uses explicit stop conditions. Changed usage, dependencies, packaging, feeds or a missed deadline reopen review. Expanding the solo route requires a separate policy version and negative tests. A version match in a build without the affected feature stays visible to reviewers.

Locally, use the run ID in `build/build01-private/<run>/decision.json`. Preserve the commit, tree, scanner pins and invocation status, suite coverage, timestamps, private JSON/SARIF, SBOM, relevant advisory feed, hashes, signed release verification, review decision and operational attachments. Never publish the raw folder or include it in an app bundle. A local JSON receipt needs independent custody and is not a signed attestation. Limit access, retain only the required evidence, and refresh advisories before promotion.

### Negative controls

Run `python -m pytest tests/test_build01.py tests/test_store_manifest.py`. These test missing evidence, synthetic advisory and security-flow records, archive tampering, duplicate names and forbidden XML features. On a disposable reviewer checkout also exercise the scanners against a noncredential canary, a harmless test-only data-flow case and incomplete inventory. Confirm each produces a hold, repeat against a reviewed clean reference, and verify protected-branch enforcement before relying on CI. Use offline synthetic Community tests for catalog replacement and restore. Release acceptance still requires independent service and recovery checks.

### Component review before promotion

Use the build interpreter with the locked build group, including PyInstaller, for desktop and release checks. The frozen application excludes Pillow's optional ImageMath wrapper and native module. Both the freezer and the desktop review inspect the actual executable archive, its Python module table and loose files. The review rejects missing inventory coverage or a reintroduced module. The source dependency check continues to report advisories against the full Python distribution.

SQLite feature evidence applies only to the reviewed desktop DLL. The native probe checks compile options, confirms a missing FTS5 module and exercises normal SQL. Recheck for duplicate libraries, update the SBOM and repeat for every candidate. Assess the host independently. Only the signed standing procedure below can reuse the two SQLite decisions.

A branch check can be running correctly and still return HOLD. An advisory finding requires a patched pin or a decision under the applicable procedure below. Public logs show step names and decision categories. Run the same command in the restricted workspace for full evidence.

### Recording exposure for each environment

Use the [environment-specific threat model](COMMUNITY_THREAT_MODEL.md#build-01-distinguish-a-dependency-finding-from-product-exposure) to decide which artifact and which process the evidence covers. Record one row per advisory and environment in the restricted evidence folder. Include the pin or installed version, component location, affected feature, user-controlled inputs, direct and indirect execution path, impact, evidence digest, product-specific assessment, owner and review trigger. Leave missing evidence under investigation. Record source check and promotion decisions separately.

The procedure below replaces the former solo-review restriction for this one case. The default review requirements apply outside the named procedures.

### Advisory-only Bandit and ShellCheck reports

BUILD-01 records raw exit codes and keeps full scanner output in the restricted evidence directory. Exit 1 can mean that a scan completed and reported diagnostics. Validate both the report and its exit. Only Bandit Low results with complete Python file coverage, consistent counts and no scanner errors, or ShellCheck warning, info and style results against the supplied scripts, are nonblocking. Unknown levels, inconsistent exit codes, unreadable or missing reports, incomplete Bandit coverage and scanner failures block. Bandit Medium or High results and ShellCheck errors still block. All other command requirements continue to apply.

When Pillow alone requires review, the unsigned context binds the nonblocking counts and a digest of scanner rule, relative path, line and severity. Raw paths and snippets stay private. Changed diagnostics require a matching new decision. An unsigned request stays on HOLD. A historical replay is for diagnosis only. Run a clean source check on the corrected commit for the owner packet. Independently check the final package in release mode.

[SQLite review background](BUILD-01-SQLITE-PROPOSAL.md) records the earlier proposal. Use the standing procedure below for the current desktop feature checks.

## Solo-maintainer procedure

**BUILD-01/solo-pillow/v3** covers exactly the single pip-audit finding for Pillow 13.0.0, CVE-2026-137940 (GHSA-rr9w-vmjp-9cg9), with an empty fix list. Refresh the feed and check upstream on decision day. Close this path as soon as a fix appears. No other dependency, advisory, tool, guest OS, host inventory, preview, failure or second blocking finding qualifies. Preserve the original scanner HOLD and raw evidence. The distinct **PASS WITH EXCEPTION** outcome returns success for that exact check. A clean run returns PASS. An incomplete run or a missing signature stays on HOLD.

### Who reviews and decides

1. Record the technical author's assessment. Use separate rows for the full installed interpreter, development, build and CI, and the actual Windows package. Trace untrusted input through direct, indirect and dynamically loaded operations. Check the upstream report, current fix availability, negative tests and residual impact.
2. Ask a different model in a fresh session to challenge the evidence before seeing the first conclusion. Record provider, exact model ID, timestamp, instructions, what it inspected, what it actually tested, counterexamples, limitations and recommendation. Keep sensitive data out of the request and obtain authorization for the specific destination and costs. An unavailable or inconclusive review, disagreement, wrong scope, outstanding issue or unverified control keeps HOLD. Resolve objections and obtain a fresh challenge when necessary.
3. The solo maintainer checks both reports, resolves all issues in writing and decides whether to wait or accept the named residual risk. A model cannot sign. This path has one accountable human. It does not claim human separation of duties. The gate verifies the distinct declared model IDs, closed challenge, report digests and trusted owner signature. The owner attests that the two models really differed, that their reports are genuine and that the resolution is accurate.

### What a signature covers

Run the ordinary check on a trusted, clean checkout. When Pillow alone holds an otherwise complete check, use the restricted `solo-context.json` saved beside the run's `decision.json`. Verify the scope independently. Logs, approval files and evidence stay out of the product and repository.

- **Source** binds the exact commit and tree, lock, interpreter platform and version, installed Python package name/version inventory, scanner configuration, vulnerability database build and audited component row including advisory wording. Assess exposure in the full Python environment. Restrict build inputs, use isolated builders and avoid affected arithmetic on untrusted data.
- **Release** requires a separate decision after normal signature, publisher, timestamp, archive, smoke, SBOM, runtime and inventory checks. It covers the exact signed EXE, ZIP, SBOM and optional MSIX bytes. Both affected ImageMath modules must be absent. The source signature cannot promote artifacts, authorize Azure or replace Store certification. A rebuilt or re-signed package needs fresh review.
- **Time** is UTC, at most 60 days from the technical review, including time spent obtaining a signature. No automatic renewal. A changed scope, advisory, fix, feed or usage reopens review. Refresh before promotion. Revoke the decision if compensating controls lapse or evidence changes outside automated detection. A past green run is historical evidence only.

### What happens at expiry

The 60-day limit applies to future BUILD-01 checks. At the exact UTC expiry, a recheck with the same outstanding finding returns HOLD. A shorter deadline is valid. Signing later leaves less time. Version 3 uses a new policy ID and signature namespace, so older decisions cannot inherit the longer window.

Recheck before deploying. Previously installed copies continue to run. The desktop app does not read the approval or contact the gate. Expiry does not withdraw a download or remediate installed software.

### How the owner signs on Windows

1. Use a dedicated, passphrase-protected Ed25519 key controlled by the owner, separate from application signing. Provision the trusted public key outside the candidate checkout and confirm its fingerprint independently. Keep the private key off CI and outside chat. Do not accept a verification key from the decision file. Run the verifier from a trusted checkout. The default configuration has no authorized approval.
2. Place three distinct Markdown reports in a private folder outside Git. `assessment.md` documents the exact controls, remaining risk, artifacts and evidence. `model_review.md` contains the independent challenge. `owner_resolution.md` is your resolution of every finding, reason for accepting the residual availability risk, deadline and upgrade owner. Preserve original bytes.
3. Replace all placeholders with the actual, reviewed values. Confirm closure only after checking both reports. Use `YYYY-MM-DDTHH:MM:SSZ` for the two timestamps. The preparer writes an **unsigned** record and refuses to overwrite an existing one.

```powershell
$context = 'FULL-PATH-TO-HELD-RUN\solo-context.json'
$case = 'FULL-PATH-TO-RESTRICTED-EVIDENCE'
$ownerKey = Join-Path $env:USERPROFILE '.ssh\build01-owner'
$env:BUILD01_OWNER_PUBLIC_KEY = (Get-Content "$ownerKey.pub" -Raw).Trim()
ssh-keygen -lf "$ownerKey.pub"
.venv/Scripts/python.exe tools/solo_review.py $context $case --author-model AUTHOR-ID --reviewer-model REVIEWER-ID --reviewed REVIEW-UTC --expires EXPIRY-UTC --confirm-closed
if ($LASTEXITCODE) { throw 'No decision prepared' }
Get-Content "$case/decision.json" -Raw | ConvertFrom-Json | ConvertTo-Json -Depth 10
Get-FileHash "$case/*.md" -Algorithm SHA256
```

4. Compare every field and digest. Only the owner runs the signing command. OpenSSH creates a detached signature for the exact byte stream in a dedicated namespace. Enter any passphrase directly in your terminal. If you decline, leave the request unsigned.

```powershell
ssh-keygen -Y sign -n iconevolver-build01-solo-v3 -f $ownerKey "$case/decision.json"
if ($LASTEXITCODE) { throw 'Signing failed' }
.venv/Scripts/python.exe tools/security_gate.py source --solo $case
```

5. For release use a separate release context and folder with the full release command above plus `--solo $case`. Local verification checks the three report hashes again. Archive the decision, signature, context, public key fingerprint and restricted evidence together under independent custody.
6. For a hosted source recheck, the maintainer may provision repository configuration variables `BUILD01_OWNER_PUBLIC_KEY` (one public line), `BUILD01_SOLO_DECISION` (exact single-line ASCII record, no extra newline) and `BUILD01_SOLO_SIGNATURE` (complete detached signature). No signing material or private reports on the runner. CI verifies the signed digests as owner attestations and recalculates its own scope. The same receipt applies only if every field matches. Signature verification uses the protected trust anchor, never an approval-supplied key. Store no personal text in public values. Revoke by clearing the decision and signature, rerunning the gate and retiring all local copies. Protect workflow, key enrollment and branch rules against tampering. A malicious administrator or modified verifier is outside this trust boundary.

[OpenSSH signing and verification](https://man.openbsd.org/ssh-keygen.1) Â· [GitHub Actions variables](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#vars-context)

## Standing decisions

Use this option when a sole maintainer accepts one specific residual risk until the next stable release. Review the [three pins](../security/standing-controls.json). There are two independent decisions. Each stays on HOLD until you sign it once. The older solo procedure keeps its own deadline and signature format. The standard gate, GitHub workflow, host review and installed desktop apps are unchanged.

| Decision | What you accept | What BUILD-01 must verify each time |
|---|---|---|
| Pillow | The complete Python environment contains the advisory. The packaged app excludes the affected arithmetic implementation. Process isolation also limits crashes and slow decodes on the covered input paths. | Exact locked distribution and single unfixed advisory. Check usage, pinned control files and passing decoder tests. Check the frozen payload during desktop inspection and again with the final release smoke test. |
| SQLite | The two desktop version matches require FTS5. The reviewed Windows DLL omits it. | Exactly both reviewed High findings, same wording, component, version, path and no known fix. Require the reviewed PE section hashes, one manifest-bound DLL, SQL read/write, matching loaded source ID, disabled compile option, no FTS5 modules and exactly the expected missing-module error when creating an FTS5 table. |

A fresh run keeps all scanner results. A qualifying run records **PASS WITH EXCEPTION**, its original holds, the scope and signer fingerprints and the upstream version checked. Ordinary app changes can reuse the decision. A changed pin, relevant control, missing evidence, unrelated blocking result, additional advisory requiring review, available fix, or different stable release stops reuse. Each affected component requires a successful live HTTPS check of [PyPI](https://pypi.org/pypi/pillow/json) or the [SQLite download index](https://www.sqlite.org/download.html). Offline and ambiguous results stay on HOLD. Even a stable release that might still be affected prompts review. Upgrade and reassess before accepting a changed scope. If scans are clean, the ordinary PASS path applies.

### One-time local setup

1. Start with a reviewed, clean, isolated commit. Use a trusted local worker and the locked interpreters from the runbook. Set `BUILD01_STANDING_DIR` to a private folder outside the checkout. Set `BUILD01_OWNER_PUBLIC_KEY` from your separately protected, trusted Ed25519 public key. Keep the private key away from untrusted runners. Use the local option only on a worker you trust with access to the approvals.
2. Run the normal source and preview desktop commands above with that environment, or add `--standing <private-folder>` to each command. The first eligible runs stop on HOLD and write unsigned `pillow.request.json` and `sqlite.request.json` respectively under their own `build/build01-private/<run>/`. Check each receipt, scanner reports, latest versions, feature evidence and request before deciding. A request alone is insufficient. Review any missing stage before signing.
3. For each accepted scope, copy the exact request bytes to `pillow.json` or `sqlite.json` in the private folder. Sign only the decision you accept. For example, with `$ownerKey` pointing to your own protected key, run this once per accepted component, changing `$component` for the other decision.

```powershell
$component = 'pillow'
$file = Join-Path $env:BUILD01_STANDING_DIR "$component.json"
Get-Content -Raw $file
ssh-keygen -Y sign -n iconevolver-build01-standing-v1 -f $ownerKey $file
```

4. Keep the detached `.json.sig` next to its document. Rerun the checks, then use release mode on the exact signed ZIP and any Store package before promotion. A combined release with both holds needs both signatures. Release checks always include the ordinary signing and smoke requirements. Revoke by removing the decision and signature from trusted use, or retiring the public key. Recheck before promotion. Keep the directory and private build evidence out of source control.

The guard depends on a trusted checkout, verifier, signing identity and live publisher metadata. Protect them separately. The gate verifies approval and evidence at build time. It has no mechanism to disable installed apps.

### Hosted source verification

M14 runs the same source checks on Windows for pushes and pull requests. The source gate can reuse only the reviewed Pillow finding. Keep the owner private key, desktop approvals and raw reports outside GitHub. A repository administrator pins three **public** Actions variables. Anyone able to run workflow code may read these values.

| Repository variable | Value |
| --- | --- |
| `BUILD01_STANDING_KEY` | Trusted OpenSSH Ed25519 public key, algorithm and public data only. Verify its fingerprint independently. |
| `BUILD01_STANDING_PILLOW` | Base64 of the exact approved Pillow JSON bytes. |
| `BUILD01_STANDING_PILLOW_SIG` | Base64 of the detached SSH signature over those bytes. |

The workflow uses a fresh runner temporary directory outside the checkout. With no standing inputs, the existing standard and single-review procedures apply. Missing, partial, stale or mismatched proof cannot authorize a finding. Git attributes reproduce the exact approved bytes on fresh checkouts. After changing a control, review the new scope. Avoid normalizing line endings in the verifier. Removing the trust anchor disables reuse of its signatures. Recheck before promotion.

Protect the workflow, verifier, repository variables and required checks. Review changes to them before merging. A repository administrator with control of both the key pin and the workflow remains trusted. The hosted job checks source. Run the desktop and final release checks separately on the intended package.

### Desktop and Store signing identities

Verify the ZIP's executable using Authenticode, a trusted timestamp and the SHA-256 of the DER-encoded subject from the independently verified v0.7.14 portable release. This commitment permits certificate renewal under the same identity. A new identity requires owner review. The Store manifest retains its separately reserved Microsoft publisher, product name, architecture and package version. Keep MakeAppx validation enabled. Microsoft signs the final Store package.

When auditing a Store ZIP directory, compare against the physical names MakeAppx emits for spaces and plus signs. Never unescape untrusted member names. Reject collisions, unapproved alternate path spellings, missing files, changed bytes and additional payload. The portable ZIP follows the original plain-name validation. Verifier changes require fresh decisions for both previously accepted scopes.
