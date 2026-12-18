# IconPress | Product design baseline

**Version 0.1.0 · December 10, 2026 · Status: agreed direction, not implemented**  
Publisher: EnterpriseEvolver.ai | Initial platform: Windows | Future platform: iOS

## 1. Product purpose and decisions

IconPress is a license-aware AI icon creation utility. It discovers openly licensed source artwork, corroborates licensing claims, evaluates compatibility with intended use, and transforms eligible images into application or shortcut icons. It exports evidence and applicable notices with the finished artwork. Working tagline: **Create with AI. Publish with provenance.**

The user chose IconPress over IconForge because “forge” is overused in AI. The confirmed publishing domain is EnterpriseEvolver.ai; the proposed product landing page is `/iconpress`. The intended distribution is free, open-source software with bring-your-own AI API credentials, initially without a hosted backend. Apache 2.0 is a proposed code license pending dependency and asset review, not a finalized legal decision. Public launch and name/trademark clearance are outside the homework deadline.

Windows is the initial target: a standalone executable that does not require users to install Python. A native iOS application is a future requirement. Separate business logic, user interface, credentials and providers now; decide later whether iOS reuses a hosted API or a native implementation. No server or iOS build is required for Sunday.

## 2. Course fit and delivery constraint

Mastering Agentic AI, Week 1: Data Analysis with Vibe Coding. The supplied handout (pp. 2–4) permits Path C / Path 3, a self-chosen application using any stack. Its suggested workflow includes loading data, building a UI with AI coding tools, adding filters/tables/visualizations, iterating and experimenting with analysis. IconPress uses live image and licensing records plus a curated rules dataset, rather than a fixed sample CSV. LangChain was the focus of the previous class and remains central to AI orchestration.

The core educational demonstration is data ingestion, normalization, source corroboration, policy classification, explanations and data lineage. The goal is practical use of data and iterative AI-assisted development, not gratuitous charts. A generic Data Explorer, license-distribution pie charts and a separate analytics dashboard were rejected because they have little value to an individual icon creator. Show real thumbnails, counts, actionable filters, per-image eligibility and evidence instead. A full dataset CSV export is optional; provenance export for the chosen asset is valuable.

The handout (p. 5) requires a Google Doc documenting the project, datasets, prompts, iterations, screenshots and learning; a live walkthrough video of at most five minutes; and a GitHub code link. Deadline for Builder of the Week: Sunday December 13, 2026, 11:59 PM Pacific (Monday December 14, 2:59 AM Eastern). Late submissions are permitted without award consideration. Form: https://forms.gle/eboNdqzE5MwtVYJW8. No instructor approval is claimed.

## 3. License Compatibility Advisor (core feature)

The advisor asks whether the icon is for private use, noncommercial sharing, commercial/public software distribution, or brand identity; whether notices are acceptable; and whether the adapted artwork may carry share-alike terms. Optionally record the application's intended software license (proprietary, Apache 2.0, MIT, GPL, etc.). That label is contextual information, not a comprehensive legal compatibility test.

Show whether the source permits adaptation and distribution, commercial use, attribution requirements, share-alike obligations and potential restrictions. Show the original and corroborating metadata, specific rejection reasons, and an original source link. An icon's license generally does not automatically relicense separately distributed software code; adapted assets must satisfy their own obligations. Packaging, EULAs, DRM, combining works and other rights may complicate this. Brand use requires separate review; a permissive copyright license does not establish exclusivity or trademark clearance.

Initial policy scope: CC0 1.0, CC BY 4.0, CC BY-SA 4.0, and public domain only when an approved institutional/source-specific basis can be corroborated. If public domain verification is not ready, classify as review, not eligible. CC BY requires attribution, license reference and modification indication; CC BY-SA additionally requires licensing the adapted artwork under applicable share-alike terms. CC0 has no copyright attribution requirement, but provenance is still useful. Block ND, unsupported versions, unknown or conflicting claims; defer NC and other licenses conservatively for the MVP. MIT, ISC and Apache-licensed artwork are potential future additions after asset-specific review. License decisions must be deterministic and fail closed, never overridden by the LLM.

## 4. Data pipeline and application flow

1. User describes the icon and intended use; LangChain extracts search terms and transformation intent. A literal search fallback keeps the data workflow usable without an AI key.
2. Openverse discovers candidate images and metadata. Retrieve a reasonably bounded, broad sample to demonstrate classification rather than filtering away all problematic cases. Treat index metadata as a claim, not proof.
3. Normalize source identity, URLs, title, creator, license URI and version, rights restrictions, dimensions and timestamps. Corroborate against an approved repository, initially Wikimedia Commons (file-level API); unsupported providers cannot pass. A source claim is not an independent chain-of-title investigation.
4. Evaluate policy and use preferences; show eligible, blocked and review-required states, with counts, filtering and reasons. Only eligible images may enter the transformation pipeline; fetch exact approved bytes and hash them. Recheck evidence and policy before sending bytes.
5. LangChain calls a Google Gemini image-editing adapter. Display original and result side by side; allow refinement only if source remains eligible. Optional AI visual screening can flag logos, watermarks, recognizable characters and likenesses; it is not proof or a substitute for policy.
6. Export PNG (square 1024 target, preserve aspect ratio with padding) and Windows ICO (multiple sizes). Generate applicable notices, source attribution and a JSON provenance record, including source and output hashes, metadata evidence, rule version, timestamps, provider/model, prompt and modifications. Preserve separate asset licensing; no claim that AI outputs are copyrightable or exclusive.

## 5. Technical direction and MVP priorities

Python 3.12 proposed; CustomTkinter/Tk desktop UI; LangChain orchestration; Pydantic schemas; HTTP client; Pillow export; keyring/Windows Credential Manager for optional saved credentials; PyInstaller on Windows. A one-folder build is a valid fallback if single-file bundling is problematic. Unsigned binaries may trigger SmartScreen. Dependencies and exact versions must be verified in implementation. No API keys in source, screenshots, logs, exports or binaries. Internet required for live APIs; model usage may cost the user.

Priority 0: live data retrieval, normalization, original source corroboration, deterministic license rules, usable advisor/gallery with reasons and filtering, tests, assignment evidence and documentation. Priority 0 also includes LangChain search orchestration. Priority 1: Google image editing, PNG/ICO and provenance export, packaging and clean Windows smoke test. LangChain remains a required project goal; implement it after the data workflow is usable. Priority 2: AI risk screening, consistent style families, automated releases. Defer public site, iOS, server, code signing, reverse image search, exhaustive trademark clearance and broad provider support.

## 6. Portability and validation boundaries

Agreed extension: separate development harness instructions from canonical shared specifications; Codex, Copilot and Claude Code should use identical requirements and state. Runtime text/reasoning provider and image-editing provider are separately configured. OpenAI and Anthropic are intended interchangeable reasoning providers subject to capability tests; Google Gemini is the initial image editor. Do not assume Claude produces edited image bytes; an OpenAI image adapter can be added separately. No exact unverified model ID is pinned. See the implementation kit for contracts, tests and handoff conventions.

Policy validation corroborates source assertions and checks configured rules; it cannot establish ownership, prove absence of infringement, or guarantee trademark clearance. Hashes tie evidence to files, not legal ownership. A review state is not an override. Do not market a provenance record as a legal certificate. Actual API access, Windows packaging and all functional claims remain untested as of this baseline.

## 7. Reference points and version history

- Course handout: _Week 1 Project Handout (Dec 2026).docx, pages 1–5 (provided by user).
- Creative Commons: https://creativecommons.org/publicdomain/zero/1.0/ ; https://creativecommons.org/licenses/by/4.0/ ; https://creativecommons.org/licenses/by-sa/4.0/
- Openverse: https://openverse.org/ ; API availability must be smoke-tested.
- Wikimedia file metadata: https://www.mediawiki.org/wiki/Extension:CommonsMetadata
- LangChain models: https://docs.langchain.com/oss/python/langchain/models
- Google image generation: https://ai.google.dev/gemini-api/docs/image-generation
- v0.1.0 (2026-12-10): first consolidated baseline, including advisor, course alignment, Windows/iOS direction and portability clarification. All mockups and earlier effort estimates were conceptual, not tested results.
