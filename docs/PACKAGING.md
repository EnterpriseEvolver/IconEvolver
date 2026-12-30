# IconPress 0.5.0-M6 for Windows x64

Windows builders must first prepare the [pinned native inputs and BUILD-01 checks](BUILD-01.md). Run the release check on the exact final package before publishing.


## E180 - Final Store draft saved

Partner Center now displays only IconEvolver-0.7.2-M6-x64.msix, Validated,
Packages Complete. All six sections are Complete and Submit for certification is
enabled. Saved after upload/analysis; the refreshed form enabled Save and returned
to the overview. Superseded 0.7.0/0.7.1 draft entries were automatically removed
by Save because the newer package covers the same customers; local recovery
artifacts are preserved. Evidence: screenshots/store-072/ready-overview.jpg.
The four previously saved 0.7.1 feature screenshots remain the listing assets;
the refreshed 0.7.2 guides and UI QA captures are bundled with the final app.

Installed 0.7.2 offline runtime also passed all 18 checks (frozen true); Windows
registered version 0.7.2.0/status Ok. Evidence:
build/msix-local-test/installed-072-self-test.json, installed-072.jpg and
upgraded-library-072.jpg. Existing artwork and holiday order retained.
Post-packaging focused suite: 32 passed, 4 skipped. Full unchanged runtime suite
previously passed 589 tests. git diff --check passed. No source commit or push.

Ready for certification review/submission. No certification/publication performed.
The restricted runFullTrust capability still needs Microsoft's certification
approval; final Store-signed acquisition/clean-machine test remains future work.

## December 19 final 0.7.2 candidate (E178-E179)

The coordinated endpoint migration succeeded. Current portal:
https://enterpriseevolver-iconevolver-community.eastus.cloudapp.azure.com/
The same itch.io OAuth application 3173/client ID is renamed IconEvolver Community
and uses the new callback. Owner sign-in round trip succeeded; public HTTPS,
/rules and /catalog-generation return 200. Catalog generation 4/two listings agree
with EnterpriseEvolver/IconEvolver-Community and the actual desktop loader returns
both listings. Same IP/VM, owner, keys, database and public catalog IDs retained.
Certificate expires March 19, 2027 and renewal is scheduled. Private rollback backup:
/var/backups/iconevolver-origin-20261219T181930Z. Internal resource/service paths
retain legacy names for compatibility; no infrastructure replacement was needed.

Final candidate: dist/store/IconEvolver-0.7.2-M6-x64.msix, 116,159,510 bytes,
SHA-256 e3cefa6f8ed3baef0d36344b2f68d426ef57e2f28e64fc65a1b04ce53313e1e1.
MakeAppx validation, ZIP CRC and reserved Store identity/version checks passed.
Outer Store package is unsigned for Microsoft signing; embedded EXE is signed.
Signed portable: dist/final-072/IconEvolver-0.7.2-M6-windows-x64-signed.zip,
111,807,991 bytes, SHA-256
098771344758c5ea48da1d3cecb7b3324904870e5756ae6ca852395971c62e6d.
Authenticode Valid, Jonathan Silber, Microsoft timestamp; zero SignTool warnings
or errors. All 1,519 extracted file hashes and 18 offline frozen runtime checks
passed without Python on child PATH. All five external PDFs match current source
PDF bytes. Original preview and earlier artifacts remain unchanged. Runtime source
hashes match original preview; only copied EXE signature and external docs changed.

Separate signed LocalTest 0.7.1 to 0.7.2 upgrade succeeded with normal Windows
installation. Registered version 0.7.2.0/status Ok; actual installed UI launches and
retains existing artwork/holiday list. Distinct LocalTest family on this PC remains
a limitation: final Store-signed acquisition and clean-machine checks are pending.
No security/trust setting changed.

Guides now total 84 pages, including new authenticated portal/rules captures after
cutover. Final documentation ZIP: output/IconEvolver-Documentation-and-Sources_2026-12-19_Final.zip;
117 file hashes/ZIP CRC verified, 112,859,041 bytes, SHA-256
c0fc890f7f41c2bcd7b23f3b15b02f597f2ab373c0a15a276579b53425319420.
Prior review bundle/PDF history retained. Rendered current Community cover, portal,
rules and sources for visual inspection. No new paid generation or public listing.

0.7.2 is uploaded to Partner Center; final validation/Save must be confirmed before
calling the draft submission-ready. No certification/publication or source push.
Earlier readiness checkpoints below are historical and superseded by this one.

## Run the private build

Use `dist/IconPress-0.5.0-M6-windows-x64.zip` for the standard folder build.
Extract the whole archive to a permanent folder and launch
`IconPress-0.5.0-M6.exe`. Keep `_internal` alongside it. A missing file can
break startup. The optional single-file build, when built with `--onefile`,
includes a self-extracting executable with no adjacent runtime directory.
It needs writable temporary storage and can take longer to start. Keep the
included README, notices and build records with either edition.

Both editions are unsigned. Windows may warn about the publisher. Check
the ZIP using `Get-FileHash -Algorithm SHA256` against the corresponding
trusted build checksum for this version. Follow local security policy. No installation or
administrator access is intended. Keep M3 and M6 in separate folders.
To make a shortcut, right-click the executable and choose **Show more options
> Send to > Desktop (create shortcut)**. Name it **IconPress M6**. Keep that
folder in place. Exports live in your chosen destination. Remove any saved
provider credentials through AI settings before removing the app if desired.

## Build and verify

Use Windows x64, Git, uv and Python 3.12. Run from the project root in PowerShell.
The build checks the pinned dependencies and refuses an existing release path.
Use a fresh checkout for rebuilding a version already present.

```powershell
$env:UV_PROJECT_ENVIRONMENT = 'build/m6-env'
uv sync --locked --extra ai --group build --no-dev --python 3.12
$py = 'build/m6-env/Scripts/python.exe'
& $py tools/build_portable.py
& $py tools/verify_portable.py --live
& $py tools/build_portable.py --onefile
& $py tools/verify_portable.py --onefile --live
```

Omit `--live` for offline verification. Only use the verifier with locally built
archives. It runs the packaged application. Pass `--report` with a new JSON
path to save results. Build artifacts stay under ignored build and dist
directories. The ZIP contains a build manifest, individual file hashes and
third-party notices. The ZIP hash is also written alongside it. These builds
include uncommitted changes recorded by source hashes in BUILD-INFO.json.

## M6 acceptance

- [Folder edition report](m6-folder-smoke.json)
- [Single-file edition report](m6-single-smoke.json)
- [Packaged advisor screenshot](screenshots/m6-windows.jpg)

The verifier checks the ZIP digest, CRCs and all files in the manifest, then
launches the extracted program from a temporary directory with only Windows
System32 on PATH. The offline test checks the policy, Pillow, Tk, provider
imports, a random masked session value, synthetic search, local editing,
Windows ICO, 1920 x 1080 Teams PNG and attribution. No real key is loaded or
saved by the test. The separate live search uses Commons direct and accepted
notice preferences. Results can vary.

This Windows 11 development host has Python installed. Clean-machine behavior,
persistent vault use and live paid inference in the packaged builds remain
unverified. Before wider distribution repeat both tests on Windows x64 without
Python, check shortcut launch and manually open an exported icon and background.
No signing or public release is included.

---

# Portable M3 Windows snapshot

## Latest patch: 0.1.2-M3 - image links

Extract `dist/IconPress-0.1.2-M3-windows-x64.zip` and run its 0.1.2-M3 executable.
In the right-hand pane, **View image online** opens a selected image page in your
browser regardless of eligible/blocked/review status. Choose **All results** to
select excluded images. Uses a fixed Commons page URL when available, otherwise
the Openverse image page reconstructed from its validated UUID. Malformed or
missing identifiers cannot open a link. Preview eligibility remains enforced.

188 offline/Tk tests passed in 4.01s, including blocked/review/unverified links,
no-preview side effects and malformed-identifier rejection. Extracted package
passed offline runtime checks, CRC/all969 file hashes and live advisor search
(four returned/displayed, three eligible/one review with accepted notices).
See [live package check](openverse-packaged-ui-012.json) and
[package integrity check](m3-012-portable-smoke.json). Browser launches were mocked
in widget tests; no external image page was opened as part of those tests.

ZIP: 18,365,069 bytes; SHA256
`889361f99a9e17c05a67f13e6e4f72a1035a7fe31f890df3eb44a354139f395c`.
Earlier packages preserved; unsigned development-PC limitations still apply.

## Previous patch: 0.1.1-M3 (December 13, 2026)

Use `dist/IconPress-0.1.1-M3-windows-x64.zip`; extract the entire ZIP to your
chosen location and launch `IconPress-0.1.1-M3.exe`. Create or retarget your
desktop shortcut to that executable. The original 0.1.0-M3 folder/ZIP is preserved.

No registration, bearer token or manual header setup is required for normal
search. The app sends its descriptive User-Agent and JSON Accept header.
Openverse documents anonymous access as sufficient for most users:
[API authentication and limits](https://api.openverse.org/v1/#tag/auth).
Headers do not guarantee availability or remove security challenges. HTTP 403
now explains the access block; HTTP 429 explains the request limit and displays
a validated numeric Retry-After when supplied. No automatic retry loop or
embedded/shared credentials. Optional higher-limit OAuth setup/refresh is not
implemented in M3. Neither test nor runtime transfers browser cookies.

Actual validation of the extracted 0.1.1-M3 executable, with an unrelated working
directory, at `2026-12-13T22:08:52.967812+00:00`:

- Anonymous **Search & verify** in the actual advisor widgets for
  `Red Panda at Singalila National Park`: four records returned, four rows
  displayed with All results selected; three eligible and one review with
  attribution/share-alike accepted. No fixture replacement or model calls.
  [Packaged UI evidence](openverse-packaged-ui-011.json); identical
  [source UI result](openverse-source-ui-011.json).
- Offline frozen policy/Tk/Pillow checks passed; ZIP CRC and all 966 file hashes
  verified; build manifest matches the updated dependency lock.
  [Package verification](m3-011-portable-smoke.json).
- Source regression suite including actual Tk widgets: **187 passed in 4.81s**.
- ZIP: **18,284,380 bytes**, SHA-256
  `36651b32ca8254873c55d011568913ebd8ba8b30bf852ef52ba7cd640cf45ba6`.

The packaging entrypoint supports explicit `--live-search-test OUTPUT_JSON`
for this metadata-only UI check; default launch does not auto-search.
The existing `--self-test OUTPUT_JSON` remains offline. Live test closes its
own window after writing sanitized counts/status, without saving credentials
or artwork. Package remains unsigned and tested on the development PC with
Python installed; no clean-machine or new preview-download test is claimed.

## Original 0.1.0-M3 artifact (historical)

Product version **0.1.0**, milestone **M3**, Windows x64. This is a private,
unsigned milestone demo, not an installer or the full M6 packaging sign-off.

## Use it

1. Extract **all** of `dist/IconPress-0.1.0-M3-windows-x64.zip` into a location
   you choose. Keep its versioned folder and `_internal` contents together.
2. Launch `IconPress-0.1.0-M3.exe` inside that folder. The window title/header
   include both the product version and milestone.
3. Right-click the executable → **Show more options → Send to → Desktop
   (create shortcut)**. Name it **IconPress M3**. The target is the executable,
   not the ZIP. Extract before creating the shortcut.

No Python installation is needed by the bundle. This was tested on the existing
development PC, with Python still installed; a PC without Python was not tested.
There is no registry write, installer, location picker, auto-update or desktop
shortcut created automatically. Extraction gives you location choice. A later
version uses a different folder/shortcut so the M3 snapshot can remain unchanged.
Keep notices/README with the executable. The package contains no artwork or keys.

## Where versioned binaries belong

Git stores source, tests, locked dependencies and the build recipe. `build/` and
`dist/` are ignored. The ZIP is a generated binary release artifact, not a source
file. Maven is not part of this Python application; no Maven coordinates or
repository were configured. A generic artifact repository could store a ZIP,
but is unnecessary for this local milestone snapshot. A future authorized
GitHub Release could host the ZIP plus checksum, linked to reviewed source.
Nothing has been published, tagged, committed or pushed by the agent.

Version fields live in `src/iconevolver/version.py`; the product version must match
`pyproject.toml`. The milestone is a separate label. Windows file resources carry
numeric version `(0, 1, 0, 0)`, FileVersion `0.1.0`, ProductVersion `0.1.0-M3`.
The build refuses to overwrite an existing release folder/ZIP. A new milestone
must get its own label (and product version when appropriate).

## Rebuild on Windows

Run from the repository root with uv installed:

```powershell
$env:UV_PROJECT_ENVIRONMENT = 'build/.venv-packaging'
uv sync --locked --no-default-groups --group build
build/.venv-packaging/Scripts/python.exe tools/build_portable.py
```

The build environment is separate from `.venv`. PyInstaller 6.22.3 is pinned in
the build group; runtime dependencies remain unchanged. The builder generates
its spec/resource-version file under ignored `build/`, bundles the policy,
uses a folder-based windowed build, copies dependency notices and produces:

- `dist/IconPress-0.1.0-M3/IconPress-0.1.0-M3.exe` plus `_internal/`.
- `README.txt`, `THIRD_PARTY_NOTICES/`, `BUILD-INFO.json`, `FILES.sha256.json`.
- `dist/IconPress-0.1.0-M3-windows-x64.zip` and `.zip.sha256`.

The resource loader uses the frozen bundle root, never the working directory
or a fallback source checkout. Missing/invalid policy still fails closed.
BUILD-INFO records the base commit, dirty-tree flag, exact source/build-file
hashes, policy digest, tool dependencies and UTC build time. This first private
snapshot includes uncommitted packaging changes on top of `bb5c3ba`; it is not
represented as a pristine tagged commit. Hashes establish identity, not trust.

## This artifact and actual validation

ZIP: **18,282,285 bytes** (about 17.4 MiB).

SHA-256:
```text
d97a29044a70709452ae4d07a70be90cdd16509b4d093aaf273f76ff35dab46d
```

- Full source/offline/Tk suite after version/resource changes: **162 passed in
  3.31s**. New checks cover separate milestone/version fields, working-directory
  independence and frozen resource location/missing-policy rejection.
- PyInstaller completed its first build. Warnings reviewed: Windows-inapplicable
  POSIX modules and optional PIL formats/packages (`numpy`, `olefile`,
  `defusedxml`) were not collected; PNG/JPEG/ImageTk smoke checks passed.
- Extracted ZIP file hashes: **966 files verified**, archive CRC/integrity and
  ZIP SHA-256 verified. Windows resources report the expected version/milestone;
  Authenticode status is `NotSigned`.
- Frozen executable offline self-test: exit 0, `frozen: true`, bundled policy
  valid, Pillow/ImageTk and actual Tk/ttk working. Extracted path includes
  spaces; working directory is unrelated to the source root. See
  [retained smoke output](m3-portable-smoke.json).
- Actual executable window launched from the extracted folder. Live query
  `Red Panda at Singalila National Park` currently returns **HTTP 403**, also
  reproduced in source Python with the same query. The UI clearly reports the
  error and leaves zero results. Search/decisions/preview success from this
  executable cannot currently be claimed; the prior source-UI live checks are
  recorded separately under [M3 acceptance evidence](screenshots/m3-advisor/README.md).
  See [packaged API error screenshot](screenshots/m3-portable/01-live-network-error.jpg).

The current live-search error is a demo limitation: retry when API access
recovers. It was not bypassed, replaced with fixture data or silently routed to
another provider. No model/paid calls occurred. M6 still needs broader/clean
Windows testing, repeat live search/preview when available, and any installer
or signing decision. No security settings were changed.

## Dependency notices and review

The isolated build installed eight exact-version packages. Public PyPI metadata
reported no advisories at this snapshot; this is not a comprehensive security
audit. See [build dependency review](m3-build-dependency-review.json). Community
hooks' PyPI license field was empty; its installed license distinguishes standard
GPL hooks from Apache-2.0 runtime hooks. Actual notices are retained in the bundle.
Python/Tk/Pillow notices and supplemental OpenSSL/Python incorporated-software
notices are included. The project code license remains unfinalized; this build
does not grant rights in downloaded artwork.

References used for implementation:
[PyInstaller options](https://pyinstaller.org/en/stable/usage.html),
[frozen resource locations](https://pyinstaller.org/en/stable/runtime-information.html),
[PyInstaller licensing exception](https://pyinstaller.org/en/stable/license.html),
[Python incorporated-software notices](https://docs.python.org/3.12/license.html).


## Windows app icon

Both PyInstaller modes use `packaging/iconpress.ico` for the executable and bundle a copy for Tk windows. Create a normal Windows shortcut to the executable. Leave the shortcut icon at its default to inherit the embedded image. For a folder build, keep the executable alongside its bundled files.

The IconPress brand export supplies all seven sizes (16, 24, 32, 48, 64, 128 and 256 px). The main window also uses the 32 px frame in its header. See PORTABLE_README.txt for the source photo and adaptations. [Red Panda by Mathias Appel](https://commons.wikimedia.org/w/index.php?curid=47140751)

To test a revision while preserving the existing versioned distribution, use the same build environment and add `--preview` to both `tools/build_portable.py` and `tools/verify_portable.py`. Preview artifacts go under `dist/preview`, with the same overwrite protection as release builds.
# December 19, 2026: signed IconEvolver 0.7.1 and MSIX checks

Signed portable download:
`dist/signing-071/IconEvolver-0.7.1-M6-windows-x64-signed.zip` (97,888,469 bytes).
SHA-256 `922b22fabc8153e6ad195ac8d94dd7fcb089e58c2a8c43037e98e94faf39b50a`.
Extract the complete folder; the EXE requires its bundled runtime files.

Reused the existing active Azure Basic/PublicTrust profile and previously scoped
signer access. No new subscription, role, identity validation or trust certificate
was created. SignTool verified the staged EXE with zero warnings/errors and Windows
Authenticode reports Valid, Jonathan Silber, with Microsoft timestamp. The program
description is IconEvolver by EnterpriseEvolver.ai. Signed EXE SHA-256:
`3d7969d00e8e6badc24324e1cb6431c4b2d9e85b9f05bd0bef96f73acc8eb556`.
Evidence: `build/iconevolver-071-signature.json` and signature verification text.
Preserved the unsigned preview and Store package; only the copied EXE changed.
Regenerated copied FILES.sha256.json and archive checksum, verified all 1,507 files
after extraction and passed 18 frozen runtime checks without Python on child PATH.

The unsigned Store identity package failed normal local Add-AppxPackage with
0x800B0100, as expected without a signature. Microsoft signs the Store package;
the Azure certificate has a different publisher identity. For actual local install
and upgrade testing, made separate `EnterpriseEvolver.ai.IconEvolver.LocalTest`
packages from the original 0.7.0/0.7.1 payloads with the verified certificate's
publisher, and signed/timestamped both. Matching SDK 10.0.28000.3231 successfully
signed and verified both; installed SDK 10.0.26100's standalone SignTool first
reported unrecognized MSIX format. No signature validation was disabled.

Normal signed install of 0.7.0 succeeded, the installed UI launched, normal update
to 0.7.1 succeeded, and Windows reports 0.7.1.0/status Ok. Installed 0.7.1 passed
all 18 offline runtime checks. Computer Use verified the upgraded UI and existing
artwork/holiday list in My Images. Evidence is under `build/msix-local-test/`.
LocalTest remains installed. This is development-PC evidence under a distinct
package family, not Store acquisition, final Store-signature or clean-machine QA.
No Windows trust/security setting changed. No publication occurred.

References: [Microsoft signing options](https://learn.microsoft.com/windows/apps/package-and-deploy/code-signing-options),
[unsigned test identity requirements](https://learn.microsoft.com/windows/msix/package/unsigned-package).

## 0.7.10 final signed release (E244)

- E244 - Owner confirmed the live Google BYOK name research worked and authorized 0.7.10 release. Bumped runtime, project/lock, portable README, MSIX and privacy version; merged codex/trademark-name-research into master at 07b3912 and pushed. uv lock --check --offline passed, all 617 tests passed including Tk (ICONEVOLVER_TEST_TK=1). Built original unsigned preview with 1485 verified file hashes and 18/18 frozen checks. Signed a separate staged executable with Azure Artifact Signing SHA-256 and Microsoft timestamp 2026-12-22 22:47:47 Eastern; SignTool zero warnings/errors, Authenticode Valid. Signed ZIP dist/final-0710/IconEvolver-0.7.10-M6-windows-x64-signed.zip, SHA-256 b7a08696736b431ef27d623d9ad9303a03d1f21574080b20f4a05117bb12d7bb (89990531 bytes); extracted 1486 hashes, signature and all 18 frozen checks passed without Python on child PATH. MSIX dist/store/IconEvolver-0.7.10-M6-x64.msix, SHA-256 c99391c0a45e1adf6eed220879a8ef71e54b7486103889f372cbea776b11ca75 (92499961 bytes); initial SDK MakeAppx path missing, recovered using verified staged data and SDK 10.0.28000.0 MakeAppx, package validation, CRC, manifest/version and 1486 signed payload hashes passed. Published annotated v0.7.10 and public GitHub release https://github.com/EnterpriseEvolver/IconEvolver/releases/tag/v0.7.10; verified remote ZIP and checksum asset uploaded and digest. Partner Center confirmed 0.7.9 live (submission 6); created submission 7 ID 1152921505702806391, updated English release notes and tester instructions, uploaded and saved sole 0.7.10.0 validated package, retained runFullTrust warning and automatic publication. Clicked Submit for certification; Partner Center confirms Submission Complete, Pre-processing In progress, Certification/Publishing Not started. Prior 0.7.9 remains live. No additional paid AI call or Store installation test.

## Third-party notices and release SBOM

About > Third-party licenses opens the release's THIRD_PARTY_NOTICES directory.
In source sessions it opens packaging/third_party. The build copies
WordNet-NOTICE.txt to the top of the notices directory. It contains the unchanged
archive attribution and the full upstream notice, including the Princeton
disclaimer and name-use restriction.

tools/release_sbom.py generates SBOM.cdx.json before FILES.sha256.json and ZIP
creation. The ordinary portable and Store packaging workflows carry this file
with the payload. Signature finalization preserves it and recalculates the file
manifest. Include the SBOM-containing ZIP and its checksum in release uploads.

The CycloneDX 1.6 inventory records installed build-environment distributions,
declared license metadata, hashes of available license files, CPython, the
WordNet dataset and its archive checksum, and hashes of bundled native files.
WordNet has explicit CC-BY-4.0 identification and embedded notice evidence.
The coverage statement includes build tools and marks the composition incomplete
because native file hashes do not establish complete upstream versions/licenses.
A release publisher should inspect that coverage before claiming a complete SBOM.

Reference https://cyclonedx.org/docs/1.6/json/.
