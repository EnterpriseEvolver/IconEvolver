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
