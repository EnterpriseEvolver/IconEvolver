# Development milestones

Complete in order; each stage has a testable outcome. Times are deliberately not commitments. Stop feature work early enough to record the submission. P0 is the homework-critical path.

| Stage | Goal | Exit evidence |
|---|---|---|
| M0 | Environment and baseline | Git status, Python version, isolated environment, starter committed by user; no secrets |
| M1 (P0) | Live discovery + normalized data | DATA-01/02; fixtures and live opt-in query with real metadata; show errors and empty results |
| M2 (P0) | Source corroboration and policy | DATA-03, POL-01/02/03, SEC-01; exact-file verifier and policy tests; demonstrate accepted and rejected cases |
| M3 (P0) | Advisor UI | UI-01; real result list, counts, filters, evidence, preferences and reason codes; screenshot |
| M4 (P0) | LangChain intent + interchangeable reasoning | AI-01, PORT-01; mocked OpenAI/Anthropic adapter contract tests; one live opt-in if key available |
| M5 (P1) | Gated image editing and export | AI-02, EXP-01/02; only eligible bytes reach editor; live edit if access available; notices and hashes |
| M6 (P1) | Windows packaging | PKG-01; one-folder first, single exe if reliable; clean Windows smoke test if available |
| M7 (P0) | Course submission | DOC-01; Google Doc, screenshots, <=5 min live demo, GitHub link; actual limitations stated |
| M8 (future) | Adobe Workfront and Microsoft Purview integration | Demonstrate posting found, modified, and generated images from IconPress to the company's Adobe Workfront instance with each image's license information. Verify that updates flow in both directions between Workfront and Microsoft Purview. |
| M9 (future) | Settings and Learning mode | Add a Settings section with Learning mode as its first toggle. When enabled, contextual pop-ups explain which technologies IconPress uses and what they do at relevant points in the workflow. Demonstrate LangChain's role in turning a description into structured search intent during a class walkthrough, and verify that disabling Learning mode hides the pop-ups. |
| M10 | Sequenced image lists and print collages | Create, rename, reorder and reopen named lists from My Images. Compose collages in list order using standard photo frames, greeting cards, postcards, 8 oz and 20 oz coffee mugs, and custom print dimensions. Verify equal and featured-image patterns, 300 DPI PNG/JPEG export and ordered source provenance. |
| M11 (future) | Pinecone integration and expanded sequence workflows | Build on stable saved-image and list identities when integrating Pinecone in a later release. Define additional sequence workflows, indexing and retrieval acceptance criteria during that milestone. |
| M12 (future) | Brand-name research and filing preparation | Use the preserved naming conversation and BRAND_NAME_RESEARCH_FEATURE_BRIEF.md to guide candidate screening, dated evidence, proportional comparison and user-reviewed filing preparation. No automatic legal clearance or submission. |
| M13 (future) | Interactive trademark naming shortlist | Explore WordNet (lexical database) and optional AI for alternative-name suggestions. Let the user select suggestions and enter their own candidates before running the same USPTO-guided screening and public usage checks for each. Compare and rank candidates by distinctiveness, observed conflicts, and unresolved evidence, with source links and user-controlled selection. Verify that failed or incomplete searches remain visible and rankings never imply legal clearance or numerical registration odds. |

At each milestone: inspect diff; run offline tests; update status and log; capture one useful screenshot; user commits. If M5/M6 block, keep working data application runnable via Python and document limitations; do not fake generated images. M7 is mandatory regardless of other progress. Optional screening and public release follow the deadline.
