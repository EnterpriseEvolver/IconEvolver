# IconEvolver migration and Store release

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

## December 19 - 0.7.2 readiness checkpoint (E175-E177)

Privacy button clipping is fixed and visually verified in the frozen 0.7.2 app.
All 589 Windows Tk/offline tests passed. The preview ZIP verified 1,507 hashes
and all 18 extracted runtime checks with no Python on the child PATH. This preview
was built before the refreshed PDFs and is not the final upload candidate.

The Community catalog repository is now EnterpriseEvolver/IconEvolver-Community,
with the original repository ID retained. The deployed publisher uses that repo;
public catalog generation 4 still contains both records. The exact legacy pilot
endpoint pair maps to the new pair in 0.7.2 without rewriting the profile or opt-ins.
Custom/mixed endpoints are unchanged. The bundled creator is IconEvolverUser.

The Azure hostname has NOT moved. itch.io settings remain behind Cloudflare's
security-verification page, so the existing OAuth client callback cannot yet be
updated. Keep the current hostname live until callback, DNS, TLS and application
origin can move together. Private server backups and rollback script are prepared.
Do not upload/release this preview while the new client portal hostname is inactive.

Five refreshed journey PDFs total 82 pages and include ten real 0.7.2 captures.
Historical paid-generation/export screenshots and previous PDFs are preserved and
labeled. The documentation review ZIP contains 115 hash-verified files, including
source references, dated USPTO PDFs and actual example exports. No new paid call,
CC0 dedication, listing, source commit/push or Store submission occurred.

Release gate sequence:
1. Owner clears itch.io security verification in the preserved Edge settings tab.
2. Update the same OAuth client's callback/name, Azure DNS, TLS and origin as one
   cutover; check public HTTPS, catalog generation and sign-in round trip. Retain
   numeric ownership, database, keys and rollback backups.
3. Finalize endpoint references in the refreshed guides, then build a distinct
   final 0.7.2 bundle containing those PDFs. Preserve the original preview.
4. Sign the separate portable EXE through the existing profile, verify all hashes
   and runtime checks; build Store MSIX and test a separate signed LocalTest update.
5. Upload/save 0.7.2 in Partner Center, refresh current listing screenshots and
   verify all six sections Complete. The current saved draft remains 0.7.1.
6. Review the complete draft before certification. No certification/publication yet.

Owner authorized the full IconPress to IconEvolver migration on December 18, 2026,
including a new IconEvolverUser itch.io account and Azure changes. This release is
a personal hobby/course project unrelated to business or profession.

## Enrollment checkpoint

Owner completed developer enrollment and reported being signed in. Verified the
Partner Center Apps and games dashboard, checked IconEvolver availability and
reserved it as an MSIX or PWA app. Product overview now reports **In draft**.
Store ID: **9N9JPV8GT3P3**. Exact manifest identity values are recorded in
`packaging/store-identity.json`, with a preparation manifest in `packaging/msix/`.
No submission or publication has occurred.

The Python package is now `src/iconevolver`; source/test/tool imports and build
entrypoints use the new name. Windows UI, newly generated notices/exports and
metadata use IconEvolver 0.7.0. Old exports remain importable. New installations
use the IconEvolver profile directory; existing profiles remain authoritative in
their original directory until an offline migration. Startup never copies a live
database or creates a second diverging library, and conflicting profile roots fail
explicitly. Windows vault reads prefer IconEvolver and fall back to IconPress;
new persistent keys use IconEvolver, and Forget clears both saved entries. Explicit
new environment settings take precedence over legacy settings, including disabled
values. Old exact Community license notices and existing itch channel IDs remain
valid; arbitrary changed notices still fail validation.

The code repository is now [EnterpriseEvolver/IconEvolver](https://github.com/EnterpriseEvolver/IconEvolver),
and this checkout's origin is updated. No source commit or push was performed.

## Verified artifacts and hosted checkpoint

December 19 privacy checkpoint: runtime is now **0.7.1**, with an offline Privacy
button in the main window and AI settings. All **580 tests** passed with Windows
Tk enabled. New portable ZIP `dist/preview/IconEvolver-0.7.1-M6-windows-x64.zip`
has SHA-256 `c58c620884810e1de7df39fb7d0365a7e2a328725c91f0b6aadbb5de50ea044b`;
all **1,507 file hashes and 18 runtime checks** passed. New MSIX
`dist/store/IconEvolver-0.7.1-M6-x64.msix` has SHA-256
`23ad8fdb60aa9f56347433c19d8f3a022ee526f2e6cd0142a9b7846a1a0b53ca` and passed
MakeAppx/CRC/manifest validation. Uploaded it to Submission 1; December 19
follow-up overview confirms **Validated** and **Packages Complete** for 0.7.1.
The earlier artifact records below are retained as historical checkpoints.

Refreshed expired Microsoft sign-in and saved Properties; overview explicitly
showed **Properties Complete** with the privacy notice, public GitHub support
links, design category and AI declaration. Free pricing remains unset because
the retail-price selector returned no results for Free and 0.00; no paid price
was substituted. Full release remains pending.

- All 577 tests passed with Windows Tk enabled.
- Portable preview: `dist/preview/IconEvolver-0.7.0-M6-windows-x64.zip`.
  SHA-256 `876fbba74273ac5deafae71212dd2138139aa4385fc10e8ae383749e6a1bb627`.
  All 1,506 extracted file hashes and packaged runtime checks passed on this PC.
- Unsigned MSIX: `dist/store/IconEvolver-0.7.0-M6-x64.msix`.
  SHA-256 `b7516b12b0fc08f1cc7b94760b0fda733366545f6eeea760eccbab40c53eb29e`.
  Microsoft MakeAppx validation and archive/manifest checks passed. Installation
  and Store server validation are not yet verified.
- Azure runs the new package and displays IconEvolver Community over HTTPS (200).
  Catalog generation remains 3. The verified SQLite backup and prior source/units
  are retained under `/var/backups/iconevolver-rebrand-20261218T214420Z` on the VM.
  Existing service/resource names, DNS, OAuth registration, catalog repository and
  owner identity remain transitional compatibility dependencies, pending cutover.
- Created Store Submission 1, ID `1152921505702763692`, still in draft. After the
  owner enabled file-URL access, the 0.7.0 MSIX upload succeeded. Saved it and
  verified **Validated** and **Packages Complete** in the overview. The
  `runFullTrust` approval warning still needs certification review. No certification
  request or publication occurred. The Properties form has unsaved category and AI
  declaration selections; privacy and release notes are drafted in PRIVACY.md and
  STORE_SUBMISSION.md.

## Account and catalog checkpoint (December 19)

After the owner completed Cloudflare verification, account settings showed the
requested email already verified on the existing account. Owner explicitly chose
renaming that account instead of creating a separate one. Submitted the displayed
rename confirmation; itch.io reported **Your username has been changed**. Dashboard
now identifies **IconEvolverUser**, retaining all six projects: five published and
one draft. Old profile links redirect to the new URL. The site locks another rename
until December 26. No account transfer, new password, role change or new account
was necessary. Numeric owner identity remains unchanged.

Updated the two matching live Community records using the tested owner-scoped
`tools/rename_community_creator.py`. Only mutable creator labels and project URLs
changed; listing IDs, owner/upload IDs, artwork hashes, provenance, licenses,
moderation states and previous audit rows were preserved. Added a rename audit
entry per changed record and advanced desired generation once. Private pre-change
SQLite backup passed integrity check at
`/var/backups/iconevolver-creator-20261219T170231Z/catalog.sqlite3`.
Normal sync succeeded: public catalog and HTTPS portal both report generation
**4**, two listings, IconEvolverUser and new project URLs. Service remains active.
Three synthetic migration tests passed, covering dry run, backup, foreign-owner
scoping, all moderation states, idempotence, invalid records and rollback.

Store 0.7.1 validation is confirmed. Pricing draft remains incomplete with no
verified Free price. English listing text and partial IARC answers were saved;
screenshots and remaining content/safety declarations are pending. runFullTrust
explanation was submitted through Save, but overview still reports Submission
options Incomplete. No certification or publication occurred. DNS/OAuth and the
Community repository remain compatible old-name endpoints pending coordinated
cutover; the bundled seed and historical captures still need explicit treatment.

## Migration sequence and acceptance checks

1. Rename the Python package/imports, UI, product metadata, executable/assets,
   exports and active documentation. Preserve existing SQLite images/lists,
   LicenseReviews, itch settings, Community opt-in and Windows vault keys with
   isolated migration tests, including conflicts and failure recovery. Existing
   exports must import with their original hashes and source/license evidence.
2. Completed: rename the existing account to IconEvolverUser and verify retained
   projects. Account ownership and roles remain unchanged; live mutable catalog
   labels/URLs are updated with preserved provenance and moderation history.
3. Inventory and back up Azure data before coordinated deployment. Update OAuth
   callbacks, catalog URLs and client settings together. Some Azure resource IDs
   cannot be renamed in place; record each proposed replacement and disposition
   before removing any existing infrastructure.
4. Prepare MSIX using the exact identity and publisher values issued by Partner
   Center. Verify install, launch, data/credential access and update behavior. The
   current unsigned portable ZIP is not yet Store-ready.
5. Capture the actual renamed application for journey PDFs and Store screenshots.
   Preserve historical screenshots/research as historical evidence rather than
   rewriting their pixels or original provenance.
6. Complete the listing, privacy/support information and certification checks.
   Record actual distribution evidence for later trademark preparation; a draft
   listing or reserved name alone does not establish genuine use.

The initial source audit found 95 affected files across source, tests, tools,
deployment and active configuration. Product-specific local data paths and vault
service names need compatibility handling before blanket text replacement.

Next: coordinated endpoint cutover; actual Store installation/update tests; refreshed current journey PDFs,
listing/support/privacy materials and certification. Rename the checkout directory
and migrate the physical legacy profile only in a safe offline window. Historical
screenshots, research, releases and provenance remain identifiable originals.
The full migration is not complete. No source commit or push has been performed
or authorized by this plan.
