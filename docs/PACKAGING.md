# IconPress 0.5.0-M6 for Windows x64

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

Version fields live in `src/iconpress/version.py`; the product version must match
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

IconPress exported the seven sizes (16, 24, 32, 48, 64, 128 and 256 px) from the E049 Google edit of [Red Panda by Mathias Appel](https://commons.wikimedia.org/w/index.php?curid=53194723). See PORTABLE_README.txt for the source and changes. This use does not change the advisor's brand review rules.

To test a revision while preserving the existing versioned distribution, use the same build environment and add `--preview` to both `tools/build_portable.py` and `tools/verify_portable.py`. Preview artifacts go under `dist/preview`, with the same overwrite protection as release builds.
