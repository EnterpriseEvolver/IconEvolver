# IconEvolver™ Community (M6)

**IconEvolver™ by EnterpriseEvolver.ai™** helps you discover, modify and create
images for your software and other projects.

EnterpriseEvolver.ai™ — Small solutions, big results.

U.S. trademark applications are pending. See [trademark and logo usage](TRADEMARKS.md).

**Trademark Advisor** helps you build a shortlist, screen selected names and
inspect U.S. trademark applications and registrations. Choose **Check a trademark**,
type a name and press Enter for a free search of the dated USPTO index on Azure.
Only the normalized name is sent. Click a serial number to inspect its record.
AI research also checks federal records after a Review assessment.
Use [the browser lookup](https://enterpriseevolver-iconevolver-community.eastus.cloudapp.azure.com/trademark-check)
for a free check without AI. Similar marks and related goods need separate review.
See [Trademark Advisor](docs/TRADEMARK_ADVISOR_RAG.md) for scope and use.

In the image License Advisor, click **Preview**, **Image**, **Source**, **License**
or **Policy status** to sort. Click again to reverse. Preview groups loaded
thumbnails first. Sorting keeps your selection and preserves the license decision.

Download IconEvolver from the [Microsoft Store](https://apps.microsoft.com/detail/9n9jpv8gt3p3)
or [GitHub releases](https://github.com/EnterpriseEvolver/IconEvolver/releases).
Existing IconPress exports remain supported. Existing local profiles and saved
API keys remain accessible through explicit compatibility handling.

**Privacy** in the main window and **Privacy and data use** in AI settings open
the bundled notice without a network request. The public support link is available
there too; do not post private images, keys or account details in public issues.

IconEvolver combines Openverse discovery, exact-file Commons corroboration and deterministic license policy with a Windows advisor. M4 adds configured reasoning adapters; M5 adds local icon styles and gated Google and OpenAI image editing, comparison and PNG/ICO export with provenance and notices. Google text intent has a real smoke check; local editing and export were verified on a real Commons photo. The user reported a successful live Google edit. OpenAI image editing remains mock-tested. See `docs/STATUS.md` for verified results.

## Choose how to start

Choose a file or enter a description to start.

Select **Help I Want To…** in the top-right corner to open an illustrated PDF
journey for brand artwork, creating from scratch, sharing to Community, or
creating a holiday card collage. The guides are included in the Windows package.

- **Import…** opens an image file for local editing or a saved IconEvolver export folder for re-export.

- **Find & modify** searches existing images and checks their licenses. Pressing Enter also starts this search. Select an eligible result to edit it.
- **Create from scratch** opens a text-only prompt for review. No search or source image is needed. Only the paid Generate button sends it to the image provider.

## Edit a company image on this PC

[See the editor with synthetic artwork](docs/screenshots/internal-editor92.png)

1. Choose **Import… > Image file…** and select a single-frame PNG, JPG or JPEG up to
   10 MB and 16 megapixels. For SVG, export a PNG from your design application first.
2. Enter the owner or organization. Optionally include an approval ticket or
   asset reference. These values are saved in plain text, so omit secrets.
   Confirm that you have permission for the intended edits and internal use.
3. Set zoom, horizontal and vertical crop position, brightness, contrast, shape,
   rotation and grayscale. Choose **Apply changes** to review the edited icon.
   **Reset** restores the initial controls.
4. Optional **AI edit...** lets you select Google or OpenAI and describe a change.
   Approval is separate for each paid request. Only approve if external processing
   is permitted. The provider receives the applied 1024 px icon without embedded
   metadata and your prompt. Review provider terms. The result opens in its own
   editor. Apply changes to export or save it as a separate draft.
5. Choose **Save internal copy...** and a parent folder. Use a private location
   outside synced folders if your company requires it. The new folder contains
   a 1024 px PNG, multi-size Windows ICO, INTERNAL_USE.txt, provenance.json and
   SHA256SUMS.json. It omits the source path, original file and embedded metadata.

The version 1 permission record documents the user's statement and source hash.
It does not verify ownership or create a license. Keep existing permissions and
required notices. Private imports and their AI edits cannot be published through IconEvolver.
Brand identity remains review-only. The online catalog rules are unchanged.

### Resume a private edit

Choose **Save draft** before closing or exporting. **My images** lists saved
private drafts and finished artwork. Double-click a private draft, confirm permission again and
choose **Apply changes**. **Update draft** replaces the saved settings.
Removing a draft leaves originals and exports intact.

Drafts are unencrypted in `%LOCALAPPDATA%/IconEvolver/images.db`. Existing installations
retain `%LOCALAPPDATA%/IconPress/images.db` until migration. They contain
the source snapshot (including original metadata for local imports), name,
thumbnail, owner, reference and settings. AI drafts use the generated PNG as
their source and keep the latest provider/model record. Prompts and reusable
upload consent are not stored. No upload is required to resume editing.

### Arrange images and create print collages

Open **My images** and choose **New** in Image lists. Select saved images using
Ctrl-click or Shift-click, then choose **Add selected images**. Images enter the
list in the displayed order. Use **Move up**, **Move down**, or **Remove** to
arrange the sequence. Lists are stored locally and can be renamed, reopened or
deleted independently of saved images. Removing an image from My Images also
removes its list entries. Private drafts contribute their saved source image.

Choose **Create collage** for a list with at least two images. Pick a photo frame,
greeting card front, postcard front, coffee mug print area or custom dimensions.
Choose an equal grid or featured-image layout, select the starting image, adjust
orientation and spacing, and choose whether to crop or fit entire images. Confirm
permission, preview the composition and export a new folder containing 300 DPI
PNG and JPEG files plus the ordered source provenance and checksums. A collage
is a local print project. Review source permissions and keep required notices.
The mug presets are approximate starting dimensions. Measure the exact imprint
area and follow the printer's template for bleed, folds and handle clearance.
See [photo and card print sizes](https://developer.walgreens.com/support/image-requirements)
and [an example 20 oz mug imprint](https://photousacorp.com/products/20-oz-jumbo-white-mug).

## Find a subject and choose its style

Try **printing press cartoon** with **Commons direct** and **Find & modify**.
For a recognized style, IconEvolver searches the style and the underlying subject.
The printing press example also checks letterpress and Gutenberg press.
**Search with AI** can propose up to two related terms for other subjects and
separate style from the edit request. Select **Review keywords first** to see
the planned terms before discovery. Expansion applies to **All sources**, **Openverse for editing**
and **Commons direct**. The **Openverse Commons** research scope uses one query.

For graphic styles, IconEvolver compares up to four eligible previews locally
using flat areas and edge contrast alongside title matches. This can surface
useful photographs. It cannot guarantee what an image depicts. Select an image
and open **Edit & export** to review the suggested style prompt before paying.

Alternatively select **Create from scratch** to start with text alone. No
image is sent, including when a search result is selected. Check the prompt,
provider, account costs and model before pressing the paid Generate button.
Generated images have no verified Commons license. Review the output, provider
terms and possible third-party rights before use. Windows and Teams export work
for both workflows. Text-only generation has only been tested with mocks.

## Windows shortcut and Teams meeting exports

- **Save original + ICO + Teams** saves an eligible search result without editing or AI.
- **Save all** in the editor saves the finished image without another AI request.
- Choose a permanent folder. Each save creates a new subfolder. Use **Copy path** next to the file you need, or **Open export folder**.

The full-size image is named original, edited or generated with its PNG or JPG extension. Original-only bundles also keep an identical edited copy for re-export compatibility.

Windows picks the right
size from **icon.ico**. Keep that file in a permanent folder. Right-click your
shortcut and choose **Properties > Shortcut > Change Icon > Browse**.

The Teams background fits the whole image with blurred edges. Use **Teams options** in the editor for a center crop or to skip Teams. In Teams
select **Video effects > Add new** and upload **teams-background.png**.
Only upload the PNG. The full folder contains the original, prompt and notices.
To reuse a prior result, choose **Import… > Saved IconEvolver export…** and select the
complete export folder. Keep the original use and notice preferences.
Formatting runs locally, with online source rechecks and no paid generation.

## M5: gated editing and export (source version 0.3.0)

**Commons direct** searches Wikimedia directly. Choose it to avoid Openverse, or **Openverse for editing** to search Commons via Openverse. Click **Find & modify**.
Neither requires a key. **License preference** defaults to **All licenses**.
**Show** starts on **All images found**, with eligible images first. You can
preview excluded results. If acceptance is the only remaining step, review
**Decision & obligations** and accept the terms for that image. You can undo
this choice. It resets on a new search or a change of preferences.

To narrow the next search, choose **No attribution required** for CC0 only.
**Attribution acceptable** adds CC BY. **Attribution and ShareAlike acceptable**
also includes CC BY-SA. Both families support the unported or international
licenses for 1.0, 2.0, 2.5, 3.0 and 4.0. These last two choices accept the indicated obligations
for all matching images. All other verification checks still apply.
See the [M6 illustrated Windows guide](docs/screenshots/m6-advisor/IconPress-M6-guide.pdf) including [BYOK (Bring Your Own Key) setup](docs/screenshots/m6-advisor/byok-setup.png).
The selected limit applies to the first group of results. Use **Openverse Commons** or **All sources**
for broader research and **All images found** to see reasons for exclusions.
**All sources** is the default. It searches Commons directly first and then
checks the full Openverse index. Results are interleaved and deduplicated before the shared limit.
If a template-filtered Commons search is busy, IconEvolver tries full-text
search with the same license filter applied locally before using filename
prefixes. The limit is a maximum. Duplicates, unsupported formats, search
service availability and your filters can reduce the number shown.
If one service fails, you can still use results from the other. Community
creations on itch.io have their own search and are separate from editable sources.

The **Show** menu counts only images evaluated in this search. **Available to use**
means eligible under the current policy and intended use. It does not establish ownership
or trademark rights. **Needs further verification** and **Excluded by license policy**
let you inspect the reasons. Switching views does not repeat the search or enable editing.

### When Edit is disabled

Read the reason below **Edit & export**. Use **Source** for the original page.
For verified U.S. federal work from NASA, NOAA, USGS or the FAA, open the
agency review button or choose **AI review**. Both offer free confirmation
of U.S. use. Confirming enables editing when all other checks pass. The
optional paid assessment cannot confirm your intended territory for you. Check the source, intended use, credit, identifiable people, protected
marks, endorsement and any product approvals before confirming. Only confirm
if your use is within the United States and you have the necessary permissions.
Other government files and unsupported claims remain subject to review.
See [policy and references](docs/LICENSE_POLICY.md).

### Test license by URL

Select **Test license by URL...** at the top of the main window. Set your intended use
first. You can start without running a search.

- Paste a Wikimedia Commons PNG or JPEG file page, such as
  [ISS March 2009](https://commons.wikimedia.org/wiki/File:ISS_March_2009.jpg),
  or its HTTPS `w/index.php?curid=6343649` link. A successful file lookup
  replaces search results and opens the normal file-specific check.
- For an official [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)
  or [Creative Commons 4.0](https://creativecommons.org/licenses/by/4.0/) link,
  IconEvolver retrieves the English legal text. Read the AI recommendation,
  required conditions and excerpt in the scrollable assessment.
- For other sites, leave the URL blank and paste the complete public license
  text. Remove sensitive information first. IconEvolver does not visit other sites.

Standalone assessments are temporary and cannot authorize an image. Each new
AI request asks for confirmation and may incur a charge.

When a Commons lookup fails, **Verify license** retries the source for free.
For **Attribution required**, choose **Accept attribution for this image**.
**AI review** also offers free acceptance when only credit or ShareAlike
remains. The export includes the exact license version and supplied title,
credits, source, notices and a description of changes.

**AI review** can unlock **Edit & export** for a Commons image
whose rights were unclear. Choose a text model in **AI settings**. After you
confirm a potentially paid request, IconEvolver rechecks the file and sends
public page text, metadata and intended use. It sends no image or private draft.

**Policy eligible** with **No credit** means the model cited a supported grant that IconEvolver matched
to the file. The grant must allow use, editing, redistribution in a package
and commercial use without required credit or other conditions. **Favorable**
alone leaves unresolved issues in place. Open **Decision & obligations** for
details. A saved result can be read for free.

The local JSON record under `%LOCALAPPDATA%/IconEvolver/LicenseReviews` expires
15 minutes after metadata retrieval. Changing the revision, file hash, metadata,
use, software license setting or policy invalidates the match. Reopening the
image does not renew validation or start a paid call. Very long pages and
unmatched sources are not sent.
This preview uses policy 0.4.1. Keep the previous build for re-exporting bundles
bound to the earlier policy.

Before using Google, open **AI settings** or choose Google in the editor.
[Spend & cap](https://aistudio.google.com/spend) opens AI Studio to check monthly
spending for the project associated with your key.
[Prepaid balance](https://aistudio.google.com/billing) opens the billing account view.
IconEvolver sends no key in either link and cannot read your remaining budget.
[Google documents processing delays](https://ai.google.dev/gemini-api/docs/billing#project-spend-caps)
that can allow spending above a project cap.

Select an eligible image, then **Edit & export…**. For a style request the editor suggests Google with the style prompt ready. Otherwise it starts in **Local** mode. Pick Rounded square, Circle or Square crop and click **Apply
style (free)** to center crop on this PC. Source checks require internet.
For custom AI edits choose Google or OpenAI and use **Set up key** if needed. Enter instructions, compare the result
and export a new bundle containing a 1024-square PNG, multi-size ICO, exact
source/result bytes, attribution, artwork terms, evidence, provenance and hashes.
Source, policy and preferences are checked again before upload and export.

**339 offline tests passed**, including real Tk widgets and mocked Google and OpenAI HTTP.
A labeled synthetic desktop demo displayed both images and exported a verified
bundle. Those offline checks used no paid access. On December14, after the user
reported enabling prepaid billing, one live image request returned HTTP400; no
edited image/export was accepted. Model metadata lookup succeeded. A later user-run
edit showed Nano Banana 3 rejected max_output_tokens. The adapter now omits
that field for this model. The user reported a successful Google edit after the fix.
The updated editor provides **Error details** with masked Google messages,
rejected fields, actual request endpoint/options and response headers. Restart
the source app to load it; no additional paid call was made for this patch.
See [M5 instructions, screenshot and limits](docs/M5_GATED_EDITING.md).
Existing ZIPs remain M3; M5 currently runs from source.

## M4: natural-language search (source version 0.2.0)

**Search with AI** shows the text provider and reuses its session,
environment or Windows key. Google is the default. If no key is available,
setup opens. Keys entered for a session are only available in that instance.
The app searches the selected source with the extracted keywords and checks
licenses. Select **Review keywords first** for suggestions only, then click
**Find & modify** when ready. **Restore description** brings back your text.

M4 adds **AI settings** and **Search with AI** to the advisor. Choose Google,
OpenAI or Anthropic, select a suggested text model (or type a custom ID) and enter a masked local API key,
then search using a description. AI suggestions do not
change licensing preferences or approval. Keyword search still works without AI.

```powershell
uv sync --locked --inexact --extra ai --group dev
$env:PYTHONPATH = 'src'
.venv/Scripts/python.exe -m iconevolver.clients.windows
```

AI settings includes a four-step provider setup guide with official sign-up/key,
free-tier/credit, plan/billing and model links. Google is the default starting path.
Keys remain in memory unless explicitly saved in Windows Credential Manager.
Clicking Interpret sends your description to the selected provider and may
incur charges; that action sends no image bytes. M5's separate explicit Edit action
sends the verified original and prompt to the chosen image provider. Provider contracts and UI are tested
offline; one real Google Gemini intent-to-search smoke check has passed (10 returned/displayed results). See [M4 setup and acceptance](docs/M4_LANGCHAIN_SETUP.md).
The M6 package includes the M4 and M5 features.

## Historical M3 executable

The last M3 Windows x64 snapshot is `dist/IconPress-0.1.2-M3-windows-x64.zip`.
Extract the whole ZIP wherever you want, launch the executable inside its folder,
and create a desktop shortcut named **IconEvolver M3**. Keep `_internal` and notices
beside the executable. Both the version and milestone appear in the UI.
No installer is needed; later versions can live in separate folders.

See [packaging instructions, checksum and actual test results](docs/PACKAGING.md).
The original December 12 build encountered HTTP 403; December 13 anonymous
searches now return results. See the latest recorded package checks in the
packaging guide. This is an unsigned development-PC build, not M6 clean-machine
verification. ZIPs stay outside Git; Maven is not used.

### Connecting to Openverse

Normal searches need internet access but **no registration or bearer token**.
IconEvolver supplies its descriptive `User-Agent` and `Accept: application/json`.
App searches also specify `format=json` because Openverse can return its
HTML Image List page with HTTP 200 even when the client asks for JSON.
The browser recovery link still opens the human-readable page.

Click **Error details** in the footer to inspect the failed operation and
copy the diagnostic. For an unexpected format, the details include the
expected type and a recognized response type. Response bodies, cookies
and query URLs are excluded. No header configuration is needed. This matches Openverse's documented anonymous
access: [authentication and limits](https://api.openverse.org/v1/#tag/auth).
Headers identify the client and desired format; they cannot guarantee access
through a service outage or security challenge.

For HTTP 429, wait before trying again; the app displays a safe numeric
`Retry-After` value when available. If Openverse returns HTTP 403, you can continue
using Commons results or bring the failed search back from your browser.

1. Click **Open in browser** and complete any challenge on api.openverse.org.
2. Click inside the **Image List** page when the results appear. Press Ctrl+A,
   then Ctrl+C. IconEvolver recognizes the full Openverse page, including its
   response headings and plain-text footer, and also accepts raw JSON. Never copy browser credentials.
3. Click **Import from clipboard** in IconEvolver. Keep the same search settings.
   **Retry search** instead makes a new request from the desktop app, which can
   still be blocked.

Import reads clipboard text only when clicked. It accepts one Openverse image
response up to 2 MB and the requested page size (at most 20). Check that you
copied the right tab. IconEvolver checks the request shown on an Image List page
against the failed search. Raw JSON alone cannot confirm the query.
IconEvolver merges it with completed searches, applies the shared limit, and
rechecks original sources and licenses. Some Openverse thumbnails may still
be unavailable. The app never imports browser cookies.

Earlier tests showed that bearer authentication
also encountered the security challenge, so registering is not a proven cure.
Optional registered access is for higher usage limits; M3 does not implement
credential storage or automatic token refresh. Do not share a developer secret
with desktop users or bundle it in the executable. No token setup is required
for the normal installation path.

## Run the M3 advisor (PowerShell)

```powershell
$env:PYTHONPATH = 'src'
.venv/Scripts/python.exe -m iconevolver.clients.windows
```

Use the environment setup below if `.venv` does not exist. The UI uses standard
Tk/ttk plus the already pinned Pillow dependency; no additional package is needed.
Search explicitly makes free Openverse/Commons metadata requests. It does not
contact a model. The default **All sources** search checks Commons direct and
Openverse. Choose 10, 20 (default), 50 or 100 results. Rows appear as their
source checks finish. **Load 20 more** and **Load 50 more** continue the same
search without clearing your selection or per-image acceptance. Changing the
query, source, limit or license filter requires a new search.

Totals count evaluated rows. When available, a single Openverse search also
shows the catalog count before filtering. Filters, duplicates and source limits
can reduce how many new rows appear. Each click checks a bounded number of
pages. Keep loading while a source offers more results. Conflicting license
claims still require review.

1. Enter a keyword and select **Find & modify**. Source checks run in a worker;
   preferences and the window remain responsive.
2. **Your intended use** defaults to **Commercial / public software** in the Windows app,
   including for publicly distributed freeware. Choose **Private use** for a personal shortcut.
   Changes to use or **License preference** recheck loaded records
   without refetching. **Advanced** optionally records your software license
   with exports. It does not filter images or check compatibility.
   **All images found** exposes excluded records and explanations.
3. Select a row to inspect reason codes, obligations, attribution, exact licenses,
   source identity/revision, timestamps, hashes and the captured metadata snapshot.
   **Source** in the right-hand pane opens its Commons or Openverse
   page in your browser for any license status, including blocked/review results.
   Choose **All images found** to see excluded images.
4. For a policy-eligible record, **Verified preview** refreshes source metadata,
   downloads only the approved original PNG/JPEG under the existing byte/pixel limits,
   verifies its source hash and decodes it safely. The preview and row thumbnail are
   reduced locally. Index thumbnail URLs are never fetched. Failed previews stay explicit.

Select **All images found** to include blocked and review-required rows.
Selecting any row automatically requests a small view-only thumbnail from a fixed Commons or
Openverse endpoint. Only single-frame PNG/JPEG thumbnails up to 2 MB and 2 million
pixels can be displayed. If original verification fails, the same view-only fallback
is available. If the source cannot supply a thumbnail, try **Source**.
After 15 minutes the Windows advisor automatically refreshes records whose only issue is
the age of the evidence. It checks the selected file first, then the others one at a time.
**Refreshing license verification** keeps previews available while editing and saving
wait for the same file, revision and rights evidence to pass again. The refresh requests
only source metadata. It does not repeat the catalog search or call an AI provider.
If the source changes or cannot be reached, the image stays under review. The selected
row remains visible in **All images found**. Use **Find & modify** to retry after a failure.
Cached previews remain visible when preferences change. Thumbnails never authorize
editing or saving and are never sent to a model. Eligibility is rechecked periodically
and before verified original previews. This UI never authorizes editing through a stored approval flag;
the core editor guard remains separate. Source links are reconstructed on the fixed
Commons host or the fixed Openverse host with a validated image identifier.
There are no live AI, editing or export controls in M3.

Counts cover only evaluated records, not the remote catalog. Empty searches,
filtered-out results and request failures have distinct messages; starting a new
search clears previous results. Verification is sequential and can take time on a
slow network (each request is bounded; OS DNS timing remains OS-controlled).

Evidence: [M3 UI screenshots and acceptance record](docs/screenshots/m3-advisor/README.md).

### Offline validation

```powershell
# Install optional AI dependencies to run the complete M4/M5 suite.
uv sync --locked --inexact --extra ai --group dev
# Default headless suite; actual Tk widget checks are opt-in.
.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider

# With a working desktop Tk runtime: include actual widget checks.
$env:ICONPRESS_TEST_TK = '1'
.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider
```

The full suite uses only synthetic metadata/rasters and mocked HTTP. On this
development host the sandbox could not load the installed Tcl scripts; launching
from a normal user PowerShell worked. Existing pytest temp/cache ACLs were avoided
with disabled cache and a fresh `--basetemp=<new temporary directory>`. No ACL changes
or runtime reinstalls were made. This is not clean-machine/package verification.

## Run M1 on Windows (PowerShell)

Requires Python 3.12+ and uv. From the repository root:

```powershell
uv sync --locked --inexact --group dev
uv run --no-sync pytest -q
$env:PYTHONPATH = 'src'
uv run --no-sync python -m iconevolver 'blue square' --limit 10 --live
```

`--live` explicitly enables a free Openverse metadata request: at most 20 records and a 2 MB response limit. No API key is needed. Redirects and non-search endpoints are refused. Errors go to stderr with exit code 1; empty searches return an explanatory message. Tests use only synthetic metadata, generated raster images and mocked HTTP. Runtime uses Python's standard library and Pillow 13.0.0; all dependencies are locked in `uv.lock`. `--inexact` preserves unrelated packages in existing environments.

JSON includes original and normalized license claims, source identity when recognized, attribution, dimensions, restrictions and warnings. Missing values stay null; unsupported versions remain unchanged. Duplicate recognized source files with matching license claims collapse; conflicting claims remain visible with warnings. Unknown source identities remain separate. Discovery identity is a claim, not source corroboration or authorization. Metadata URLs are never downloaded or rendered by M1.

Actual live evidence: [docs/m1-live-search.json](docs/m1-live-search.json), separate from synthetic test fixtures. API reference: [Openverse documentation](https://docs.openverse.org/api/reference/).

## M2: corroborate and classify

```powershell
$env:PYTHONPATH = 'src'
uv run --no-sync python -m iconevolver 'red panda' --source wikimedia --limit 5 --live --verify --accept-credit --accept-share-alike --use commercial --software-license MIT
```

`--verify` makes at most one Commons metadata request per returned record, sequentially, and prints evidence, policy version, counts, status, reasons, explanations and obligations. The CLI does not download images or call models. Without `--verify`, records remain unverified. To see rejected notice preferences, omit `--accept-credit` or `--accept-share-alike`; `--use brand` always prevents editing. Private use applies the same conservative rules. `--software-license` is context only; it does not clear EULA, DRM or trademark issues or relicense artwork.

Supported conditional licenses are CC0 1.0, CC BY 4.0 and CC BY-SA 4.0. Public Domain Mark requires review; unsupported licenses/versions are blocked. Missing/ambiguous licenses, creator conflicts, restrictions, source errors and mismatched or replaced files cannot authorize editing. Commons title links and exact numeric `curid` links are supported. Metadata snapshots retain relevant attribution and licensing fields with SHA-256, page ID, description revision, upload timestamp and file SHA-1. HTML metadata stays inert text. A snapshot corroborates source assertions, not ownership.

Policy comes from `policy/license_rules.v0.3.0.json`. Missing, malformed, duplicate-key or unsupported policy disables approval. The schema validator accepts only the documented v0.3.0 semantics; policy expansion requires a reviewed new version. Evidence expires after 15 minutes; changing preferences re-evaluates retained evidence without refetching. AI screening is explicitly **not screened**.

`GuardedEditor` ignores caller approval flags: it evaluates policy, refreshes exact source evidence, downloads only eligible original PNG/JPEG bytes, verifies their source SHA-1, type, dimensions, single-frame format and decode integrity, then refreshes source evidence and checks policy again before invoking an injected editor. It returns source SHA-256 alongside the result and decision. M5's connected editing service builds on this boundary and rechecks policy/source identity during export.

Network requests use fixed HTTPS hosts, public DNS address validation, a pinned connection with certificate/hostname verification, no ambient proxies, and no redirects. Only the Commons API's exact known original-file tracking parameters may be discarded when matching media identity. Other URL parameters fail closed. Requests use 15-second socket timeouts and a 15-second body deadline; system DNS lookup duration is OS-controlled. Metadata is capped at 2 MB; original rasters at 10 MB and 16 million pixels. SVG, HTML, animation, thumbnails as originals, bad content types, private IPs and malformed images are refused.

Evidence: [live corroboration and preference examples](docs/m2-live-corroboration.json), [dependency license/advisory review](docs/m2-dependency-review.json). Live data is historical evidence, not an offline fixture or permanent eligibility guarantee. PyPI advisory metadata led to upgrading pytest from 8.3.5 to 9.2.0; all seven locked third-party packages reported no current advisories at the recorded check. This is not a comprehensive dependency audit. The project's proposed code license has not been finalized.

Official implementation references: [Commons imageinfo](https://www.mediawiki.org/wiki/API:Imageinfo), [CommonsMetadata](https://www.mediawiki.org/wiki/Extension:CommonsMetadata), [Pillow image validation](https://pillow.readthedocs.io/en/stable/reference/Image.html).

## Start here
1. Initialize Git if needed; commit this starter as a baseline. Configure your own remote later; do not publish secrets or unreviewed assets.
2. Open the same checkout in your coding harness. Paste `docs/START_PROMPT.md` as the first task. Check that it actually reads `docs/AGENT_GUIDE.md` and `docs/STATUS.md`.
3. Complete one milestone at a time. Commit reviewed changes and update the status + evidence log before switching agents.
4. Capture real screenshots, prompts, bugs, tests and demo observations as you work. Do not invent results.

## Canonical files
- `docs/DESIGN_BASELINE_v0.1.0.md`: dated design record, immutable after publication.
- `docs/PROJECT_SPEC.md`: functional requirements and testable acceptance criteria.
- `docs/ARCHITECTURE.md`: contracts, data flow and runtime provider portability.
- `docs/LICENSE_POLICY.md` and `policy/license_rules.v0.3.0.json`: conservative draft policy and machine-readable rules.
- `docs/MILESTONES.md`, `docs/STATUS.md`: execution plan and actual handoff state.
- `docs/AGENT_GUIDE.md`: shared agent instructions; `AGENTS.md`, `CLAUDE.md`, `.github/copilot-instructions.md` are thin entrypoints.
- `docs/VIBE_CODING_LOG.md`, `docs/SUBMISSION.md`: coursework evidence and submission checklist.
- `docs/SOURCES.md`: official references, verification tasks, and uncertainty.
- `.env.example`, `.gitignore`: safe configuration scaffolding; no real credentials.

No harness's chat history is required. Keep the repository as the source of truth. Development AI subscription access is separate from runtime API access and billing.

## itch.io sharing preview

New in 0.5.0 Community, open **Search Community Creations (itch.io) > Set up itch.io** for a guided walkthrough before spending generation credits. Existing creators can skip to Project. Account verification stays in your browser.

After Create from scratch, choose **Share on itch.io** to add a credited PNG to your CC0 asset pack or save a single ZIP. See [setup and collection management](docs/ITCH_SHARING.md).

Choose **Search  Community Creations  (itch.io)** and search for **dog playing poker** to find *Against All Odds*. [Community discovery and local listings](docs/ITCH_SHARING.md#discover-artwork-in-iconpress-community) use a bundled catalog and local metadata. Open the creator page to review the artwork and terms.

When Commons reports that full-text search is overloaded, IconEvolver tries the Commons filename index once for queries of at least two characters. The partial-results notice indicates narrower coverage. File verification and license checks still apply.
