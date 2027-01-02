# BUILD-01 · SQLite FTS5 review proposal

**Historical proposal, superseded by [Standing decisions](BUILD-01.md#standing-decisions).** The historical text below records the earlier review. Implementation is local and requires a signed decision to activate.

**Draft for the maintainer. No exceptions active.** The current gate continues to report both matches and stop signing. The proposed change would let you, as sole maintainer, decide each finding after a second model independently challenges the evidence. That model cannot authorize signing. Approving this design would authorize implementation and testing only.

## Why review this DLL?

Grype matched **SQLite 3.55.0** to **CVE-2026-154739** and **CVE-2026-154740** by product and version. Both High reports describe SQLite builds with FTS5, the optional full-text search module. The local build excludes that module. The pinned-source check found 490 distinct FTS5 function names before preprocessing and zero after. The packaged runtime lacked the compile option and module. The normal SQL test passed, while an FTS5 table request returned the expected missing-module error.

A changed build could bring the code back. A general exception for SQLite would hide that change.

## Proposed rule · BUILD-01/sqlite-fts5/v1

1. **Limit the match.** Windows x64, bundled desktop folder only. Require exactly one SQLite 3.55.0 DLL at the approved payload location, the two named High NVD CPE findings and no other serious matches. Resolve aliases without broadening the list. Require verified native inputs, a fresh feed and the complete SBOM. The Linux host, the ordinary Python interpreter and other components keep their current rules.
2. **Prove the feature is absent.** Recheck the compiler pins, flags, preprocessed source and sole shipped DLL. In a fresh process, match the SQLite source ID and compile options, require an actual module inventory, confirm both FTS5 modules absent, require exactly the expected missing-module error, and check ordinary SQL. Inspect bundled dependencies for another provider or extension. A failed probe, unknown result or incomplete inventory keeps HOLD.
3. **Two separate decisions.** Each record binds one advisory and its text, exact version, DLL location and SHA-256, Git commit/tree, lock, build flags, source and compiler pins, candidate hashes, SBOM, scanner policy, feed and evidence. A new technical challenge by a different model must include counterexamples, unmet conditions and actual limitations. You inspect the evidence, resolve every objection, then personally sign each record with your trusted maintainer key. No reviewer or build tool signs it for you.
4. **Expire in at most 30 days.** Count from the technical review in UTC, including time spent obtaining a signature. Reopen immediately if a fix appears, evidence changes, an extra component is found, or controls lapse. No automatic renewal. Apply the shorter of the two deadlines. If either matching finding lacks a valid decision, keep HOLD. A fresh clean scan without these findings follows the ordinary path.
5. **Keep signing and promotion separate.** Require a hash-bound desktop decision before Authenticode signing. Verify the signed candidate again, including the signed EXE, final ZIP, SBOM and any MSIX. Rebind decisions to the final files and obtain fresh review for that scope before promotion. Keep the original matches and evidence visible. Show any accepted decision explicitly in the receipt. Never convert an unresolved finding to a plain PASS.

### Boundaries

- Leave the 60-day Pillow procedure separate and unchanged. A SQLite disposition cannot satisfy a Pillow decision, and vice versa. At release, require every applicable decision for the exact candidate before allowing a pass with exceptions.
- No general High waiver, scanner ignore file, global trust in FTS5 probes or automatic approval. Retain independent human review for every other finding.
- The evidence packet for the earlier **unsigned** candidate is an example. A fresh clean commit and fresh evidence are required for the actual candidate. Never apply a previous preview's hashes to a signed release.

### Decision requested

**Approve implementation of this two-finding review procedure** or retain the current independent-human requirement. Approval of the procedure alone cannot clear a build, authorize a release or accept an advisory.

The private case contains the two separate draft JSON records, the advisory text digests and the original candidate's exact hashes. None of these is an approval. See the current [BUILD-01 procedure](BUILD-01.md) for the active rules.
