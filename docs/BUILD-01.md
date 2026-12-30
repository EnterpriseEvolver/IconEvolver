# BUILD-01 — release security checks

**Owner** — release maintainer. **Independent reviewer** — a maintainer other than the change author. A signed release needs evidence for its exact source tree, its actual Windows payload and the applicable operational checks. A preview is never a release approval.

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

No automatic waiver is enabled. An exception request must identify the advisory, tool/rule, exact artifact and component version, scope, evidence, compensating controls, accountable owner, independent reviewer, decision and expiry. Initial High review is limited to 30 days. Changed usage, dependencies, packaging, feeds or a missed deadline reopen review. Any future machine exception requires a separate policy change and negative tests. A version match in a build without the affected feature stays visible to reviewers.

Locally, use the run ID in `build/build01-private/<run>/decision.json`. Preserve the commit, tree, scanner pins and invocation status, suite coverage, timestamps, private JSON/SARIF, SBOM, relevant advisory feed, hashes, signed release verification, review decision and operational attachments. Never publish the raw folder or include it in an app bundle. A local JSON receipt needs independent custody and is not a signed attestation. Limit access, retain only the required evidence, and refresh advisories before promotion.

### Negative controls

Run `python -m pytest tests/test_build01.py tests/test_store_manifest.py`. These test missing evidence, synthetic advisory and security-flow records, archive tampering, duplicate names and forbidden XML features. On a disposable reviewer checkout also exercise the scanners against a noncredential canary, a harmless test-only data-flow case and incomplete inventory. Confirm each produces a hold, repeat against a reviewed clean reference, and verify protected-branch enforcement before relying on CI. Use offline synthetic Community tests for catalog replacement and restore. Release acceptance still requires independent service and recovery checks.

### Component review before promotion

Use the build interpreter with the locked build group, including PyInstaller, for desktop and release checks. The frozen application excludes Pillow's optional ImageMath wrapper and native module. Both the freezer and the desktop review inspect the actual executable archive, its Python module table and loose files. The review rejects missing inventory coverage or a reintroduced module. The source dependency check continues to report advisories against the full Python distribution.

SQLite feature evidence applies only to the reviewed desktop DLL. The native probe checks compile options, confirms a missing FTS5 module and exercises normal SQL. Recheck for duplicate libraries, update the SBOM and repeat for every candidate. Assess the host independently. A feature probe never automatically exempts a scanner finding.

A branch check can be running correctly and still return HOLD. An advisory review requires a patched pin or the documented independent decision. Public logs show step names and decision categories. Run the same command in the restricted workspace for full evidence.
