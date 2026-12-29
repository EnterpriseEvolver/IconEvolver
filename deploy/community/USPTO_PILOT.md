# Local federal name research pilot

## Hosted exact wording checks

Open [Check a name](https://enterpriseevolver-iconevolver-community.eastus.cloudapp.azure.com/trademark-check)
from a browser while older clients await a Windows update. The form and script
are `wording.html` and `wording.js` in the service directory. Include
`federal-web.conf` in the HTTPS server alongside the lookup snippet.
The lookup uses [USPTO Table 1 and the section 71 addendum](https://www.uspto.gov/sites/default/files/products/tmdailyapp-documentation.pdf).
Unmapped codes and inconsistent registration metadata require verification.

The production VM hosts a compact, read-only index, separate from the local
pilot and the paid guidance provider. A user who accepts a name check and
passes the AI screen sends normalized wording to `POST /api/trademark/v1/exact`.
The JSON request is one string. The reply gives the file date, at most 15
serials and an overflow flag. A normalized match ignores punctuation, case
and spacing. It does not compare classes, sound, translations or artwork.
The service considers at most 2,000 serials per key. No-hit responses switch
to manual review when the data is over three days old. A failed API call
is unknown. The hosted copy contains no contact information or raw XML.

### Daily service on the existing Community VM

The lookup reads `/var/lib/iconevolver-federal/current.db`. For incremental
coverage this points to `/var/lib/iconevolver-feed/live.db`. Each lookup
resolves the pointer and opens the snapshot read-only. The original compact
database stays in the federal service directory as the bootstrap fallback.

The persistent `iconevolver-uspto.timer` checks at 10:15 and 19:15 UTC with
up to 12 minutes of jitter. A missed run is picked up after reboot. The
worker fetches the official daily catalog and applies only consecutive new
dates, up to seven days and 160 MiB of compressed updates per execution.
It keeps a SHA-256 and row receipt for each applied daily archive. It stops
on a gap or changed size or release date in a previously receipted listing.
This does not detect silent replacements of the same size and release date.
Periodically reconcile with an independent snapshot. Annual rebuilds still
require operator review.

The unprivileged worker makes a private copy on the VM, builds the serial
index once, checks ZIP length, CRC, XML dates and identities, and updates
only serials with equal or later transactions. It flags conflicting equal-day
evidence and dates beyond the input file. Text removed from a case also
removes the old wording. A quick SQLite integrity check and a read through
the search code precede an atomic rename. Failed runs retain the last
working file. The worker is limited to 30% of one CPU, 184 MiB memory and
55 minutes. It reserves at least 5 GiB plus space for two copies before
starting. Keep the updater separate from public web permissions.

**Operator checks** via Azure VM Run Command

```sh
systemctl list-timers --all iconevolver-uspto.timer
systemctl show iconevolver-uspto.service -p Result -p ExecMainStatus
journalctl -u iconevolver-uspto.service -n 12 --no-pager -o cat | grep -E '^(Verified|Update held|Published|Up to date)'
df -h /
```

An inactive oneshot after success is normal. Check the public snapshot date
and the last service result before retrying with `systemctl start iconevolver-uspto`.
If a gap persists, review the publication catalog instead of advancing the
date manually. Pause the timer for a rejected key or sustained resource pressure.
Use the documented full rebuild for archive changes and feed discontinuities.
For rollback, stop the timer, wait for a running job to finish, verify
`previous.db`, then atomically replace the link in the federal directory with
a temporary symlink to the last good file. Restore the feed pointer only
after testing the repaired live copy.

Azure Managed Run Command receives the ODP key as a protected parameter.
The installed root-owned file under `/etc/iconevolver-uspto` is mode 0400.
Only the updater gets a runtime copy via systemd LoadCredential. Root and
admins with VM command rights remain trusted. For rotation, pause the timer,
replace the file atomically via a protected parameter, test the job, then
resume and revoke the old key. Never print key contents or download URLs.
Review billing regularly. Storage transactions and egress are usage-based.
A $35 Azure budget alert does not automatically stop services.

### Full historical rebuild and manual recovery

1. Check the Azure billing account's month-to-date charges, support renewal,
   remaining days and forecast against $35. Stop before any new paid resource.
   Keep keys outside the source tree. A one-run key authorizes one intake only.
2. On the build PC, compare the official catalog against the prior manifest.
   Take the historical edition and every subsequent daily file with overlap.
   Check release timestamps, sizes and local hashes. Review replacements and
   rebuild from clean inputs for a changed file. A gap blocks promotion.
3. Use the rebuild and verify commands below with the new end date, working
   from a SQLite backup of the last good master for append-only changes.
   Close writers before verifying. Preserve the master and the earlier pilot
   reference to reproduce the equal-date exceptions. Keep catalog, manifests,
   and raw archives off the VM and out of Git. Check the current report for
   updated annual dates, missing text, filing drift and unexpected changes.
4. Run `python -m deploy.community.uspto_snapshot SOURCE BASELINE VALIDATION NEW.db`
   with the verified working catalog, the earlier small pilot database and
   current verifier JSON. Use a fresh output path. It emits a read-only search
   projection and gzip copy. The review flag covers post-cutoff status dates
   and known same-transaction disagreements with the reference. The reference
   sample cannot detect all possible discrepancies in historical inputs.
5. Transfer only the compressed snapshot over approved HTTPS. The initial
   upload used a time-limited loopback receiver with per-block SHA-256 checks.
   The staging route and process are disabled outside deployment. Verify both
   file digests against the trusted build PC before opening a replacement.
   Check SQLite integrity, row counts, date, registered and pending examples,
   unknowns, a miss and exact index performance. Do this under low priority.
6. In `/var/lib/iconevolver-federal`, place the verified DB under a new versioned
   filename with read-only permissions. Record the existing `readlink current.db`.
   Point a new temporary symlink at the new file and atomically rename that
   link over `current.db` on the same filesystem. Each request opens a fresh
   read-only connection. Keep the preceding version. Restore its pointer the
   same way if smoke tests fail. Never write into the live SQLite file.
7. Check HTTPS lookup, Community catalog and guidance health, free memory,
   restarts and billing. Record the new file window, receipt digest, size,
   counts, anomalies and smoke results. Retain the last verified version
   and show its actual date when an update is blocked.


The service uses `iconevolver-federal.service`, `federal-limit.conf` (nginx
http context), and `federal.nginx.conf` (existing HTTPS site). A separate
worker listens on loopback 8084. The service has a 72 MiB ceiling and 25%
of one CPU. The query budget is 5,000 per UTC day per running process.
Nginx limits each IP to 12 requests per minute plus a short burst. These
limits protect capacity. Azure's billing alert is independent.

## Inventory before importing

From the repository root, in a new PowerShell session, use the project virtual environment and a
private folder outside the repository. Get the Open Data Portal API key directly from USPTO.
Use the local masked prompt each run. A browser login alone does not authorize the API.

```powershell
$env:PYTHONPATH = 'src'
$incoming = Join-Path $env:LOCALAPPDATA 'IconEvolver\USPTO-staging'
.venv\Scripts\python.exe -m deploy.community.uspto_download $incoming --masked --download
```

Omit `--download` to request only the catalogs. The command writes a new inventory JSON
for each run. The staging folder can contain public owner details in raw XML. Keep these
files out of the app package, logs and source control. A previously downloaded ZIP with a
different size must be reviewed. The operator should compare release dates against older
inventories for replacements before trusting same-size files.

For a downloaded catalog and an existing pilot database, compare receipts using the
specific manifest from the current run and the daily window you need.

```powershell
$index = 'D:\USPTO\sample.db'
$manifest = Join-Path $incoming 'inventory-REPLACE_WITH_RUN_NUMBER.json'
.venv\Scripts\python.exe -m deploy.community.uspto_inventory $incoming $index $manifest --start 2026-01-01 --through 2026-12-28
```

Exit 2 means review the reported gaps, changed receipts, missing downloads, XML dates or
unimported files. A missing calendar date needs a check against the publication schedule.
Validate the last annual part against the official inventory even when the available numbers
are contiguous. A local SHA-256 match establishes consistency with an earlier import.
It cannot independently authenticate the source or rule out a revised publication.

## Build an isolated index

For a full **reviewed** manifest use a separate staging directory on a local
volume with space for the entire input, working index and 100 GiB reserve.
Use one historical edition only. Never put the one-run key in a shell argument.
The reviewed JSON must list only public ZIP names and their exact byte sizes
under `bytes`. Set the dates from the daily payload filenames, not release dates.

```powershell
$env:PYTHONPATH = "src"
$stage = 'D:\USPTO\verified'
$previous = 'D:\USPTO\previous'
$manifest = 'D:\USPTO\reviewed.json'
$isolated = Join-Path $stage 'catalog.db'
.venv\Scripts\python.exe -m deploy.community.uspto_download $stage --existing $previous --portal-inventory $manifest --masked --download
.venv\Scripts\python.exe -m deploy.community.uspto_rebuild $manifest $stage $previous $isolated --start 2025-12-29 --through 2026-12-27 --workers 4
.venv\Scripts\python.exe -m deploy.community.uspto_verify $manifest $stage $previous $isolated --start 2025-12-29 --through 2026-12-27
```

Each worker imports one XML archive in a private database. A single writer
merges the annual segments in numeric order followed by chronological daily
updates. A receipt commits with each successful merge. Resume using the same
manifest, folders and dates. A changed receipt requires review, not overwriting.
The rebuild and verification steps read local files and need no portal sign-in or API key.
To check progress, open the working database read-only and run
`SELECT count(*), sum(records) FROM imports;`. The first number counts committed
archives. The second counts source rows, including repeated daily records.
For example, the July 22, 2026 daily file contained 69,513 rows for 37,073 serials.
The importer merges repeats only when all retained fields agree within that file.
Conflicting daily versions and repeated serials within a historical part stop the
import before the receipt is written.
The optional `--wait` argument gives the importer a timeout in seconds to wait
for each missing archive during an active transfer. Allow only one importer per
database. Run verification when the import stops successfully. The report checks
the SQLite integrity, receipt set, SHA-256 consistency and ZIP member CRCs across
both directories. The checksum relates these local copies to imported bytes.
It is not a USPTO digital signature. Archive date discrepancies and missing text
require separate coverage review even when file integrity succeeds.

Use a private working directory outside source control and keep original ZIPs together.
Only use a trusted index built with this script. From the checkout in PowerShell,
replace the two paths and example dates with files in your own download inventory.

```powershell
$incoming = 'D:\USPTO\downloads'
$index = 'D:\USPTO\sample.db'
.venv\Scripts\python.exe deploy/community/uspto_index_pilot.py $incoming $index --annual-part apc18840407-20251231-94.zip
.venv\Scripts\python.exe deploy/community/uspto_index_pilot.py $incoming $index --start 2026-12-22 --through 2026-12-23
$env:ICONEVOLVER_USPTO_PILOT_DB = (Resolve-Path $index).Path
.venv\Scripts\python.exe -m iconevolver.clients.windows
```

In the naming shortlist, highlight a single row to read its exact-name evidence.
This uses local SQLite and works independently of paid AI checks. In individual
name research the same evidence appears with the official links after assessment.
Close this PowerShell session to end the opt-in. The database and ZIPs remain on disk.
No records from this sample are bundled in the app.

## Reading the evidence

The search compares letters and digits after case folding and Unicode normalization.
It ignores punctuation and spaces. Exact matches include the transaction date, status
code and a serial-number link to [TSDR](https://tsdr.uspto.gov/). The pilot uses
a conservative subset of [USPTO status codes](https://www.uspto.gov/sites/default/files/products/tmdailyapp-documentation.pdf).
Verify the current record, classes, related goods and similar marks in the
[official search](https://tmsearch.uspto.gov/). A text-only sample omits design-only
marks, unindexed applications, spelling variants and common-law use.

## Import controls

- Inventory every part of a single historical release before describing its coverage.
  Repeat `--annual-part` for each reviewed file. A filename alone cannot date the snapshot.
  Each annual receipt records the creation timestamp, filing and transaction maxima,
  and counts after the filename cutoff. Check REVIEW messages against the source.
- Use overlapping daily windows. The importer keeps the latest transaction per serial
  and gives a same-day daily correction priority over historical data. It stops on
  conflicting same-day historical evidence. A changed archive requires manual review
  and a clean rebuild. Preserve the old database while validating a new one.
- Rerun the same window after restoring a missing archive. The pilot conservatively
  expects a file per calendar day within each requested window. Separate windows may
  leave gaps. Receipts for a window do not prove complete nationwide coverage.
- Only use this as a research sample. A production job still needs an authenticated
  feed inventory, verified dates and missing-file handling across all years,
  reissue detection, a complete rebuild benchmark, and an explicit freshness check.
  The pilot does not schedule requests or publish data to Azure.
