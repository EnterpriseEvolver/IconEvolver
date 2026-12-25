# IconEvolver 0.7.11 + M13.1 | Technology stack and implementation

Technical reference. IconEvolver is a Windows desktop utility for discovering reusable images, checking source terms, editing and generating artwork, preparing brand assets, and researching United States trademark filing requirements. It uses a Python desktop client and a small Azure-hosted backend for shared services. The inventory below is based on the M13.1 working tree and locked dependencies.

## AI, retrieval and data engineering

| Technology | Where and how IconEvolver uses it |
|---|---|
| **Python 3.12** | Desktop application, domain models, deterministic licensing policy, adapters, image manipulation, ingestion, hosted APIs and build automation. |
| **LangChain Core** | `ChatPromptTemplate` and structured function-calling extract search terms from natural-language descriptions and assist license review. `RunnableLambda` invokes explicitly authorized image operations. `SystemMessage` and `HumanMessage` support cited trademark RAG answers. |
| **LangChain provider integrations** | `langchain-openai`, `langchain-anthropic` and `langchain-google-genai` select OpenAI, Claude or Gemini for text reasoning through a common interface. All use user-supplied keys (BYOK). |
| **Google Gemini / Google Gen AI SDK** | Gemini text reasoning and native `google-genai` multimodal APIs for image creation and image editing, including the Nano Banana model family. |
| **OpenAI API** | Optional text reasoning through the LangChain integration and image creation/editing through the direct HTTPS Images API adapter. |
| **Anthropic Claude API** | Optional text reasoning, search-intent extraction, license review and grounded trademark answers. |
| **Open English Wordnet 2026** | Python reads the bundled lexical database locally, verifies the archive hash, finds synonyms and related concepts, and combines them into name ideas without a model or key. [Attribution and license](../resources/wordnet/ATTRIBUTION.txt). |
| **Visual treatments** | [Local Python rules](../src/iconevolver/services/visual_treatments.py) match name, theme and description keywords to three concepts. Tkinter lets the user edit the subject and choose a style before starting a catalog search. |
| **Name comparison and public evidence** | An optional text model refines the shortlist. The desktop separately screens selected candidates, then queries GitHub, SourceForge, RDAP registries and Google Public DNS when the assessment permits it. Python ranks results and keeps unresolved evidence visible. |
| **Pinecone Documents API** | Managed vector retrieval for the Trademark Advisor. The integrated embedding service searches the curated USPTO corpus and returns up to five ranked passages with provenance. The production credential remains on Azure. |
| **Retrieval-augmented generation (RAG)** | Parsed eight official USPTO guidance pages into 46 overlapping chunks, indexed them in Pinecone, retrieved relevant passages and sent them with an optional user question to the selected text model. The desktop checks citation references and handles unsupported answers. |
| **HTMLParser, JSON Schema, dataclasses** | Standard-library HTML extraction and chunking, structured model-output contracts, immutable typed domain records, explicit validation of search intent, evidence and decisions. |
| **Pydantic** | Indirect runtime dependency used by LangChain and provider SDKs. IconEvolver owns its application schemas through JSON Schema, dataclasses and explicit validation. |
| **LangSmith** | Imported to explicitly disable tracing during selected AI workflows; no LangSmith telemetry service is used for application monitoring. |
| **HTTPX and Python HTTPS libraries** | Provider-specific image calls use bounded HTTPX requests; discovery, source corroboration and hosted retrieval use controlled standard-library HTTPS transport. |

## Desktop, images and security

| Technology | Where and how IconEvolver uses it |
|---|---|
| **Tkinter / ttk (Tcl/Tk)** | Native Windows GUI for search, previews, license evidence, image editor, My Images, collages, brand assets, AI setup, Community and Trademark Advisor. |
| **Pillow (PIL / ImageTk)** | Raster decoding and thumbnails, EXIF orientation, private JPEG/MPO import, cropping, compositing, image transformations, PNG/JPEG, multi-resolution ICO, Teams backgrounds, and collateral for trademark filing. |
| **SQLite** | Local image library, ordered collections and sharing history; separately, the hosted Community database and Trademark Advisor daily usage counter. |
| **Python threading / ThreadPoolExecutor** | Background network and image operations keep the Tkinter event loop responsive, with bounded concurrency. |
| **Windows Credential Manager / keyring** | Optional secure persistence of BYOK provider credentials using `WinVaultKeyring`. The desktop app reads the Windows-managed vault when the user chooses to reuse saved keys. |
| **Openverse API** | Image catalog search and discovery of candidate images and associated license metadata. |
| **Wikimedia Commons / MediaWiki API** | Direct Commons image search, original-media retrieval, canonical file and revision corroboration and source license evidence. |
| **Creative Commons and versioned license rules** | Controlled license references and deterministic eligible/review/blocked decisions, explicit attribution and ShareAlike obligations, guarded downloads and export. |
| **SHA-256 / SHA-1, JSON, ZIP** | Source-byte verification, export and release integrity, portable manifests, provenance records, notices and Community artwork bundles. |
| **HTTPS/TLS and host allowlists** | TLS validation, controlled DNS and redirects, bounded response sizes and trusted source hosts; independent policy checks gate editing/export. |

## Cloud, delivery and development

| Technology | Where and how IconEvolver uses it |
|---|---|
| **Microsoft Azure Virtual Machines / Ubuntu Linux** | East US Community pilot hosts two independently configured Python services on a single VM, with a reserved public IP and network security group. |
| **Nginx / Let's Encrypt / Certbot** | Reverse proxy, HTTPS routing, TLS certificates and renewal, request-size and rate limits. Public HTTP/HTTPS only. |
| **Gunicorn / WSGI** | Runs the Python Community publisher and hosted Trademark retrieval gateway on separate loopback ports. |
| **systemd / Bash / Azure CLI / Azure Managed Run Command** | Service supervision, isolation and server credentials, deployment, maintenance, periodic catalog synchronization and remote administration with protected parameters. |
| **itch.io / OAuth 2.0 with PKCE / Butler CLI** | Public artwork ZIP hosting, creator sign-in and verification of uploaded archives; optional direct sharing through Butler's own authentication. |
| **GitHub API / GitHub Apps / RSA JWT (cryptography)** | Repository-scoped publisher authentication and public Community catalog synchronization. Clients browse the public catalog and confirm freshness against the publisher. |
| **Git / GitHub CLI / GitHub Releases** | Feature branches, milestone planning, source control, version tags, release publication and artifact checksum verification. |
| **uv / pyproject.toml / uv.lock** | Reproducible dependency resolution, optional AI/community extras and separated test/build environments. |
| **pytest** | Offline unit and integration testing with injected mock transports and synthetic fixtures, UI regressions, policy, RAG, image safety and packaged release checks. The 0.7.6 release recorded 520 passing tests and 18 frozen smoke checks. |
| **PyInstaller** | Standalone Windows x64 application bundles with bundled Python, Tcl/Tk, Pillow and application resources. |
| **Windows SDK SignTool / Azure Artifact Signing / SHA-256 timestamping** | Signs and verifies the Windows executable with a Public Trust certificate and Microsoft's timestamp service. |
| **MakeAppx / MSIX / Microsoft Partner Center** | Validates and packages the signed desktop payload for Microsoft Store submissions, including store identity and package versioning. |
| **ReportLab** | Generates illustrated Help guides and system architecture PDFs as development/documentation tooling. |
| **Codex / VS Code / agent instruction files** | Agent-assisted development, shared repository instructions, milestone plans, reproducible evidence logs, feature-branch workflow and human product-owner acceptance. |

## Additional Information

- LangGraph is absent from the runtime source and the resolved dependency lock. Describe the AI implementation as LangChain orchestration with controlled provider calls.
- Pydantic is a transitive SDK dependency; the project does not define its own Pydantic models.
- The deployed Trademark Advisor retrieves official filing guidance. It does not perform comprehensive live trademark clearance or guarantee availability.
- The integrated embeddings are supplied by Pinecone, so a custom embedding model was not trained for this project.

## Architecture

[Logical system diagram (PDF)](diagrams/IconEvolver-logical-architecture.pdf) · [PNG](diagrams/IconEvolver-logical-architecture.png)

## Verification references

- [Dependency declarations](../pyproject.toml) and [resolved lock](../uv.lock)
- [LangChain intent](../src/iconevolver/orchestration/intent.py), [image execution](../src/iconevolver/orchestration/editing.py), [provider selection](../src/iconevolver/providers/reasoning.py), [license review](../src/iconevolver/services/license_review.py)
- [Trademark corpus](../src/iconevolver/services/trademark_corpus.py), [Pinecone adapter](../src/iconevolver/providers/pinecone_trademark.py), [hosted gateway](../src/iconevolver/trademark_server.py), [RAG evaluation](TRADEMARK_ADVISOR_RAG.md)
- [Windows UI](../src/iconevolver/clients/windows/app.py), [credential store](../src/iconevolver/credentials/store.py), [image library](../src/iconevolver/services/image_library.py), [license policy](../src/iconevolver/policy/engine.py)
- [Community architecture and workflow](COMMUNITY_CATALOG.md), [Azure administration](COMMUNITY_ADMIN_GUIDE.md), [deployment files](../deploy/community), [packaging](PACKAGING.md), [release evidence](STATUS.md)
