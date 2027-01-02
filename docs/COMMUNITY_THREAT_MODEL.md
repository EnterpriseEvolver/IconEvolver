# IconPress Community threat model

This first pass covers the optional Windows Community client and the separately hosted publisher. Revisit it when the host, HTTPS proxy, OAuth application and GitHub installation are selected. Follow the [OWASP threat-modeling approach](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html) for the deployment review.

## Trust boundaries and data

```mermaid
flowchart LR
    Client["Opted-in Windows client"] -->|"Read public catalog"| GitHub["Dedicated public GitHub catalog"]
    Client -->|"Check catalog generation"| Portal["HTTPS publisher"]
    Browser["Contributor or moderator browser"] -->|"Sign in and manage posts"| Portal
    Browser -->|"Sign in and upload artwork ZIP"| Itch["itch.io"]
    Portal -->|"OAuth and archive retrieval"| Itch
    Portal -->|"Recheck source revision and CC0 evidence"| Commons["Wikimedia Commons"]
    Portal -->|"Write public catalog"| GitHub
    Portal -->|"Read and write private records"| DB[("Private SQLite database")]
```

The Windows client reads its opt-in and public endpoints from the current user's local configuration. Missing, declined or invalid settings leave Community disabled. The desktop never starts the publisher. The hosted service needs a separate enable flag. The installer will write the current user's choice to the same file described in the [Community setup guide](COMMUNITY_CATALOG.md).

GitHub holds public listing metadata and checksums. itch.io holds the artwork ZIPs. The publisher keeps OAuth tokens in process memory and stores role assignments, listing ownership, moderation reasons and catalog synchronization state in SQLite. The GitHub App private key resides in the host's secret store.

## Threats and current controls

| Threat | Current control and remaining exposure |
|---|---|
| Unintended activation or endpoint substitution | Desktop startup requires explicit opt-in and both valid endpoints. The publisher has an independent startup gate. A process with write access to the user's settings can change the chosen endpoints. The installer should supply the URLs of the intended deployment. |
| Session theft, forged requests or moderator privilege escalation | Use the itch.io numeric account ID, OAuth code flow with PKCE and state, secure session cookies, and origin and CSRF checks on write requests. Recheck moderator roles server-side, including after revocation. A compromised owner or moderator session can still act with that account's privileges. |
| Harmful ZIPs, misleading rights claims or mutable downloads | Bound network and archive sizes, validate the archive and raster, and record the ZIP checksum and exact Commons source revision for remixes. Verify the archive at posting time. A creator can misrepresent a text-only claim or replace the hosted ZIP later. |
| Abuse through valid posting | Accepted submissions appear without manual approval. Moderators can hide listings and record reasons. Settle where users report inappropriate content and who responds. The creator or itch.io controls removal of the original download. GitHub history can retain old metadata. |
| Catalog tampering or stale listings | Use a GitHub App installed only on the catalog repository, serialize writes, and compare GitHub's generation with the publisher's. The generation check detects stale snapshots. A compromised catalog writer with the current generation could publish bad data, so repository access and key control remain important. |
| Secret or audit disclosure | Keep OAuth tokens, the private key, role assignments and moderation reasons server-side. Configure the proxy to exclude credential-bearing request data from logs. Store and back up the SQLite database on private storage. |
| Service overload, loss of state or sync failure | Bound requests, keep pending catalog updates durable, and suppress catalog display if the desktop cannot confirm freshness. Configure proxy rate limits, test database restoration and verify the publisher can bring GitHub back into sync. |

## Before enabling public posting

- Assign ownership for handling reports, rotating the GitHub App key and restoring the private database. Verify the App's actual permissions and the host's logging and rate limits.
- Verify HTTPS and the exact OAuth callback with live credentials. Post from one account, refresh on a second install, then hide the listing with a separate moderator. Confirm a revoked moderator loses the action with an existing browser session.
- Verify that declining the installer option produces zero Community requests. Confirm that an unavailable publisher or an older GitHub snapshot cannot bring a hidden listing back.

The branch exercises the opt-in, authorization and catalog behaviors offline with synthetic artwork and mocked providers. Live hosting controls and provider behavior need deployment verification.


## BUILD-01 — software supply chain and release integrity

**Owner** — release maintainer. **Implementation** — local checks and a read-only workflow. Required repository checks and independent promotion review remain administrative controls. [Runbook and policy](BUILD-01.md).

A public contributor, a compromised dependency or a changed package can cross the boundary from source to a trusted Windows executable or hosted service. A valid signature alone cannot identify vulnerable dependencies. A clean lockfile alone cannot describe what PyInstaller shipped.

| Boundary and failure | Controls and tools | Evidence and remaining risk |
|---|---|---|
| Public code → builder. Embedded credential, malicious or unsafe first-party change | Gitleaks redacted snapshot scan. Bandit on Python, CodeQL security-and-quality for Python and JavaScript, PSScriptAnalyzer for PowerShell, ShellCheck for shell, pytest and Tk behavior tests. Manual review covers authorization, paths, hostile input, logging and secret boundaries. | Require complete extraction and valid reports. Review warnings and new trust boundaries. Static analysis cannot demonstrate business-logic correctness or complete repository history. |
| Registries → dependency lock → installed programs. Vulnerable or substituted package | SCA uses uv lock verification and SHA-256 pins, pip-audit for Python, Syft for inventory, Grype for advisory matching, CycloneDX for release, native, nested Rust and host evidence. Review pinned tool and compiler inputs separately. | Refresh feeds and check the exact packaged DLLs and feature probes. Collect installed Ubuntu and service dependencies separately. Public feeds can lag or misclassify a private build. |
| Windows builder → ZIP and Store. Replaced bytes, invalid signature or missing inventory | PyInstaller input and output verification, SHA-256 file manifest, CycloneDX coverage, signed executable chain and timestamp check, offline packaged checks, ZIP/MSIX member verification. | Reject payload drift, missing evidence and unresolved blocking issues. Publish only approved digests. Isolate signing permissions from PRs. Store certification remains separate. |
| Release → Azure publisher, retrieval service and recovery | Review deployed inventory and configuration drift. Independently prove health, access boundaries, backup freshness, integrity, alert delivery and restore behavior. | Recheck on deployment, after advisories and at monthly recovery drills. CI cannot prove the VM is configured correctly, that the Pinecone key has minimum rights or that recovery works. |

**Review rule.** The release owner retains sensitive evidence privately and records the reviewed tree and candidate digests. Missing coverage or unresolved blocking findings keep the release on hold. Product security exceptions require independent, time-limited review and a new check after a relevant change. The repository ships no blanket rule or advisory waiver.

## BUILD-01: distinguish a dependency finding from product exposure

For each vulnerability, record **where the component is installed, whether the affected code is present, and how untrusted input could reach it**. A source version match answers the first question for a declared dependency. Assess each environment separately. Keep the original advisory, severity and scanner evidence visible. The disposition belongs to the reviewed component in a particular environment or artifact.

| Boundary | What to establish | Decision and evidence |
|---|---|---|
| Untrusted image, metadata or catalog → installed desktop | Identify the actual input paths, operation and vulnerable module. Check normal and indirect callers, archive contents, external files, import settings and runtime loading. | Tie the finding to the exact ZIP, executable or Store payload hash. If the affected implementation is absent, propose *not affected for this artifact* with the absence evidence. A module that ships but appears unused needs separate reachability evidence. |
| Windows host → frozen app | Verify the app uses its own runtime. Check for added import locations, plugins, external helpers and extension search paths. | A separate Python installation alone does not establish that the app uses its packages. A writable install directory, a replaced DLL or an explicit path extension is a local integrity risk. Verify payload integrity and installation permissions and reassess if isolation changes. |
| Developer, test or build account → interpreter and tools | Inventory real installed versions and native extensions. Check test media, user-controlled examples, scripts, build hooks and indirect calls. Identify which processes can read untrusted inputs and what credentials they hold. | Presence in a full Python installation establishes potential exposure. Require evidence of the operation and inputs before assigning application impact. Keep the builder isolated, use synthetic or vetted test inputs and separate signing credentials. Review development and build use independently of the client. |
| Ubuntu runtime → hosted services and jobs | Inspect the deployed package inventory and service-specific inputs and calls. | Use current installed-service evidence. A Windows preview or desktop exception cannot clear a host finding. |

**Example.** A scanner flags a Python imaging library by version. A user can open a photo, but the advisory also requires a particular optional math operation. A decoder being present does not establish that the arithmetic code is present or invoked. Exclude unnecessary modules during freezing and inspect the finished executable, Python archive and loose files. Confirm the archive contains known expected modules so an empty or incomplete inspection cannot count as success. Re-test each final artifact independently of the build environment. Reopen the analysis if the lock, image handling, plugin paths, packaging, artifact or advisory changes.

**Decision record.** Use a [VEX justification](https://www.cisa.gov/sites/default/files/2023-01/VEX_Status_Justification_Jun22.pdf) to explain an artifact assessment. Distinguish *vulnerable code absent* from *present but outside the execution path* and *under investigation*. Low observed exposure is a risk estimate, not a change to the upstream score. An artifact assessment cannot cancel the source dependency hold. Use the [BUILD-01 review procedure](BUILD-01.md) for every proposed exception. BUILD-01 v3 permits one narrow solo-owner process. All other findings retain the independent human review requirement.

## M14 desktop control for untrusted search previews

**Threat.** A remote server can return a small but expensive, corrupt or malformed image during ordinary browsing. Both view-only results (including blocked and review rows) and verified originals used for previews and visual ranking cross this boundary. A native decoder can hang, exhaust resources or crash before Python raises an exception. The download deadline covers transport, so decoding needs a separate budget.

```mermaid
flowchart LR
    A["Remote PNG / JPEG"] --> B["Desktop • approved download, byte limits"]
    B --> C["Desktop • check original hash when required"]
    C -->|"bounded bytes and expected type / size"| D["Disposable decoder • verify, load, resize"]
    D -->|"dimensions + RGB only"| E["Desktop • validate length and dimensions"]
    E --> F["Ranking and display"]
    D -->|"timeout, crash or limit"| G["Skip preview • allow retry"]
```

| Boundary | Enforced behavior | Failure and follow-up |
|---|---|---|
| Download to preview | Preserve approved fetchers and existing byte limits (2 MB thumbnail, 10 MB verified original). Verify source evidence and hash in the parent for originals. | Reject invalid inputs. A display thumbnail never authorizes an edit or export. Preserve source pinning, policy recheck and stale-result suppression. |
| Desktop to decoder | One short-lived child per request. Attach the Windows Job Object before delivering media. Limit it to one process, 256 MiB committed process memory and three seconds of user CPU. The parent starts a five-second elapsed budget at dispatch and supervises pipe writes, reads and exit. | Fail closed on job assignment failure. Terminate a stalled worker, discard incomplete output and use a fresh worker for the next request. Process startup itself is an OS call and may delay enforcement. Network time is separate. |
| Decode and return | Accept one PNG or JPEG frame up to 2 million pixels for browsing or 16 million for a verified original. Check expected dimensions and MIME type for originals before loading. The parent accepts only a fixed four-byte dimensions header and exactly three RGB bytes per pixel, up to 320 by 240. | Reject incorrect lengths, oversize frames, decode failures and failed exits. No compressed image, metadata, Python object deserialization or in-process decoder fallback on this return path. |
| User session and desktop | Worker input contains no paths or URLs. The child environment omits provider key settings. Desktop watchdog and Windows resource limits are separate from the preview format and validation rules. | Resource and crash containment only. The child runs as the same user. Job limits do not deny filesystem, network or credential-store access. A new platform needs its own enforcement and verification. |

**Scope and release decision.** This control reduces availability risk for search previews, including previews reused in the editor. The next section covers local imports. Review other full-size edits, exports and provider responses separately. A worker crash can still lose a preview. Multiple requests or repeated slow downloads can still delay a search. This control does not patch Pillow, prove that any specific vulnerable operation is absent, or authorize deployment. Keep the optional ImageMath exclusions and inspect the actual frozen archive and loose modules for each final package. Track the full Python environment separately under [BUILD-01](BUILD-01.md). Require a corrected dependency or the documented independent exception before clearing the source hold.

**Search regression checks.** Exercise valid synthetic PNG/JPEG, corrupt, oversized, multi-frame and mismatched sources, malformed replies, process failure, memory denial, blocked input/output, retry and next-image recovery. Exercise both preview routes in a windowed Windows package with a clean profile. Recheck the resource limits and worker launch for changes to packaging, platform, Python, Pillow, formats or preview limits.

### M14 test record

An offline Windows test used synthetic images and fault injection. The supervised worker recovered after blocked pipes, early exit, excess output, malformed media and resource exhaustion. A Windows CPU stress test exposed delayed job accounting. The watchdog now samples process user time independently and the client checks it again before accepting output. The UI test verified that a timeout leaves retry available. Full-size 4,000 by 4,000 JPEG and RGBA PNG inputs and a 2,000 by 1,000 PNG thumbnail succeeded locally.

An unsigned windowed preview passed both the view-only and verified search routes under a temporary app profile. A separate Windows worker check accepted valid media, rejected a corrupt input and accepted the next valid image. This preview reused previously checked native libraries. Repeat against the final signed and Store artifacts. These results support a compensating control for preview availability. Preserve the independent dependency decision and release checks.

## M14 desktop control for local photos

**Threat.** A file chosen on the PC can come from another person, a download or a synced folder. A saved original can re-enter the decoder after an upgrade or change to the library. A checksum identifies the bytes. It cannot show whether the decoder can handle them safely.

```mermaid
flowchart LR
    A["PC file or saved original"] --> B["Client • policy, type and byte cap"]
    B -->|"Bytes and media type only"| C["Disposable worker • verify, decode, orient"]
    C -->|"Dimensions, frame flag and RGBA"| D["Client • validate dimensions and exact length"]
    D --> E["Preview and local edits from the same pixels"]
    D --> F["One checked source per collage cell"]
    C -->|"Crash, timeout or rejection"| G["Skip photo • let user retry"]
```

| Step | Control and failure behavior |
|---|---|
| Open or restore | Accept through 10,000,000 bytes and 16,000,000 pixels, inclusive. Read at most the byte limit plus one sentinel from a regular file. Check the saved blob length before retrieving the image and recheck its digest. Keep the thumbnail download limit separate. The worker receives bounded bytes without a path, owner, prompt or permission record. |
| Decode | Use the same supervised process and Windows job as search previews. Attach before writing the input, fail closed on setup failure and supervise input, output and child exit. Each image gets a fresh five-second watchdog, three seconds of user CPU, 256 MiB of process memory and one process. File selection, storage reads and subsequent editing have separate timing. |
| Validate | Require matching PNG or JPEG data for the editor. Reject animation. Preserve the existing primary-photo-only MPO exception for private JPEG imports. Keep the collage single-frame rule. Apply EXIF orientation inside the worker. Return no EXIF, filename, compressed photo, or deserialized object. |
| Accept pixels | Inspect the nine-byte header before mapping raw RGBA. Require positive dimensions, at most 16 million pixels, a valid primary-photo flag and exactly four bytes per pixel. Limit the reply to 64,000,009 bytes. Search keeps its smaller RGB limit. Drop partial, over-budget, crashed or malformed responses with no in-process fallback. |
| Edit or reopen | The editor keeps one oriented pixel snapshot (up to 64 MB) for its lifetime. Apply reuses it. Keep the original compressed bytes separately for integrity, provenance and local drafts. Reopen drafts and render collage sources through new workers. Import grants no sharing, editing or provider consent. Keep policy, ownership, confirmation and export checks in the client. |

**Residual risk.** This limits the effect of slow, memory-hungry and crashing decoders. The Windows worker has the user's privileges and is not a permissions sandbox. The deadline starts at worker dispatch, so a stalled file system can still delay reading the initial bytes. The client still allocates pixels and runs transformations on them. Draft storage retains original metadata and auxiliary MPO data locally. Generated display images, library thumbnail files, full-size provider responses and other encoded-media paths require separate review. The source dependency and final package checks in [BUILD-01](BUILD-01.md) still apply.

**Regression checks.** Use synthetic input at both limits and above them. Cover PNG transparency, JPEG rotation, MPO primary-frame selection, invalid replies, blocked pipes, memory and CPU limits, retry after a crash or timeout, draft reopening, collage rendering, unchanged source hashes and consent controls. Recheck local import and export under the actual frozen GUI bootloader and repeat on each deployment artifact.

**Local verification.** The offline Windows suite checked stalled and failed imports, the next valid photo in the same session, storage and collage recovery, primary-photo selection, rotation, transparency, malformed results, pixel caps and byte caps. An unsigned extracted Windows preview rejected a corrupt local photo and completed a subsequent synthetic import, edit and export. Direct tests of the windowed worker accepted synthetic PNG and JPEG files at both limits simultaneously. The test package used previously checked native libraries. Recheck an independently built final package before promotion.

## M14 · BUILD-01 v3 owner exception (one-off path)

| Risk | Enforced control | Remaining trust |
|---|---|---|
| Incomplete or misleading second opinion | Require distinct declared model names, three evidence hashes, a completed challenge, no open questions and an owner-signed decision. | The owner independently checks the evidence and actual reviewer identity. The model can make mistakes or share biases with the author. The signature establishes accountability for a human assertion. |
| Replayed or stale exception | Bind the finding, environment, code, feeds and final package separately. Limit validity to 60 days from review and rerun before promotion. | Protect the key, clock, verifier and workflow. Revoke on changed evidence or fix availability. |
| Broader suppression | Retain findings and allow only the single known Python advisory under [BUILD-01 v3](BUILD-01.md#solo-maintainer-procedure). Keep other findings, tools, runtime and host checks blocking. | Review signed Windows and full Python environments separately. Decoder resource controls address availability only. No dependency patch or release permission follows from the worker alone. |


## M14 · BUILD-01 standing decisions (local option)

A single owner's signed scope can be reused across builds. The risk is that an old decision could hide a new exposure. [Standing decisions](BUILD-01.md#standing-decisions) retains raw findings, verifies separate signatures and rechecks the exact advisory identities, pinned controls and upstream releases. Feed outages, changed findings or a new stable release require review while an exception is needed. This route replaces calendar renewal with evidence checks. The owner protects the verifier and signing key and withdraws decisions if usage changes.

- **Pillow** — The full interpreter still contains the affected code. Require the isolated image tests and confirm the arithmetic modules are absent from the frozen app. Residual decoder and worker-privilege risks remain as described above.
- **SQLite** — Apply only to the two pinned FTS5 advisories in the reviewed Windows payload. Verify DLL identity and exercise the missing feature in a new process on every candidate. Treat host SQLite, different payloads and new matches separately.
- **Trust boundary** — A compromised builder or owner key can invalidate this assurance. Keep the local trust anchor and decisions outside the checkout. Preserve signed-package checks and release evidence. These controls govern promotion only.
