# IconEvolver Trademark Advisor (Week 2)

## Initial prototype

The advisor retrieves US trademark filing and clearance guidance from a dedicated Pinecone index and asks the configured LangChain text provider for an answer supported by numbered source passages. It provides research guidance only. Determining whether a specific mark is available requires current trademark records and broader clearance research.

## Administrator-only Pinecone setup

1. Open https://app.pinecone.io/ and sign up or sign in.
2. Select the free Starter plan and the Default project (or a dedicated project if available on your plan). Check the plan on https://www.pinecone.io/pricing/ before provisioning.
3. Open **API Keys** for the selected project. Create a key named `iconevolver-trademark-dev` and keep it private.
4. From the repository root in a local PowerShell terminal, set the source import path and run the local setup window. Paste the key into the masked input, optionally select Windows Credential Manager persistence, and test the connection. The terminal prototype can read the saved key, a preconfigured environment variable, or prompt with masked input. No key file is created.

```powershell
$env:PYTHONPATH = 'src'
.venv\Scripts\python.exe -m iconevolver.trademark_cli setup
.venv\Scripts\python.exe -m iconevolver.trademark_cli check
```

If the index does not exist yet, after confirming Starter plan availability, run `create`, then `check` when provisioning is complete. Run `ingest` to load the curated pages. Pinecone embeds the text when uploaded; results may take a short time to become searchable.

```powershell
.venv\Scripts\python.exe -m iconevolver.trademark_cli create
.venv\Scripts\python.exe -m iconevolver.trademark_cli check
.venv\Scripts\python.exe -m iconevolver.trademark_cli ingest
```

After indexing and deploying the hosted gateway, launch the source desktop application and select **Trademark Advisor...** beside Test license by URL. **Find official guidance** retrieves passages through IconEvolver's HTTPS service without a desktop Pinecone credential. **Ask AI** uses the selected IconEvolver text provider after explicit confirmation. The development CLI remains available to administrators for direct corpus management and testing. Google, OpenAI and Anthropic are supported through the existing provider factory; it reuses Windows Credential Manager or an environment key where available. The question and retrieved public guidance go to the selected AI provider. Model charges may apply.

## Ingestion and evaluation

The initial manifest is eight fixed official USPTO URLs. The collector accepts HTML from exactly those URLs over HTTPS, extracts the main content, removes navigation/executable markup, splits text into 280-word chunks with 40-word overlap, and retains source URL, retrieval time and stable chunk ID. Pinecone's integrated embedding and lexical field are configured using the Documents API (2026-10). Semantic retrieval returns five passages. Numbered citations resolve to the retrieved sources; a missing or out-of-range citation fails validation. Citation validation alone does not establish faithfulness.

The Week 2 target is 15 questions, including ambiguous, unsupported and multi-source cases, with 90% claim faithfulness, 90% Hit@5 for answerable questions and response time under ten seconds. Live validation succeeded on all eight sources (46 chunks) and Pinecone confirmed 46 upserts. The 15-question live Google `gemini-4-hydrogen` evaluation produced 15 final cited answers after two recovered attempts, Hit@5 11/11 for answerable questions, 64/65 supported grouped claims (98.5%, coding-agent manual assessment), 13/15 full rubric passes and two correct unsupported-answer abstentions. Median final latency was 7.219 seconds and p95 12.422 seconds, missing the latency target. Failure evidence, settings changes, full answers and retrieval scores are retained in `output/week2-trademark-evaluation`; summary PDF is `output/pdf/IconEvolver-Week2-RAG-Evaluation.pdf`. The desktop also successfully displayed an additional live Google answer. Fetches are intentionally bounded and redirects refused; check source paths if a page moves. A consistent held-out evaluation, ambiguity improvements, refresh/replacement strategy and live trademark record searching are follow-up work.

References: [Pinecone quickstart](https://docs.pinecone.io/guides/get-started/quickstart), [Pinecone document chunks](https://docs.pinecone.io/guides/data/manage-document-chunks), [USPTO clearance guidance](https://www.uspto.gov/trademarks/search/comprehensive-clearance-search-similar-trademarks).

## Hosted retrieval boundary (Azure pilot)

The desktop uses a fixed server-side retrieval endpoint on the existing Azure Community VM. Users do not need a Pinecone account or project key. The separate AI provider key remains in the existing BYOK workflow. Direct Pinecone access is for administrator development and ingestion only.

The advisor displays the remaining shared daily retrieval allowance as a percentage and count, refreshed on opening, after retrieval, or with Refresh allowance. Health reports the allowance without spending a Pinecone search. The allowance resets at midnight UTC and represents the pilot gateway's own limit.

The **Open pre-filing checklist (PDF)** button opens the official two-page checklist in [the existing journey source documentation](journeys/source/USPTO-Pre-filing-Checklist_2026-12-18.pdf), included in the packaged `DOCUMENTATION/customer-journeys/source` folder. It works offline and uses no retrieval allowance or AI request. The document is authored and published by the USPTO. The bundled copy was retrieved December 18, 2026. **Live USPTO version** opens the [official online PDF](https://www.uspto.gov/sites/default/files/documents/TM-Prefiling-Checklist-flyer.pdf) in the browser.

```text
IconEvolver desktop -- HTTPS query --> Azure retrieval endpoint
                                         | server-only search credential
                                         v
                                      Pinecone
                              fixed index / namespace / top-k
```

The public `POST /api/trademark/v1/search` endpoint accepts only a JSON question of at most 2,000 characters, uses the server-configured index host and `uspto-guidance-v1` namespace, and returns at most five passages and allowlisted official source URLs. Requests are anonymous, with Nginx limits of six requests per minute per source IP (burst three) and a persisted SQLite budget of 1,000 attempts per UTC day across users and 50 per public network (IPv4 address or IPv6 /64). Failed upstream calls consume the daily budget. The separate loopback service receives the Pinecone credential through systemd `LoadCredential`. The Starter plan limits API key permissions to All, so the pilot uses the existing project credential; the public gateway only permits the fixed data-plane search operation. Administrator ingestion remains separate. The gateway has no question/body logging or key endpoint. Do not embed a shared APIM subscription secret in the desktop executable.

The existing Azure Community VM and Nginx HTTPS service host a separate Gunicorn/WSGI process bound to `127.0.0.1:8082`. No new public port or paid Azure resource is required. APIM and Key Vault remain potential enhancements when the pilot needs stronger centralized authentication, quotas and managed secret rotation. See the [administrator guide](COMMUNITY_ADMIN_GUIDE.md) for deployment, checks, and recovery.

References: [Microsoft APIM named values and Key Vault](https://learn.microsoft.com/en-us/azure/api-management/api-management-howto-properties), [APIM rate limit by key](https://learn.microsoft.com/en-us/azure/api-management/rate-limit-by-key-policy), [Pinecone roles and permissions release notes](https://docs.pinecone.io/release-notes/2026).

## Proposed trademark name research

Open Trademark Advisor and select **Research a name…**. Enter a proposed word or
phrase and its intended goods or services. Approve one optional BYOK text model
request using the existing LangChain provider. The model classifies inherent
distinctiveness using reviewed summaries of three official USPTO guidelines and
returns a cited explanation. Fanciful, arbitrary or suggestive classifications
trigger the second stage; other classifications and invalid responses pause for review.

The second stage checks public GitHub repository search, exact SourceForge project
identifiers, registry RDAP for `.com`, `.ai`, `.co`, `.gov`, and DNS nameserver
evidence for `.edu`. Compact and hyphenated variants are used. Each observation
includes its query, UTC time, status and source link. Unknown and incomplete
responses remain explicit. SourceForge provides a broader manual directory search;
EDUCAUSE provides a manual `.edu` registration lookup. The hosted wording
check covers federal records. Review phonetic variants and related goods
using the linked official USPTO search.
These are preliminary research leads; they cannot establish clearance, abandonment,
registration eligibility or domain availability. No Pinecone quota is consumed by
this independent name-research workflow. See the privacy notice before disclosing
an unpublished name.

## Interactive naming shortlist (M13)

**Save project** enables local autosave for the brief, themes, preferences, ideas, favorites and evidence. You can also opt in at the first approved check. Choosing No keeps the shortlist in memory. The default location is the app profile's `naming-projects` folder. **Open project** restores a file offline and resumes autosave. Use **Save as** to keep a separate copy. Deleting a researched name also removes its saved history from the active project.

**Last checked** shows the local date and outcome. Complete describes the checks performed, including a review that stops before public lookups. Partial means some evidence remains unresolved. Failed means the assessment was unavailable. Click one row to inspect timestamps, the original brief and previous attempts. When a refresh fails, previous evidence remains labeled and unranked. Changing the description marks earlier evidence and excludes it from the current ranking. Recheck only the names you decide to pay for. Confirm the exact batch, provider and model before a new request.

Guided mode starts with **Describe**. Enter what your app does. Choose **Start an AI round** to authorize up to two requests. Edit the draft, then choose **Generate names** to send the reviewed preferences and shortlist to the same model. Cancel the draft to end the round after the first request. You can also start with local suggestions or manual entry.

In **Shortlist**, check favorites and add ideas of your own. Repeat a round when you want more options. In **Research**, use the Check boxes to choose up to five names independently of favorites. Confirm the batch once. Follow progress in the title and status area as each name is assessed. Click a result to inspect evidence, or go back to your shortlist. **Show all controls** restores the single-page workflow below.


Select **Build naming shortlist…** in Trademark Advisor or the single-name research
window. Describe the application and optionally provide naming themes or metaphors.
**Suggest names (free, local)** uses the bundled Open English Wordnet 2026 dataset
to find synonyms, related concepts and short combinations. Repeating the operation
excludes existing suggestions. The underlying data is attributed in
`resources/wordnet/ATTRIBUTION.txt` and bundled unchanged. No key, network or hosted
Pinecone request is required for local suggestions. Sense selection and combinations
are approximate, so the user chooses which ideas are worth pursuing.

Enter just the app description and click **Suggest preferences with AI…** to draft guidance. Checked favorites are optional. The confirmed request shares the description, themes, existing preferences and checked names. Review the draft, edit it and click **Use these preferences**, or cancel to keep your current wording. Each request can incur charges.

Optional **Enrich with AI…** sends the description, themes, preferences and current
shortlist with favorite choices to the configured BYOK text provider after confirmation. The response must
contain bounded JSON suggestions, and duplicate names and several common tech-brand
clichés are filtered. Click any heading to sort. Check favorites to guide new additions. Entering Research preselects up to five favorites if the list fits. Change the Check boxes to review a different batch. In Show all controls, checked favorites take priority over highlighted rows. Clear favorites to use highlighted rows. Review the exact names in the confirmation before sending.

Add your own names, then explicitly select one to five rows using Ctrl/Shift-click
and choose **Check selected names…**. Assessments reuse the existing two-stage service
with one model call per candidate and public checks only after a favorable assessment.
Green text indicates a preliminary distinctiveness pass or a particular confirmed
no-hit observation. Amber indicates review, matches or unresolved evidence. The
rank column compares completed favorable assessments by observed match count, unknown
count and distinctiveness category; other candidates remain visible and unranked.
Click a single row for its rationale, dated source observations and official links.
The full federal trademark search still requires separate review. Ranking is a
practical research order without a prediction of registration or legal availability.

## Check a proposed name in 0.7.13

For a free check of a particular word or phrase, use the
[hosted wording search](https://enterpriseevolver-iconevolver-community.eastus.cloudapp.azure.com/trademark-check).
This sends the wording to IconEvolver on Azure. It requires no sign-in or AI call.

1. Open **Trademark Advisor**. Choose **Research a name** for one proposal or
   **Build naming shortlist** to compare up to five selected names at a time.
   **Suggest names for free** uses WordNet on your PC. Paid AI rounds are optional.
2. For a free search, choose **Check a trademark** at startup or on the main screen.
   Type a name and press Enter or click **Check USPTO (free)**. No description or AI key is needed. The combined check also sends the
   normalized wording to Azure after an AI assessment returns **Review**.
   Only a preliminary pass triggers repository and domain checks.
   You can review an earlier saved result without rerunning the check.
3. Select a row and read **USPTO exact wording**. Compare the file date, serial
   number, status and transaction date. Each newly checked record shows **LIVE**
   (pending or registered), **DEAD** (abandoned, cancelled or expired) or
   **Verify status** next to its code. These labels reflect the dated index.
   The search ignores spaces and punctuation, so different spellings can appear
   together. Fresh, complete DEAD-only results are gray and add zero to Matches.
   Click an underlined serial to open that record directly at
   [TSDR](https://tsdr.uspto.gov/). For example, an abandoned application is
   a historical match. It does not rule out other current uses of the name.
4. The index ignores spaces, punctuation and case. The app shows up to 15
   records per name. If data is overdue, unavailable or flagged for review,
   check current records manually. Use **Search USPTO trademarks** for similar
   sounds, alternative spellings, designs and related goods or services.
   The official search opens without sending your name in the URL.
5. Select one name for **Search app stores**. Choose Microsoft or Apple explicitly.
   Google Play opens a browser search. These extra checks are optional.

An AI pass rates distinctiveness. A matching record is a research lead.
An empty result cannot establish legal availability. The hosted lookup checks
the index automatically updated on Azure. See the [update and rollback guide](../deploy/community/USPTO_PILOT.md).

## From one name to a visual search (M13.1)

Open **Name my app & find a logo…** on the main window or use the Advisor shortlist.
Select one name, even an unchecked one, and choose **Pick a visual treatment…**.
Local rules look for familiar words in the name, then naming themes, then the
description. Three general ideas cover unmatched topics. Choose a subject and
optional style or enter your own keywords. **Use these keywords** fills the main
image field. **Find & modify** runs the reviewed search. **Return to shortlist…**
restores the session and its evidence without repeating checks.

## Future visual brand research (M14)

The USPTO now offers a signed-in [image similarity search](https://www.uspto.gov/subscription-center/2026/image-searching-powerful-tool-finding-similar-trademarks)
and [design codes](https://www.uspto.gov/trademarks/search/federal-trademark-searching).
Investigate a guided handoff to these official tools for a user-selected brand asset.
For marketplace evidence, evaluate user-directed [Google Lens](https://support.google.com/websearch/answer/1325808)
or optional authenticated [Cloud Vision Web Detection](https://docs.cloud.google.com/vision/docs/detecting-web).
Record exact/partial/similar matches and source links; distinguish trademark similarity,
copyright provenance, and permission to use a recognizable person's likeness. Avoid
identity inference from faces and require explicit consent before sending artwork to a
third party. Image similarity results are leads for review.
