# License policy v0.4.1 — draft implementation policy

Policy is deliberately conservative; it is not legal advice or a copyright ownership guarantee. User-approved expansion requires a new version, source citations and tests. Use the official legal code as authority. Do not infer a license from a filename, thumbnail, site-wide footer or LLM. Versioned JSON is the machine-readable draft; this document explains its scope. Fail closed if inconsistent.

## Decision algorithm

1. Validate policy and normalize exact allowlisted license URI (including explicitly recognized canonical variants). Do not coerce earlier versions or unknown dual licenses into a supported version.
2. Confirm source is an approved repository (Commons initially) and exact file ID/revision plus media URL. Compare discovery declaration to original file-level evidence, not just domain. If mismatch, missing, ambiguous, stale or source unapproved: review or block; no transformation. License metadata corroboration is not ownership verification. Capture relevant source metadata and timestamps.
3. Block known unsupported licenses (NC, ND, other unsupported versions/types). Missing or conflicting evidence is review-required. Verified public domain requires source-specific documented rights basis and jurisdiction; use the federal validator below or require review. Public Domain Mark alone is insufficient.
4. For BY, require acceptance of attribution and notice obligations. For BY-SA, additionally require acceptance of share-alike for adapted asset. CC0 requires no copyright credit, but always preserve provenance. All supported CC licenses allow commercial adaptations subject to conditions. Private-use mode does not relax this conservative MVP policy.
5. Brand/trademark use: review required for all. Other indicated restrictions, possible third-party rights or conflicting attribution evidence: review. Never promote a source based on AI screening. If AI screen is not implemented or not run, report that explicitly; if optional screen flags a concern, block or review. No override in MVP.
6. Only eligible assets may be downloaded for editing from approved media endpoints, and only verified bytes sent to the image provider. Verify source identity/revision and hash bytes; repeat policy check on export/edit. Keep result and policy version bound to evidence and intent.

## Supported attribution licenses

The exact international, generic or unported version governs the file.
Jurisdiction-specific ports, NC, ND and mixed claims do not qualify.
A matching restricted license is unsupported. Conflicting metadata requires review.
The user can accept verified credit and ShareAlike terms without a model call.
The exporter keeps the supplied title, creators, source, notices, changes and
exact license link and uses the same version for ShareAlike adaptations.

| Version | Attribution | Attribution-ShareAlike |
| --- | --- | --- |
| 1.0 | [BY 1.0](https://creativecommons.org/licenses/by/1.0/legalcode.en) | [BY-SA 1.0](https://creativecommons.org/licenses/by-sa/1.0/legalcode.en) |
| 2.0 | [BY 2.0](https://creativecommons.org/licenses/by/2.0/legalcode.en) | [BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/legalcode.en) |
| 2.5 | [BY 2.5](https://creativecommons.org/licenses/by/2.5/legalcode.en) | [BY-SA 2.5](https://creativecommons.org/licenses/by-sa/2.5/legalcode.en) |
| 3.0 | [BY 3.0](https://creativecommons.org/licenses/by/3.0/legalcode.en) | [BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/legalcode.en) |
| 4.0 | [BY 4.0](https://creativecommons.org/licenses/by/4.0/legalcode.en) | [BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/legalcode.en) |

## U.S. federal works and optional license notes

The U.S. federal work exception under [17 USC 105](https://www.law.cornell.edu/uscode/text/17/105)
depends on official duties under [17 USC 101](https://www.law.cornell.edu/uscode/text/17/101).
Government hosting or funding alone is insufficient. Read the
[NASA media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/)
for limits involving endorsement, third parties, insignia, likenesses and product uses.

IconPress checks the exact Commons revision, file identity, a single recognized
federal declaration in the licensing section, an allowlisted agency author,
an agency HTTPS source matching the credit field, and consistent public-domain
metadata without indicated restrictions. Policy 0.4.1 includes NASA, NOAA, USGS and the FAA. The FAA check requires
the FAA name or abbreviation, an HTTPS source on faa.gov or a subdomain
also present in the credit field and either the generic PD-USGov or the
[FAA-specific declaration](https://commons.wikimedia.org/wiki/Template:PD-USGov-FAA).
This matches the cited link as metadata without asserting that the link still works. This corroborates Commons assertions. It cannot authenticate the
agency's chain of title or inspect what appears in the pixels. Users must
confirm the U.S. scope and any required approvals per file snapshot. Preserve
agency credit and identify edits. Brand review and rechecks still apply.

The optional text assessment is separate from visual risk screening.
A favorable report must affirm use, modification, packaging, commercial use,
no mandatory credit and no additional conditions. The engine independently
matches its exact excerpt to a standalone Commons license section with
consistent metadata. Supported forms include [CC0](https://creativecommons.org/publicdomain/zero/1.0/),
[PD-self](https://commons.wikimedia.org/wiki/Template:PD-self) with own-work evidence,
[Copyrighted free use](https://commons.wikimedia.org/wiki/Template:Copyrighted_free_use)
and a limited set of explicit English grants such as
"You may use, modify, and redistribute this image for commercial purposes without attribution."

This path can resolve missing evidence, unverified public-domain claims or an
otherwise unsupported exact Commons template link for CC-zero, PD-self or
Copyrighted free use. A template link alone never qualifies. The file section,
metadata, any template URL, AI quote and all six permissions must agree.
Named free-use templates must match the supplied artist. Optional credit is
allowed when the complete grant explicitly covers unrestricted reuse.
It cannot override a known restriction, conflicting identity or required credit.
Reuse ends 15 minutes from the assessed metadata retrieval, or earlier on a
file, revision, snapshot, use or policy mismatch. Rechecking the source
does not extend an existing assessment. Export retains the grant and source.

## Notices and distribution

CC BY requires preserving the supplied title, creator/attribution, source, license link, applicable notices/disclaimer and indication of modifications/previous modifications to the extent required. CC BY-SA adds the same license for adapted artwork to the extent applicable rights exist. Do not add terms or effective technological measures that restrict licensed rights. CC0: no mandatory copyright attribution, retain factual provenance. Public domain: retain source basis when supported. Software code and separately licensed artwork may generally coexist; EULA, DRM, combined-work and trademark concerns may require review. App license selector is contextual only, not legal clearance. Do not automatically license all artwork under the software license.

## Required reason codes

`FEDERAL_SCOPE`, `SOURCE_UNAPPROVED`, `SOURCE_UNAVAILABLE`, `IDENTITY_MISMATCH`, `LICENSE_MISSING`, `LICENSE_CONFLICT`, `LICENSE_UNSUPPORTED`, `PUBLIC_DOMAIN_UNVERIFIED`, `ATTRIBUTION_DECLINED`, `SHARE_ALIKE_DECLINED`, `THIRD_PARTY_RESTRICTION`, `BRAND_REVIEW`, `EVIDENCE_STALE`, `RISK_FLAGGED`, `POLICY_INVALID`, `ELIGIBLE`. Store multiple reasons where useful. UI labels: policy eligible / review required / blocked; avoid 'legally safe'.

## Provenance record fields

Schema version, asset identity/title/creator, declared and corroborated licenses, original page and media URL, relevant source metadata snapshot + hash, revision and UTC timestamps, intent and policy version/decision/reasons, source SHA-256, provider/model and edit prompt (no secrets), changes, optional screening status, output file names and SHA-256 per file, applicable obligations and limitations. Output PNG metadata optional. Hashes demonstrate file identity, not chain of title. Keep evidence and notices in same export folder. No digital signature or certificate authority claimed.
