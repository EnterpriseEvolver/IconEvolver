# IconEvolver privacy notice — version 0.7.14

The plain-text notice for the 0.7.14 portable release is
[resources/privacy/PRIVACY.txt](../resources/privacy/PRIVACY.txt).
The prose below describes the desktop and hosted data flows, including the new
optional trademark name research workflow.

Updated for version 0.7.14. Publisher display name:
EnterpriseEvolver.ai.

## Local images and settings

The Windows app stores images you save, thumbnails, editing settings, provenance,
image lists and license-review notes on your PC. Drafts and review notes are not
encrypted by the app. New installations use the IconEvolver application-data
directory; existing installations may retain the original IconPress directory.
Exports are saved to the location you choose. Exported provenance can contain your
prompts, image history and source information; review it before sharing.

API keys can be entered for a session, provided through your own environment
settings, or saved explicitly in Windows Credential Manager. Saved legacy keys
remain readable. Keys are used to authenticate requests to the selected provider;
they are not included in artwork exports or sent to the Community publisher.

## Search and optional AI requests

Image discovery sends search terms and related requests to services such as
Openverse and Wikimedia Commons. These services receive normal network information,
including the connecting IP address. Source media is downloaded when needed for
the workflow you select.

Trademark Advisor sends your question to the IconEvolver-hosted Azure gateway,
which forwards it to Pinecone to search public USPTO guidance. The gateway does
not store question text and counts searches across the service and per public network (one IPv4 address or IPv6 /64). People sharing a connection share its allowance. The quota database holds a daily keyed digest of the network and counts. It discards the previous network entries and key on the first quota check of the new UTC day. Hosting and
retrieval providers process normal connection and service data. Avoid private
details in questions. Optional AI answers also send your question and retrieved
passages to your selected BYOK AI provider.

The optional Trademark Advisor name research sends your proposed name, intended
goods or services and public USPTO guidance to your chosen BYOK text AI provider.
After an approved assessment, including Review, or when you choose **Check USPTO**
or press Enter in the name field, the normalized name goes to
IconEvolver's Azure VM for a federal exact-wording search. This check excludes your
description and AI key. The search endpoint disables access logging. Only a
preliminary pass in the combined workflow sends name variants to
GitHub, SourceForge, domain registries and Google Public DNS. These services receive
ordinary connection information and handle requests under their own policies.
Name research does not use the hosted Pinecone allowance. Avoid confidential proposed names unless you intend these services to receive them.

Search app stores opens a local review window. Each store button sends only the
displayed name as the search term to the chosen store. Apple searches US software
listings, Microsoft uses Windows Package Manager and Google Play opens in your
browser. Store policies apply to requests, including normal connection details and
any signed-in browser activity. Store listings stay out of shortlist history.

The naming shortlist uses a bundled Open English WordNet database for local
suggestions. New shortlists stay in memory unless you opt in. Save project, accepting local autosave or opening a saved project enables automatic updates to a readable JSON file. It contains the brief, themes, preferences, ideas, favorites, assessment history, public evidence, links and dates. The default folder is naming-projects in the local app profile. Choose a private folder and delete the file there to remove it. Opening a project works offline. A recheck requires confirmation and may incur charges. Suggest preferences with AI sends your description, themes, current preferences and checked favorites to your chosen text provider after confirmation. You can edit or discard the draft. Each AI request may incur charges. In guided mode you can approve up to two requests together for one round. The first drafts preferences. Choosing Generate names sends the reviewed draft and shortlist for the second request. Each new round and research batch asks again. Optional AI enrichment sends those fields and the
existing shortlist and favorite choices to your selected text AI provider after confirmation. Selected
candidate checks follow the name-research data flow above, after separate consent.
AI enrichment and candidate assessments may incur provider charges.

Visual suggestions run locally. The picker fills the image field with editable keywords and an optional style. A catalog search sends the reviewed search terms. The picker never appends your product brief or proposed name.

When you choose an AI operation, the app sends the relevant description, license
excerpt or image-editing instructions to your selected provider. An image-editing
request also sends its source image. Text-only generation sends the prompt. The
provider receives your API credentials and normal connection information and
handles that data under its own terms and privacy policy. A provider may charge
for the request. Local editing, collage composition and local export do not require
an AI upload. Do not send sensitive information or images unless you intend the
selected service to receive them.

The app does not enable publisher advertising or analytics tracking. Visiting
external links or enabling your own development/tracing configuration can involve
additional services outside this default workflow.

## Optional Community publishing

Community browsing is optional. It fetches public catalog metadata from GitHub and
checks freshness with the Community publisher. Opening a creator page connects
your browser to itch.io.

Signing into the publisher uses itch.io OAuth. The publisher receives your itch.io
account identity and authorized project/upload information to verify submissions
and enforce ownership and moderation. OAuth credentials and sign-in state are
held in server memory, not placed in the public catalog. The sign-in cookie is
Secure, HttpOnly and SameSite=Lax, with a maximum configured lifetime of seven
days; restarting the publisher clears its in-memory sessions.

Posting is an explicit action. The artwork download, title, public creator label,
project URL, keywords, image hash and source/provenance details become public on
itch.io and/or the GitHub catalog. Community export omits private generation
prompts and API keys. Review the public ZIP and listing before posting. The
publisher retains account IDs, listing ownership, state and moderation audit
records in private server storage, including records needed after a listing is
hidden or withdrawn. Hosting providers also process operational connection data.

The Azure pilot saves an encrypted daily copy of the Community database,
including ownership and moderation records, in separate Azure storage.
Cloud copies are scheduled for deletion after 30 days. Restricted recovery
copies may last longer. Operational alerts use storage write events.
The archive excludes OAuth sessions, API keys and private AI prompts.

## Choices, retention and removal

You can avoid AI operations, keep Community browsing disabled and refrain from
uploading or posting artwork. Delete saved images through My Images; remove other
local exports and review files from their saved locations. Close the app before
removing an application-data directory. Windows, backup software and services you
choose may retain additional copies. Forgetting a saved key in the app removes
both current and legacy Windows vault entries; environment-provided keys must be
removed from your own environment separately.

Contributors can withdraw their own Community listings. Manage hosted downloads
through itch.io. Withdrawal does not recall copies already downloaded, erase
GitHub history or revoke a previously granted CC0 dedication. Private operational,
ownership and moderation records are retained until removed by the operator;
there is currently no automatic purge schedule. Backups can retain earlier copies.

For support or to request a private contact channel, use
https://github.com/EnterpriseEvolver/IconEvolver/issues. Issues are public: do not
post keys, passwords, private images or sensitive account details. The app's
publisher cannot control the retention practices of services you separately use.

## Release verification

The 0.7.3 signed portable release includes the local notice, accessible through
Privacy in the app. The submitted Store notice was reopened and compared with
the bundled text. Store certification is pending.
