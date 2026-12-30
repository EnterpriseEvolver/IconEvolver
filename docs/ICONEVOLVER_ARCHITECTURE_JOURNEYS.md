# Understand the IconEvolver Architecture

**Version 0.7.12 + M13.1 | Technical guide**

IconEvolver combines a local Windows desktop application with public image sources, optional AI providers, and two small hosted Azure services. This guide follows the user's actions from the interface through the services, technologies, data transfers and cost controls involved.

The [logical system diagram](diagrams/IconEvolver-logical-architecture.pdf) shows the physical and logical boundaries. The [technology inventory](ICONEVOLVER_TECHNOLOGY_STACK.md) provides a reference for the individual frameworks and tools. The [illustrated architecture guide (PDF)](../output/pdf/06-understand-iconevolver-architecture.pdf) begins with the system diagram and includes a technology flow diagram for each journey below.

## 1. Describe an app, shortlist names and find a visual theme

A developer wants to help people turn reusable images into icons. In **Trademark Advisor > Build naming shortlist**, they enter the task, add **leap** as a theme and try **LeapFrame** as a working name. They select **LeapFrame**, choose **Pick a visual treatment** and try **Motion**. **Use these keywords** fills **Describe your image** with **jumping frog**. They can edit the words or return to the shortlist before searching.

| User action | What happens behind the scenes | Cost and data exposure |
|---|---|---|
| **Suggest names (free, local)** | Python verifies the bundled Open English Wordnet 2026 archive. It looks up related words, combines concepts and excludes existing candidates. Users can add their own ideas. | Offline. Save project enables local JSON autosave. |
| **Start an AI round** | The model drafts preferences from the brief and any favorites. Review and choose Generate names to send the revised draft and list. | One approval for up to two requests per round. |
| **Enrich with AI** if desired | After confirmation, the configured text model receives the description, themes, preferences and displayed names and favorite choices. The app validates suggestions and filters duplicates and common clichés. | One optional provider request per enrichment. |
| **Check selected names** | Select one to five rows. After confirmation, each name is assessed for the described goods using reviewed USPTO guidance. Only favorable assessments start public lookups. | Up to one AI request per selected candidate. Open project restores dated evidence offline. |
| Inspect an individual result | The desktop compares public matches and evidence gaps. GitHub and SourceForge cover software. Registry lookups cover .com, .ai, .co and .gov. Google Public DNS supplies .edu delegation evidence. | Public queries expose name variants. Unknowns and manual checks remain visible. |
| **Pick a visual treatment** | Python matches the chosen name, themes or brief to three local ideas. The user can edit the subject and select a style. | Offline. No name check is required. |
| **Find & modify** | The user reviews the image keywords and starts discovery. Openverse and Commons return candidates. The policy engine checks the intended use, license and source evidence independently. | Public keyword search requires no AI key. |

**How to read the results.** Green indicates a preliminary pass or a specific search with no hit. Look at matches and unknowns before relying on a rank. Follow the official federal search link to research related marks. Image reuse and brand rights require separate review.

## 2. Configure AI access (Bring Your Own Key)

The optional AI functions use the account and API key of the user. Standard image search, local image editing, and trademark guidance retrieval work without a user-supplied AI key.

| User action | What happens behind the scenes | Cost and data exposure |
|---|---|---|
| Click **AI settings** or **Set up key** | Tkinter displays provider and model choices for Google Gemini, OpenAI and Anthropic. Provider setup links open in the user's browser. Separate model choices are maintained for text reasoning and image operations. | Opening settings or the provider websites does not invoke an AI model. |
| Enter a key | Python validates the key and model configuration. The credential store keeps the key in the current desktop process, or retrieves an existing environment or vault key. Model integrations are initialized lazily. | Applying settings makes no model call. |
| Select **Save in Windows Credential Manager** | Python `keyring` uses the Windows vault backend (`WinVaultKeyring`) to persist the user's provider credential in the operating system's credential store. | The key stays in the local Windows profile and is supplied only to the selected provider when needed. |
| Click **Google spend & cap** or **Prepaid balance** | The Windows app opens Google's account management pages in the browser. | The provider controls billing and usage limits. View the current billing balance and cap on those provider pages. |

This architecture lets the same desktop application use a customer's chosen provider account without requiring a central pool of AI credentials. Pydantic is installed indirectly through provider SDKs; IconEvolver's domain contracts use Python dataclasses and explicit validation.

## 3. Find existing images with keyword search

| User action | What happens behind the scenes | Cost and data exposure |
|---|---|---|
| Enter a description, choose an intended use and license preference, then click **Find & modify** | Python validates the query and limit. `search_plan` can recognize visual style words and configured synonyms locally. `AdvisorService` calls public image search APIs over controlled HTTPS. **All sources** searches Wikimedia Commons directly and the broader Openverse index; the source selector also supports individual paths. | Only ordinary search queries and applicable search parameters go to the catalog services. No generative AI call or provider key is required. |
| Review the search results | Openverse supplies candidate records and associated metadata; the MediaWiki API supplies direct Commons records and file-level corroboration. Python normalizes identifiers, merges duplicates, ranks variants and obtains fresh source evidence. | Catalog calls are free to the user, subject to service quotas and availability. |
| Select **All licenses**, an attribution preference or intended use | The selected license preference can narrow catalog requests where supported and changes the policy evaluation. The local deterministic engine compares exact license versions, source evidence and user-selected use. | Changing result display filters or re-evaluating retrieved records does not require AI. A new keyword search makes ordinary catalog requests. |
| Choose **All images found**, **Policy eligible**, **Review required**, or **Blocked** | Tkinter filters the evaluated records already in memory. Decision and obligation text show why an image qualifies or is restricted. | Local computation; no fresh catalog search. |
| Click **Load more** | The advisor follows saved catalog continuation state, retrieves additional pages, deduplicates and evaluates additional candidates with the same search scope. | More public catalog requests; no repeated AI interpretation. |
| Open a preview or **Source** link | Pillow decodes bounded raster thumbnails. The app can show view-only previews for review/blocked images. Eligible media is verified against its approved source; the Source button opens the original page in a browser. | Public metadata/media requests may be needed. Viewing an image does not authorize editing or distribution. |

**Why source corroboration matters:** an image catalog is useful for discovering candidates, but source metadata may be incomplete or contradictory. IconEvolver checks the original Commons file record, exact license and revision before treating a result as eligible. It can downgrade a decision when evidence changes or expires. The policy engine, source guard and SHA-1/SHA-256 integrity checks enforce these constraints programmatically.

**Recovery:** if Openverse rejects a request, the user can search Commons directly or open the Openverse results in a browser and manually import the catalog response. Copied results are evaluated as untrusted metadata, with independent source checks. This workflow uses no automated CAPTCHA bypass and no browser authentication material.

## 4. Search with AI: turn natural language into catalog queries

This flow separates understanding a description from retrieving images. The selected text model interprets the description once for the request; Python and the image catalogs then perform the search work.

| Step | Technology and responsibility | Cost and control |
|---|---|---|
| 1. Enter a natural-language description and click **Search with AI** | Tkinter passes the description to `IntentService`. The credential adapter loads the selected provider's key. LangChain uses a `ChatPromptTemplate` and structured function-calling to request search terms, visual style, up to two alternate subjects, intended use and a possible future editing prompt. | One user-triggered text interpretation operation may incur a provider fee. Only the description is sent to the model. |
| 2. Validate and replace the search text | Python checks the structured response against the expected fields and bounded values. The main search box receives the suggested keywords. Local search planning can further normalize the subject and aliases. The original description remains available through **Restore description**. | Local validation. The suggested use or future edit prompt does not change the user's licensing preferences or consent. |
| 3. Review or continue | If **Review keywords first** is selected, the button reads **Suggest keywords**. IconEvolver stops after suggesting terms; the user can revise the terms and click **Find & modify**. Otherwise, the application starts the ordinary search automatically. | The same normal search pipeline makes public catalog requests without invoking the text model again. |
| 4. Browse results, change filters or load more | `AdvisorService`, public HTTPS APIs, deterministic policy evaluation and Pillow handle the results. Variants can be issued when appropriate for the selected source/scope. | Pagination and result filtering do not generate additional text-model charges. A new **Search with AI** action is a new interpretation request. |

For example, the phrase **“I am looking for a cartoon printing press that makes pictures”** might produce `printing press` as a subject, `cartoon` as a style and `letterpress` or `Gutenberg press` as alternate terms. This illustrates the expected structured response; the live model's actual output can vary. The search can find suitable photographs or drawings through Wikimedia and Openverse, after which a user can explicitly choose to stylize an eligible source. This approach contains AI usage even when a search evaluates many images.

**Framework detail:** LangChain provider adapters select Google, OpenAI or Anthropic through a common reasoning interface. Python JSON Schema and dataclass validation limit the returned structure. Model retries are disabled by the common text-adapter configuration. LangSmith tracing is explicitly disabled for the interpretation operation. The subsequent search and the decision to enable editing are owned by Python services.

## 5. Verify and interpret licensing terms

| User action | What happens behind the scenes | Cost and control |
|---|---|---|
| Click **Verify license** on an uncertain result | The source verifier re-reads the exact Commons record and rights metadata over HTTPS. The policy engine compares the fresh evidence with the intended use and license rules. | Public source requests only. |
| Accept supported attribution or ShareAlike obligations for a specific image | The user explicitly accepts the terms; deterministic rules re-evaluate that image. The export records the obligations. | No AI request is required for ordinary known terms. |
| Click **AI review…** and approve the request | The source evidence is rechecked. LangChain sends the public Commons page text, rights metadata and intended use to the BYOK text model, expecting a structured advisory assessment. An exact supported grant may be recognized and checked programmatically; the model cannot unilaterally authorize an image. | Optional text-model charge. No image bytes are sent for this review. A saved assessment can be reused while the evidence remains valid; rerunning requires user choice. |
| Click **Test license by URL…** | The app resolves supported Commons file URLs or approved Creative Commons legal-code references, validates response bounds and restricts network hosts. Users can also paste public terms from another source for a standalone AI assessment. | Supported source retrieval uses public HTTPS. The optional text assessment requires confirmation. Standalone terms do not create an approved image record. |

The deterministic policy is a core architectural boundary. Evidence, exact licenses, intent and accepted obligations determine eligibility, and the same rules are consulted before editing and exporting. This is decision support; legal ownership and trademark clearance require separate investigation.

## 6. Modify an eligible existing image and save it

| User action | What happens behind the scenes | Cost and control |
|---|---|---|
| Click **Edit & export…** | The source guard rechecks the identified file and policy, prepares the authorized source bytes, and verifies media identity. Pillow renders the original in the left pane. | Public source requests and local rendering. |
| Select **Local** and click **Apply style (free)** | Pillow crops/scales the verified raster, applies the selected shape or style and produces a local 1024-pixel icon. No remote model is invoked. | Local processing only. Source verification may use public HTTPS. |
| Select **Google** or **OpenAI**, enter instructions and click the paid Edit button | The editing service confirms current source eligibility and obtains the selected provider's BYOK credential. LangChain `RunnableLambda` executes one controlled native image-adapter operation. Google uses `google-genai`; OpenAI uses its Images API over HTTPX. The adapter sends the approved source image and prompt. | A deliberate paid image operation. No model fallback to another provider. No chargeable generation loop runs merely because an image is previewed or exported. |
| Inspect **Verified original** and **Edited result** | Pillow validates/decodes the returned raster. The service records requested/reported model, source and result hashes, and verification context. A result whose policy or source context changed is rejected for export. | Local processing plus source re-verification. Provider failures appear in masked error details. |
| Click **Save all…** or **Save original + ICO + Teams…** | Python and Pillow produce the image, Windows multi-resolution ICO, Teams PNG, applicable source/license notices, and JSON provenance. SHA-256 hashes record the exported files. Source authorization is rechecked. | Export is an ordinary local operation; no new paid generation request. |
| Click **Teams options…** | Local preview/configuration applies the chosen placement to the Teams background output. | No provider charge. |

The user sees before/after images and decides when a generation is satisfactory. Text reasoning providers do not automatically become image editors; only the configured image-capable adapters are offered here.

## 7. Create an original image from scratch

| User action | What happens behind the scenes | Cost and data exposure |
|---|---|---|
| Enter a text description and click **Create from scratch…** | The app opens the image editor in text-only mode. Tkinter shows the prompt and selected image provider/model for review. | No image generation on opening the editor. |
| Click **Generate with Google/OpenAI (paid)** | The authorized LangChain runnable calls the selected image adapter with the text prompt and no source image. The returned PNG/JPEG is validated, displayed and associated with its provider/model and hashes. | The actual image generation may incur a provider charge; the user supplies the API key. |
| Save the result to disk or **My Images** | Pillow output conversion and SQLite library storage run locally. The export includes the available generation provenance. | No second paid generation call. |

Generated work is marked as text-only creation, with its own provenance. The user reviews the provider terms, artwork and applicable third-party rights before sharing or adopting it as a brand.

## 8. Import a personal photograph, edit privately and reuse it

This journey is useful for family photos or images that the user has permission to edit. It uses a separate private-image workflow with its own explicit permission record.

| User action | What happens behind the scenes | Cost and data exposure |
|---|---|---|
| Choose **Import… > Image file…** | Tkinter opens the Windows file picker. Pillow validates and renders the local image. Version 0.7.6 supports the primary photograph in a bounded multi-picture JPEG/MPO file and applies EXIF orientation. | Local file read. No catalog or AI request. |
| Enter the owner, confirm permission and click **Apply changes** | Python records the permission inputs and the chosen edits. Pillow crops, adjusts, rotates and produces the right-hand preview locally. It retains the original source hash and does not write back to the original file. | Local edit; no charge. |
| Click **AI edit… > Review upload…**, then explicitly consent | The app requests one optional paid Google or OpenAI edit. It sends the edited preview and prompt, with hidden transparent pixels cleaned and unnecessary source metadata excluded. The provider result opens separately as a private image for further review. | One explicitly approved image API operation. No upload occurs on import or local apply. |
| Click **Save draft**, **Update draft**, or **Save internal copy…** | SQLite can maintain the draft, the image snapshot and settings. The local export uses Pillow and JSON/SHA-256 provenance, including the private-use record. | Local storage/export. Private drafts are excluded from the public Community sharing flow. |

## 9. Manage artwork and create a collage or card

| User action | What happens behind the scenes | Cost and control |
|---|---|---|
| Click **Save to My Images…** | SQLite stores the selected artwork or draft, associated metadata and image bytes. Later access verifies saved records and their expected hashes. | Local persistence. No new model generation. |
| Open **My images**, select an item and choose **Edit** or **Resume editing** | Tkinter loads the corresponding editor. The service distinguishes private drafts, verified-source artwork and text-only creations. Verified-source revisions recheck the applicable source and policy. A revision uses the selected saved image as the next edit input. | Loading locally is free. Choosing a paid AI revision is a separate provider request. |
| Create a named image list, add images and reorder them | Python and SQLite persist the ordered collection. | Local operation. |
| Choose **Create collage**, select card/layout/print dimensions, confirm permission and preview | The Pillow compositor arranges the saved raster images in list order on the chosen page or artwork surface. The preview renders locally. | No AI request. |
| Click **Export PNG + JPEG…** | Pillow writes printable output and the local export retains applicable metadata/permission information. | Local processing; printing or third-party production services are the user's choice. |

## 10. Prepare a brand asset and trademark filing materials

| User action | What happens behind the scenes | Cost and control |
|---|---|---|
| Create or edit artwork suitable for a brand | The same eligible-source, local transformation or explicit paid image workflow produces the artwork. | Any selected image API operation may incur its normal fee. |
| Click **Save as Brand Asset…** and enter the owner and brand name | Tkinter opens the brand dialog. The **Check source terms** button invokes deterministic source and policy checking. For a sourced brand export the service requires a currently corroborated Wikimedia Commons CC0 1.0 source. A text-only creation receives separate provider/rights review guidance. | The source check uses public evidence; it is not an AI call or a trademark availability search. |
| Optionally check **I claim this mark. Add ™…** | The user makes the claim. Pillow applies the optional TM indication to the appropriate exported artwork, and the service writes the trademark notice. | Local formatting. The checkbox does not register the trademark or establish exclusive rights. |
| Choose a destination and export | Python, Pillow and the local library prepare the artwork, Windows icon, source notice and provenance, plus a separate JPG drawing and supporting official references in the trademark filing folder. A hash-based brand reservation prevents the same artwork from being shared to Community through this Windows profile. | Local export; filing with USPTO remains a separate action. |

The filing guidance workflow, described next, provides accessible filing guidance as a complementary feature. It is not an automated clearance or legal-decision service.

## 11. Use Trademark Advisor and understand retrieval-augmented generation

### How the knowledge base is built

1. An administrator starts from a curated set of official USPTO web pages covering trademark process, clearance, drawing/specimen requirements, fees and related guidance.
2. Python's `HTMLParser` extracts the substantive page content and removes navigation/executable markup. It splits the content into 280-word chunks with 40-word overlap and records a stable chunk ID, source URL and retrieval time.
3. The Pinecone Documents API ingests the document records and creates integrated semantic embeddings for search. The initial eight official pages produced 46 stored chunks. This corpus is prepared once and can be refreshed as the official guidance changes.
4. A dedicated Pinecone credential is stored server-side as a restricted systemd credential on Azure. Clients use a fixed hosted HTTPS endpoint, which limits deployment complexity and protects the shared credential.

### How it works during user interaction

| User action | What happens behind the scenes | Cost and data exposure |
|---|---|---|
| Open **Trademark Advisor…** | Tkinter displays question input, the hosted daily allowance and official checklist links. | Opening the bundled PDF is local; the live PDF link opens USPTO in the browser. |
| Click **Find official guidance** | Desktop HTTP transport sends the question to the Azure hostname. Nginx terminates HTTPS and routes to the dedicated Python/Gunicorn WSGI service. SQLite reserves one daily attempt; the service sends the question to Pinecone using the server-side key. Pinecone ranks semantic matches and returns up to five source passages. | The user needs no Pinecone key or paid AI account. This consumes one shared hosted retrieval attempt (1,000 per UTC day across the pilot, up to 50 per public network). |
| Read passages and source links | The client validates the returned response, permitted source URLs and passage count. Local formatting and numbered citations help readers review the original public guidance. | No generative model call. |
| Click **Ask AI (charges may apply)** and consent | The app first performs the same hosted retrieval. LangChain then sends the question and the retrieved public USPTO passages to the selected BYOK text provider, requesting a concise answer with numbered citations. Python checks that cited passage numbers exist; unsupported material may receive an abstention. | One hosted retrieval attempt and one optional text-model operation. The provider receives the question and retrieved text, not the Pinecone credential. |
| Click **Refresh allowance** | The client checks the gateway's health/allowance endpoint. SQLite reports the remaining daily count; the client presents the shared remaining percentage. | No additional Pinecone search or text-model call. |

**Why RAG is useful:** a free-form question such as “Do I need to submit a specimen when I file an intent-to-use application?” can retrieve the specific relevant official passages without manually navigating several government pages. The optional model synthesizes only those supplied passages and links the response to them. The user can inspect the supporting text and follow the official links. The system does not search the live register of all trademarks for an availability determination.

The hosted services run on an Azure Ubuntu VM, using Nginx, Gunicorn, systemd, SQLite and protected credentials. Pinecone is a managed vector service external to the VM. The free user-facing retrieval is a shared, metered hosted resource; the owner's Azure and Pinecone service costs are independent of the user's optional AI billing.

## 12. Discover Community creations and publish an eligible image

### Browse

| User action | What happens behind the scenes | Cost and control |
|---|---|---|
| Enable Community and click **Search Community Creations (itch.io)** | The app retrieves the public catalog from GitHub over HTTPS and checks its generation/freshness against the Azure publisher. Python filters/renders matching entries. | No AI model or itch.io sign-in required to browse the public catalog. |
| Open an artwork listing or source | The browser opens the published project and license/provenance information on itch.io/the Community portal. | Public browser/network traffic follows the normal website workflow. |

### Publish

| User action | What happens behind the scenes | Cost and control |
|---|---|---|
| Choose **Save to Community…** or **My Images > Copy to Community…** | The deterministic sharing rule checks for an eligible CC0 remix or declared text-only creation, a current source receipt when applicable, and absence of a local brand reservation. The user reviews the friendly title/keywords and confirms rights to dedicate the artwork under CC0. Python creates a ZIP with the image, public provenance, suggested keywords and SHA-256 metadata. | Local export and public source re-verification. No AI request for suggested keywords, which derive from available name/search/generation terms. |
| Upload the ZIP to the user's free public itch.io project | The desktop can open the browser and prepare listing fields. The user uploads the ZIP through itch.io. A separately supported **Share on itch.io…** workflow can invoke the installed Butler CLI with its own authentication. | This is an explicit public upload step. The user controls the itch.io project and any hosting terms. |
| Sign into the Azure Community portal with itch.io and post | OAuth authorization code flow with PKCE authenticates the creator. Nginx/Gunicorn route requests to the Python publisher, which verifies the user's project/upload, validates the uploaded ZIP, checks hashes and source provenance, and stores ownership, listing state and moderation history in private SQLite. | The authenticated server processes listing data; the confirmed CC0 content becomes public. The publisher manages OAuth session tokens in process memory. The public catalog contains listing metadata. |
| Make the listing discoverable to other desktops | A scoped GitHub App authenticates using its server-held RSA private key and an installation token. The publisher writes catalog metadata to the public GitHub repository. A systemd timer retries pending catalog synchronization; clients check freshness before displaying results. | Shared infrastructure expense for the operator; no generative-model call. The artwork itself remains on itch.io. |

The publisher and retrieval gateway share an Azure VM but use different services, local ports, users and credentials. HTTPS routes are exposed through Nginx; the Windows client has no server signing key or Pinecone credential.

## 13. Technologies that support every journey

| Technology or practice | How it supports the app |
|---|---|
| Python, Tkinter/ttk, ThreadPoolExecutor and threads | Common desktop UI, validated service calls, background I/O and main-thread UI updates. |
| Python dataclasses and JSON Schema | Explicit contracts for intent, source evidence, provider result, preferences and decisions. Pydantic supports the underlying AI SDKs indirectly. |
| HTTPS, SSL/TLS, bounded HTTP transport, allowlists | Network calls are scoped to recognized services and checked for response size, media type, redirects, identity and errors. |
| SQLite, JSON, SHA-1/SHA-256 and ZIP | Local persistence, private server state, image and policy provenance, export receipts, Community package integrity and release verification. |
| LangChain and provider adapters; LangSmith | Controlled text or image operations, provider abstraction and explicit tracing suppression in the applicable workflows. Python services handle search pagination and license authorization. LangGraph is absent from the application. |
| Azure VM, Ubuntu, Nginx, Certbot, Gunicorn, systemd | Shared HTTPS services, certificate renewal, isolation, request budgets, restricted server credentials and background catalog synchronization. |
| Azure CLI, Managed Run Command, Bash | Operator deployment and maintenance, with protected parameters for provisioning private server credentials. |
| Git, GitHub, uv, pyproject.toml and uv.lock | Version control, milestone planning and reproducible dependency/build configuration. GitHub also hosts the public Community catalog. |
| pytest, synthetic fixtures and mock adapters | Regression coverage of policy, image safety, data validation, provider calls, local export, RAG and desktop behavior. User-authorized actual provider tests provide separate live evidence. |
| PyInstaller, Windows SDK SignTool, Azure Artifact Signing | Bundles Python/Tcl/Tk and required dependencies, signs the Windows executable using the verified publisher identity and a Microsoft timestamp, and verifies the release. |
| MakeAppx, MSIX and Microsoft Partner Center | Packages the Windows desktop payload for Microsoft Store certification and distribution. GitHub Releases distributes the signed portable ZIP and checksum. |
| ReportLab and project Help resources | Generates the illustrated PDF customer journeys, architecture and technical documentation, which users can open in the associated viewer. |
| Codex, VS Code and repository agent instructions | Development collaboration, shared implementation guidelines, feature branches, milestone plans, verified source/evidence records and product-owner validation. These tools support development and are not required by a user running the released desktop. |

## Quick cost guide

| Action | User AI usage | Other infrastructure |
|---|---|---|
| Literal search, load more, filter, preview, verify source | None | Public image/metadata requests, subject to service limits |
| Search with AI / Suggest keywords | One explicit text interpretation operation | Subsequent ordinary catalog search |
| AI license review | Optional explicit text operation | Public source recheck |
| Local editing, local image import, collage, export, My Images | None | Local storage; source rechecks where applicable |
| Paid image editing or creation | One selected image operation per user action | Source rechecks for verified images |
| Local naming, manual additions and visual ideas | None | Bundled WordNet, session memory |
| Suggest preferences with AI | One confirmed text request | Brief, themes, current preferences and any checked names. Review the draft locally. |
| Enrich with AI | One confirmed text request | Selected provider sees the brief, preferences and shortlist and favorite choices |
| Check selected names | Up to five text assessments per batch | Public usage queries for candidates that proceed |
| Trademark Find official guidance | None | One shared Azure/Pinecone retrieval attempt |
| Trademark Ask AI | Optional text operation | One shared retrieval attempt |
| Refresh trademark allowance | None | Azure gateway health/allowance call |
| Community browse/share | None | Public catalog/portal requests, explicit itch.io upload and shared hosting |

Actual provider charges depend on model, account and provider pricing. The app requires deliberate user action for optional AI workflows, and the user controls the provider account's billing. The project does not impose a universal spending cap across Google, OpenAI or Anthropic.

## Implementation references

- [Local naming and comparison](../src/iconevolver/services/naming_shortlist.py), [visual ideas](../src/iconevolver/services/visual_treatments.py), [shortlist window](../src/iconevolver/clients/windows/naming_shortlist_window.py), [preliminary screening and usage evidence](../src/iconevolver/services/name_research.py)

- [Search UI and AI intent handoff](../src/iconevolver/clients/windows/app.py), [structured LangChain intent](../src/iconevolver/orchestration/intent.py), [local search planning](../src/iconevolver/services/search_plan.py), [catalog and policy service](../src/iconevolver/services/advisor.py)
- [Policy engine](../src/iconevolver/policy/engine.py), [source guard](../src/iconevolver/services/guard.py), [AI license review](../src/iconevolver/services/license_review.py), [license URL dialog](../src/iconevolver/clients/windows/license_url.py)
- [Editing service](../src/iconevolver/services/editing.py), [LangChain image operation](../src/iconevolver/orchestration/editing.py), [private image service](../src/iconevolver/services/internal_image.py), [library](../src/iconevolver/services/image_library.py), [collages](../src/iconevolver/services/collage.py), [brand dialog](../src/iconevolver/clients/windows/brand_window.py)
- [Credential store](../src/iconevolver/credentials/store.py), [provider factory](../src/iconevolver/providers/reasoning.py), [Google image adapter](../src/iconevolver/providers/google_image.py), [OpenAI image adapter](../src/iconevolver/providers/openai_image.py)
- [Trademark corpus](../src/iconevolver/services/trademark_corpus.py), [Pinecone adapter](../src/iconevolver/providers/pinecone_trademark.py), [Trademark Advisor](../src/iconevolver/services/trademark_advisor.py), [hosted gateway](../src/iconevolver/trademark_server.py), [RAG evaluation](TRADEMARK_ADVISOR_RAG.md)
- [Community catalog](COMMUNITY_CATALOG.md), [Azure administrator guide](COMMUNITY_ADMIN_GUIDE.md), [deployment files](../deploy/community), [packaging](PACKAGING.md), [illustrated Help guides](journeys/README.md), [release and evidence log](STATUS.md)
