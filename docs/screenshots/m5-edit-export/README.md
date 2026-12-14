# M5 offline UI evidence

`01-offline-synthetic-edit-export.png` is an unaltered capture of the running
Windows Tk edit/export window on December 13, 2026 Eastern, after offline
acceptance passed. Title, prompt, model label and footer mark the synthetic test.
Original: generated blue rectangle. Result: prebuilt orange circle on that
rectangle. Both are project fixtures, not third-party artwork or Google output.
No real API key is displayed.

This demonstrates side-by-side images, model metadata and completed export in the
real UI. It does not prove live model access, generation quality or ownership.
See [report](../../m5-offline-acceptance.json) and
[guide](../../M5_GATED_EDITING.md) for validation and remaining checks.

`02-live-google-http400.png` is the actual December14 live test window after one
Google image-generation attempt failed with HTTP400. Empty original/result panels
and the failure message are the observed state; no edited image/export succeeded.
The public Commons source title and star-overlay prompt are visible, no key or
photograph is displayed. Generate is disabled by the one-attempt test recorder.
This capture is failure evidence, separate from the successful synthetic demo.
