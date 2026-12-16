# IconPress — project specification v0.1.0

Status: proposed implementation of agreed product direction. Deadline: Dec 13, 2026, 11:59 PM PT. Primary persona: individual developer or shortcut user seeking a usable icon and understandable licensing obligations. All acceptance criteria below are targets, not observed results.

## Functional requirements and acceptance criteria

| ID | Priority | Requirement | Acceptance test (observable) |
|---|---|---|---|
| DATA-01 | P0 | Search Openverse using bounded keyword query; display returned image metadata, including declared license and source. | Live opt-in search returns actual records or actionable API error; mocked success/empty/timeout tested. Missing fields retained as unknown. |
| DATA-02 | P0 | Normalize asset identity, creator, source, exact license URI/version and restrictions; dedupe by canonical source file ID. | Equivalent supported license URI representations normalize; unsupported versions never become supported; duplicate and missing ID tests. |
| DATA-03 | P0 | Corroborate one approved original repository, initially Commons. | Test matching exact file identity and license; conflict, missing evidence, ambiguous licenses, redirects, stale/replaced file and unsupported provider fail closed. Live opt-in example shows source link and captured metadata. |
| POL-01 | P0 | Load versioned rules JSON; validate schema and supported rules. | Invalid/missing policy disables approval; UI shows version; tests cover CC0/BY/BY-SA and unknown/NC/ND. |
| POL-02 | P0 | User selects intended use, software license (context), willingness to credit and share-alike. | Changing preferences re-evaluates same records without refetch; CC BY with declined credit blocked; BY-SA with declined share-alike blocked; brand use requires review. |
| POL-03 | P0 | Fail-closed decision with explanations and evidence. | Every record has eligible/review/blocked status and reason code(s); no image model call for review/blocked. An explicitly requested text-only license assessment can supply a quote for independent file-specific grant validation. The model cannot authorize use or override restrictions. Mutating UI state cannot bypass core guard. |
| UI-01 | P0 | Gallery/results table with thumbnail, source, license, status, counts and filter; inspect evidence. | User can find eligible results and inspect excluded reasons, then change use preferences. Empty results and errors clear. Counts match records evaluated, not entire remote catalog. |
| AI-01 | P0 | LangChain transforms natural language to structured search/edit intent. | Mocked model yields validated search terms; invalid output handled; literal keyword search available without AI; one live configured model smoke test if credentials available. |
| AI-02 | P1 | Google Gemini image editing via adapter called through LangChain workflow. | Mocked editor receives only verified source bytes; live opt-in edits one eligible image with configured model, displays result beside original. Error does not imply success. |
| EXP-01 | P1 | Export square PNG and multi-resolution ICO. | Pillow reopens outputs, PNG target 1024x1024, ICO sizes include 16/32/48/256 where supported; aspect ratio preserved using padding. |
| EXP-02 | P1 | Export provenance and applicable notices as a bundle. | Hashes match exact exported file bytes; evidence and actual model recorded; BY credit and modifications present, BY-SA asset terms included, CC0 provenance still generated. Partial failure never presents a complete bundle. |
| SEC-01 | P0 | Local credentials, safe network/image handling. | No keys in repo, logs, output or binary; timeouts, max byte/pixel limits, redirect allowlist and bad content tests; mock AI never sees rejected asset. |
| PKG-01 | P1 | Windows PyInstaller build. | Launch on Windows without Python installed; test search, export and key entry; document actual test environment and unsigned warning. One-folder fallback accepted; never claim clean-machine verification if not done. |
| DOC-01 | P0 | Course evidence, GitHub code link, Google Doc, <=5-minute demo. | Real logs/screenshots, actual tests and limitations; no secrets; submit links using handout form. |
| PORT-01 | P0 design / P1 implementation | Provider-independent reasoning and image-edit interfaces; OpenAI/Anthropic switch. | Same mocked workflow passes against two injected reasoning adapters; configuration changes provider/model without UI/policy changes. Live support only claimed for adapters actually tested. |

## UX and policy decisions

One main window: intent/preferences -> search -> results (eligible by default, toggle all) -> evidence detail -> edit/export. Show a status summary and actionable reasons instead of standalone dashboard. Distinguish private use from distribution but apply the conservative MVP rules to all; do not infer that personal use overrides ND or other restrictions. A brand logo is review-required and cannot proceed in MVP; explain nonexclusive rights and separate trademark review. A software license selector informs explanation, not a definitive EULA/DRM compatibility calculation. No legal guarantee.

Policy 0.4.1 supports CC0 1.0 and the generic, unported or international BY and BY-SA versions 1.0, 2.0, 2.5, 3.0 and 4.0 with exact corroboration. Accepting the required notices and applicable ShareAlike terms can unlock a verified file without an AI call. See [license policy](LICENSE_POLICY.md) for the supported file-specific no-credit grants. Public domain support is conditional on a source-specific rights-basis validator; otherwise review. Other licenses deferred. Source/asset eligibility and output risk are distinct. Optional AI risk screen is advisory; flags can block or require review, never promote a failed asset. If not run, show 'not screened'.

## Out of scope

iOS implementation, backend, website launch, automated trademark clearance, legal guarantees, reverse image search, automatic shortcut replacement, multi-agent complexity, multiple source verifiers, batch processing, general dashboard and installer/signing. Code license Apache 2.0 proposed pending dependency review; do not apply it to third-party artwork by default.
