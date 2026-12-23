# IconEvolver Microsoft Store submission

## Next release - trademark notice

In the next authorized Store submission, add the following to the **Copyright and trademark information** field of the English listing and preserve any existing copyright notices:

> IconEvolver™ and EnterpriseEvolver.ai™ are claimed trademarks. U.S. trademark applications are pending. Brand and logo use as another product's identity requires permission, subject to applicable law.

Keep the existing Store product name, publisher display name and assigned package identity. The published product description may introduce IconEvolver™ by EnterpriseEvolver.ai™. Confirm the application status before each future release and update the notice as appropriate. The publisher's future website branding is EnterpriseEvolver.ai™ — Small solutions, big results. The currently parked domain has no site deployment in this repository.

Reference: [Microsoft Store additional information](https://learn.microsoft.com/en-us/windows/apps/publish/publish-your-app/msix/add-additional-information) and [project trademark policy](../TRADEMARKS.md). Store listing and build changes are deferred until the next authorized release.

E181 - December 19, 2026: Owner explicitly authorized Microsoft Store certification submission of IconEvolver 0.7.2. Verified saved 0.7.2 Validated and all six sections Complete, then clicked Submit for certification. Partner Center confirms In certification: Submission Complete, Pre-processing In progress, Certification and Publishing Not started. Existing setting publishes automatically after certification passes. Site states a few hours, sometimes up to 3 business days; no approval or public availability claimed. Submission 1: 1152921505702763692, Store ID 9N9JPV8GT3P3. Actual screenshot docs/screenshots/store-072/submitted-certification.jpg. No new agreement checkbox or payment appeared. No runtime changes, tests, source commit or push. Next: inspect certification outcome and address any Microsoft feedback, then verify final Store acquisition after publication.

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

## Verified state

December 19 completion checkpoint: **all six Store draft sections now show
Complete**, and Submit for certification is enabled. No certification or
publication has occurred. Free pricing is saved as USD retail tier **0**.
IARC ratings were previewed, explicitly approved by the owner, and saved after
the owner authorized the Terms of Use/age-of-majority checkbox. US ESRB is
**Adults Only 18+**; other displayed regional ratings are 18+. Answers conservatively
include potential unfiltered online imagery/text, while stating that accessing
adult/violent material is not the app's purpose. Public Community prohibitions
are distinct from filtering all source searches or AI results.

Four actual 0.7.1 desktop screenshots were uploaded and saved: local before/after
style, holiday collage, My Images and license advisor. Originals, PNGs, upload
order and hashes are in [screenshots/store-071](screenshots/store-071/manifest.json).
No synthetic results, pixel repainting or paid AI calls were used for these captures.
The privacy capture is QA evidence only: action-button labels were visibly clipped
at the current display scaling and need a UI follow-up before a polished release.

Corrected the runFullTrust justification to fit the actual **500-character** limit;
its earlier 667-character value explains the prior Incomplete status. Re-saved
and verified Submission options Complete. Existing publishing option remains
publish after certification; final submission has not been performed.

Signed a separate portable EXE through the existing active Azure PublicTrust
profile. Authenticode Valid, Jonathan Silber, Microsoft timestamp; SignTool passed
with zero warnings/errors. The extracted signed ZIP verified all 1,507 hashes
and passed 18 packaged runtime checks. See [PACKAGING.md](PACKAGING.md).

The actual unsigned Store MSIX was rejected by normal local installation with
0x800B0100 (signature missing). Preserved it unchanged for Microsoft Store signing.
Built separately identified LocalTest packages with the existing public-trust
certificate, without trust-store changes. Installed 0.7.0, launched it, upgraded
to 0.7.1 and verified registered version 0.7.1.0/status Ok. Installed runtime
passed all 18 offline checks; Computer Use confirmed the upgraded UI and retained
existing My Images artwork and ordered holiday list. LocalTest has a different
publisher/package family and is not a test of the final Store signature, Store
acquisition or clean-machine behavior. It remains installed for further testing.

The earlier checkpoints below are historical and superseded by this section.

Store ID: `9N9JPV8GT3P3`. Submission 1: `1152921505702763692`.
Uploaded `IconEvolver-0.7.0-M6-x64.msix`, version 0.7.0.0, x64, minimum Windows
10 build 19041. Partner Center reported **Validated** and **Packages Complete**
after Save. The restricted `runFullTrust` capability requires certification
approval. No certification request or publication has occurred.

On December 19 refreshed an expired Microsoft sign-in, restored the form and saved
Properties. The overview explicitly reported **Properties Complete**. Saved values:
Multimedia design → Illustration + graphic design, generative AI declaration,
personal-information answer Yes, direct privacy text, GitHub project website and
public GitHub Issues support link. The support repository is public with Issues
enabled. Exact notice: [PRIVACY.txt](../resources/privacy/PRIVACY.txt).

Runtime 0.7.1 adds the same notice through Privacy in the main window and Privacy
and data use in AI settings. All 580 tests passed with Windows Tk enabled. Its
portable build passed all 1,507 file hashes and packaged runtime checks. The new
MSIX passed MakeAppx and archive/manifest checks and was uploaded to the Store
draft. The December 19 follow-up overview explicitly reports 0.7.1 **Validated**
and **Packages Complete**. It also still lists the earlier validated 0.7.0.

Pricing remains incomplete. Selected USD - United States as the base currency,
but the Retail price selector returned no results for Free and 0.00. Cleared that
filter; Save draft retained an incomplete pricing draft, with no verified Free
price and no paid substitute. Worldwide markets and public
discoverability were Microsoft defaults, not newly published settings.

Saved the English description, short description, initial product feature and
Developed by field. The overview now reports Store listings Incomplete (screenshots
still missing). Saved a partial IARC draft: All Other App Types; no bundled
ratings-relevant content; Yes for native image sharing and online content,
including AI. Age ratings now reports In Progress. Remaining content/safety
questions are unanswered; no rating or agreement was finalized. Submitted the
runFullTrust explanation through Save; overview still reports Submission options
Incomplete, so further review is required. No certification submission occurred.

## Proposed customer description

Find an image, understand its source terms, make it your own and keep its history
with the finished artwork. IconEvolver combines image discovery and license-aware
reuse with local editing, optional AI creation and export tools.

- Search image sources and inspect corroborated license information.
- Compare a verified original with your edited result.
- Create images from a description using your own supported provider API key.
- Save images and ordered lists, and compose printable collages and cards.
- Export artwork, Windows icons and applicable source/license notices together.
- Prepare eligible artwork for an explicit CC0 Community release.

The app is free. Optional AI services require your own provider account/key and
may incur charges from that provider. Internet access is needed for discovery,
AI requests and Community functions. Local editing and export can be used without
an AI request. License checks and provenance are decision support, not a legal,
ownership, exclusivity or trademark-clearance guarantee. Community publication is
separate from saving a private image or brand asset.

## Proposed certification notes

IconEvolver is a desktop Python/Tk application packaged as MSIX. The runFullTrust
capability is used to launch the packaged desktop process, provide file open/save
dialogs, read/write the user's chosen artwork/export locations, maintain its local
SQLite image library and use Windows Credential Manager when the user explicitly
saves a provider API key. It does not require administrator elevation. Optional
AI requests go directly to the provider selected by the user with their own key.
No key is needed to inspect the main UI or use local image/collage/export features.
Shared Community browsing defaults off and posting requires separate browser
sign-in and explicit review/consent. No Microsoft Store commerce integration is
used; the app itself is free. This is a draft explanation, not a claim Microsoft
has approved the restricted capability.

## Remaining release checks

- Owner explicitly chose renaming the existing itch.io account. The site confirmed
  IconEvolverUser and the dashboard retained all six projects (five published,
  one draft). Old profile links redirect; another rename is locked until December
  26. Same account ownership is retained; no transfer or new password was needed.
- Complete privacy, support, accurate Store declarations, pricing/availability,
  age ratings, actual current screenshots and submission options.
- Perform MSIX installation/update checks. Developer Mode was not enabled at the
  registry location inspected; no security setting or trust certificate was changed.
- Review the two validated draft package entries before final certification;
  preserve the local 0.7.0 artifact as recovery evidence.
- Finish the documented migration/cutover, review the full draft, then submit.

Sources: [MSIX privacy/support information](https://learn.microsoft.com/en-us/windows/apps/publish/publish-your-app/msix/support-info),
[Store policies](https://learn.microsoft.com/en-us/windows/apps/publish/store-policies),
[itch.io administrator guidance on ownership transfers](https://itch.io/t/183061/transfer-project-ownership).

## December 21 — 0.7.3 release candidate (E204)

The hosted Trademark Advisor feature is merged into local master at source commit `aaf658ff743fd946fd73188ae9bd1d80358083e0`. Version 0.7.3.0 Store MSIX is `dist/store/IconEvolver-0.7.3-M6-x64.msix`, SHA-256 `e164b2ce5ae6c51814fdc4ecb7ee72ef87ec56f02984709539c671488243b352`. MakeAppx validation, CRC and all 1523 signed-portable payload hashes passed. Outer MSIX signing is deferred to the Microsoft Store. No package upload, installation or certification for 0.7.3 has occurred. Before submission, use the updated December 21 privacy notice from `resources/privacy/PRIVACY.txt` and prepared release notes `build/store-release-073-whats-new.txt`. Keep the published 0.7.2 build available until certification completes.

The signed portable ZIP is `dist/final-073/IconEvolver-0.7.3-M6-windows-x64-signed.zip` with adjacent SHA-256 checksum. All 602 regression tests (including Tk) and all 18 extracted frozen runtime checks passed on the development PC. SignTool verified the extracted EXE signature and timestamp with zero warnings/errors. Live trademark retrieval from the signed EXE returned five passages and updated the daily allowance. Evidence: `docs/screenshots/trademark-hosted/signed-073-retrieval.jpg`, `build/release-073-signed-smoke.json`, and `build/iconevolver-073-extracted-signature.txt`.

## E205 — December 21, 2026, 0.7.3 certification submitted

Microsoft Partner Center accepted submission 2 (1152921505702781331), Store ID 9N9JPV8GT3P3. The 0.7.3.0 MSIX is validated and saved as the updated package, with its existing runFullTrust warning. The English listing description and release notes describe the Trademark Advisor, and the tester instructions explain the free hosted search. Properties saved the exact bundled December 21 privacy notice, verified by reopening and comparing all 4559 characters excluding the terminal newline. Submission Complete, Pre-processing In progress, Certification and Publishing Not started. Publishing will automatically begin when certification passes. The 0.7.2 Store listing remains live pending this outcome. [Certification evidence](screenshots/store-073/submitted-certification.jpg).

The [GitHub 0.7.3 release](https://github.com/EnterpriseEvolver/IconEvolver/releases/tag/v0.7.3) is public with verified signed portable ZIP and SHA-256 checksum. The remote ZIP digest and size matched the prior verified candidate. Master and annotated version tag were pushed with owner authorization.

## E216 - December 21, 2026, 0.7.6 certification submitted

Partner Center accepted submission 4 (1152921505702788816), validated Windows x64 package 0.7.6.0, with the previously approved runFullTrust desktop capability declaration. 0.7.5 is live until this update passes. Submission complete, pre-processing in progress; automatic publication after certification. Updated release notes describe private JPEG/MPO primary-photo import, orientation and error messages. The existing privacy notice remains appropriate. Signed portable release: https://github.com/EnterpriseEvolver/IconEvolver/releases/tag/v0.7.6.

## E224 - December 22, 2026, 0.7.7 certification submitted

Partner Center confirmed 0.7.6 is live and accepted submission 5 (1152921505702791701), Store ID 9N9JPV8GT3P3. The 0.7.7.0 Windows x64 MSIX validated and was saved with the existing runFullTrust declaration. Updated English release notes and certification instructions describe the new bundled 14-page architecture Help guide. The existing privacy notice remains appropriate and is byte-identical to the packaged notice. Submission Complete, Pre-processing In progress, Certification and Publishing Not started. Automatic publication is selected. Candidate `dist/store/IconEvolver-0.7.7-M6-x64.msix` SHA-256 `ed0db61fbfad1956fbb60b9526385c906c80f2f406161574b9b0132e09312265`; MakeAppx and all 1485 signed portable payload hashes passed. Store installation and outer signature await certification. [Signed GitHub release](https://github.com/EnterpriseEvolver/IconEvolver/releases/tag/v0.7.7) is public and verified.

## December 22, 2026 - 0.7.8 certification

Submission 6 (1152921505702804072) accepted, 0.7.8.0 sole validated package. Store listing copyright/trademark field limits input to 200 characters. Saved: IconEvolver™ and EnterpriseEvolver.ai™ are trademarks claimed by Jonathan Daniel Silber. U.S. applications pending. Brand and logo use requires permission, subject to applicable law. The new Small solutions, big results tagline and About release notes are saved. Automatic publishing after certification. Submission complete, pre-processing in progress.

## December 22, 2026 - 0.7.9 superseding certification

Owner authorized cancelling only pending 0.7.8 certification and resubmitting submission 6 with sole validated 0.7.9.0 package. Neutral trademark notice saved in the 200-character field, 0.7.9 release/testing notes saved, automatic publishing retained. Verified Submission Complete, Pre-processing In progress. Previous live Store 0.7.7 remains available during certification.

## December 23, 2026 - 0.7.10 submission 7

Partner Center confirmed submission 6 (0.7.9) live. Submission 7 (1152921505702806391) accepted the sole validated 0.7.10.0 MSIX with the updated release notes and certification instructions. Submission Complete, Pre-processing In progress, Certification and Publishing Not started; automatic publishing retained. The signed executable is embedded in the Store MSIX; Microsoft signs the outer package. See E244 for SHA-256 and smoke results.
