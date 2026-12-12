# M3 advisor UI acceptance evidence

These are actual **IconPress product UI** sessions, not the M2 QA runner or a saved
text report. Captured on Windows during the December 11 Eastern session (source
retrieval is December 12 UTC). Original JPEG capture bytes were visually reviewed
for credentials/unrelated personal data and saved without editing.

| Screenshot | Observed behavior |
|---|---|
| [01 Notices declined](01-notices-declined.jpg) | Live search returned four evaluated records. All four blocked with attribution/share-alike declined. All-results filter exposes explanations and obligations. |
| [02 Obligations accepted](02-obligations-accepted.jpg) | Checking the two preferences reclassified the same records without refetch: three policy eligible, one review required, zero blocked. |
| [03 Verified preview](03-verified-preview.jpg) | Selected eligible original was fetched from approved Commons media, hash/type/dimensions/decode checked, resized locally, and displayed beside its row thumbnail. |
| [04 Source evidence](04-source-evidence.jpg) | Original source URL, exact page ID/revision, policy version, timestamps and intent fingerprint shown. Additional media identity/hash/snapshot fields are scrollable below. |
| [05 Brand review](05-brand-review.jpg) | Brand use reclassified all four records to review required, showed `BRAND_REVIEW` and disabled further preview downloads. An already loaded local preview remains visible. |

Live query: `Red Panda at Singalila National Park`, Commons source, limit 10;
four records actually returned. Selected Commons page 49492464, revision
1290230660; source metadata retrieved `2026-12-12T04:28:15.802601+00:00`.
The one remaining review record was not promoted based on another result's success.
Evidence expires after 15 minutes; these captures are historical observations,
not continuing authorization.

The images were captured during live acceptance testing. Final small refinements
after that window launched added the creator/license preview caption, discarded
late preview responses when current preferences no longer allow them, and avoided
resetting the evidence scroll position on unchanged periodic checks. These were
included in the final automated Tk validation.

## Actual automated validation

Full offline suite including actual Tk widgets:

```powershell
$env:ICONPRESS_TEST_TK = '1'
.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider --basetemp=<fresh temporary directory>
```

Final result: **159 passed in 1.92s**. The five Tk checks cover real widgets with
injected synthetic data: preferences/filters/preview/evidence; clearing old rows
on empty/error responses; validation/background work/stale events; visible and
retryable preview errors; rejecting late preview responses after preference changes.
Service tests additionally cover mixed counts, expiry, invalid policy, no refetch
on preference changes and preview source/hash/policy failures. Default tests skip
the five Tk checks unless explicitly enabled. No automated tests make live requests.

Iterations: initial service suite 154 passed; first Tk suite 158 passed; a later
run hit one repeated-interpreter Tcl setup error (158 passed, one setup error).
Sharing a single Tk interpreter with isolated test windows, matching the product's
single-root lifecycle, resolved that setup issue; final full suite passed.
`uv lock --check --offline` passed; no dependency changes. `git diff --check` passed.

## Photograph notice

The photograph reproduced in screenshots 03–05 is **Red Panda at Singalila National
Park**, by **Biswabrata Dey**, from
[Wikimedia Commons page 49492464](https://commons.wikimedia.org/w/index.php?curid=49492464),
under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
Changes: resized for local preview/thumbnail and reproduced within a UI screenshot;
no AI editing. The photograph portion retains CC BY-SA 4.0 terms; no additional
restrictions are intended. This notice does not assign the photo's license to
separate application code or assert ownership/endorsement.

## Remaining scope

M3 uses literal keyword search. LangChain intent is M4; image editing/export are
M5; packaging is M6. Previews are on demand for eligible PNG/JPEG originals, with
placeholders for unavailable/excluded previews. Thumbnail rendering does not
override deterministic policy or the core editor guard. No model/paid calls,
API keys, commits or pushes were involved.
