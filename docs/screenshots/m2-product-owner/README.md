# M1/M2 product-owner acceptance evidence

Actual execution on Windows, December 11, 2026, 18:25 Eastern
(23:25 UTC). These screenshots show a QA runner executing the existing
CLI/core services. They do **not** show the M3 advisor UI, which is not yet
implemented. This set supersedes the earlier Notepad test-report screenshot
as the primary milestone evidence.

| Evidence | Actual observation | Result |
|---|---|---|
| [1. Live discovery](01-live-discovery.jpg) | Actual CLI query `cat --limit 3 --live`, exit 0, three records. BY 2.0 and BY-NC-SA 2.0 retained with their exact versions; discovery makes no eligibility claim. | Pass |
| [2. Source corroboration](02-source-corroboration.jpg) | Fresh Openverse discovery plus Commons API verification of page 49492464, revision 1290230660. Discovery/source BY-SA 4.0 match; snapshot digest and obligations shown. | Pass |
| [3. Policy decisions](03-policy-decisions.jpg) | Same fresh asset/evidence re-evaluated without refetching. All seven expectations below matched. | Pass |
| [4. Offline suite](04-offline-suite.jpg) | Actual pytest subprocess output: exit 0, **143 passed in 0.34s**. | Pass |

## Policy scenarios observed

| Scenario | Expected and actual |
|---|---|
| Commercial use, credit and share-alike accepted | Eligible / `ELIGIBLE` |
| Credit declined | Blocked / `ATTRIBUTION_DECLINED` |
| Share-alike declined | Blocked / `SHARE_ALIKE_DECLINED` |
| Brand identity | Review / `BRAND_REVIEW` |
| Missing evidence, controlled negative | Review / `SOURCE_UNAVAILABLE`, `LICENSE_MISSING` |
| Expired evidence, controlled negative | Review / `EVIDENCE_STALE` |
| Invalid policy, controlled negative | Blocked / `POLICY_INVALID` |

The final three scenarios deliberately alter inputs in the QA runner; they
are not claims of actual source/API outages. The offline suite separately
checks rejected editor calls, identity/license conflicts, unsafe images,
redirect/private-host rejection, discovery empty/error paths and CLI behavior.
Those cases use synthetic fixtures and mocked adapters, not live model calls.

## Reproduction and retained evidence

From the repository root:

```powershell
.venv/Scripts/python.exe tools/capture_m2_evidence.py --live
```

The runner executes the actual discovery CLI as a subprocess, directly invokes
`OpenverseClient`, `CommonsVerifier` and `evaluate`, and then runs:

```text
python -m pytest -q -p no:cacheprovider --basetemp=<fresh temporary directory>
```

- [session.json](session.json): exact subprocess arguments/output, UTC times,
  fresh source asset/evidence/snapshot, all seven decisions and expectations.
- [discovery-cli.stdout.json](discovery-cli.stdout.json): actual CLI stdout.
- Screenshots are original captured JPEG bytes, visually checked against the
  active QA tab. No secrets or unrelated personal documents are visible.

## Product-owner assessment and limits

M1/M2 behavior met these observed checks. This is evidence of CLI/core behavior,
not a finished desktop product or a legal guarantee. The application has no
advisor/gallery UI, LangChain intent flow, live image editing, export bundle
or packaged executable yet. No artwork was downloaded; no paid/model call was
made. Fresh metadata becomes historical evidence after its 15-minute TTL and
cannot be reused as an editing authorization.

Environment finding: the first sandboxed Tk launch could not load `init.tcl`;
the same installed runtime worked outside that sandbox. No runtime installation
or permission changes were made. Existing uv/default pytest cache permission
issues were avoided with direct venv Python, a fresh temp directory and disabled
pytest cache. These are development-environment limitations, not app failures.

Next milestone: M3 advisor UI, with visible results, preference controls,
counts/filters, source evidence and explanations for excluded assets.
