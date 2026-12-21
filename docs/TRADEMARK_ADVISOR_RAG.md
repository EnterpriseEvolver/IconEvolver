# IconEvolver Trademark Advisor (Week 2)

## Initial prototype

The advisor retrieves US trademark filing and clearance guidance from a dedicated Pinecone index and asks the configured LangChain text provider for an answer supported by numbered source passages. It provides research guidance only. Determining whether a specific mark is available requires current trademark records and broader clearance research.

## Pinecone setup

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

After indexing, launch the source desktop application and select **Trademark Advisor...** beside Test license by URL. **Find official guidance** retrieves passages from Pinecone. **Ask AI** uses the selected IconEvolver text provider after explicit confirmation. Alternatively run `ask` with the text model ID already configured in IconEvolver through the development CLI. Google, OpenAI and Anthropic are supported through the existing provider factory; it reuses Windows Credential Manager or an environment key where available. The question and retrieved public guidance go to the selected AI provider. Model charges may apply.

## Ingestion and evaluation

The initial manifest is eight fixed official USPTO URLs. The collector accepts HTML from exactly those URLs over HTTPS, extracts the main content, removes navigation/executable markup, splits text into 280-word chunks with 40-word overlap, and retains source URL, retrieval time and stable chunk ID. Pinecone's integrated embedding and lexical field are configured using the Documents API (2026-10). Semantic retrieval returns five passages. Numbered citations resolve to the retrieved sources; a missing or out-of-range citation fails validation. Citation validation alone does not establish faithfulness.

The Week 2 target is 15 questions, including ambiguous, unsupported and multi-source cases, with 90% claim faithfulness, 90% Hit@5 for answerable questions and response time under ten seconds. Live validation succeeded on all eight sources (46 chunks) and Pinecone confirmed 46 upserts. The 15-question live Google `gemini-4-hydrogen` evaluation produced 15 final cited answers after two recovered attempts, Hit@5 11/11 for answerable questions, 64/65 supported grouped claims (98.5%, coding-agent manual assessment), 13/15 full rubric passes and two correct unsupported-answer abstentions. Median final latency was 7.219 seconds and p95 12.422 seconds, missing the latency target. Failure evidence, settings changes, full answers and retrieval scores are retained in `output/week2-trademark-evaluation`; summary PDF is `output/pdf/IconEvolver-Week2-RAG-Evaluation.pdf`. The desktop also successfully displayed an additional live Google answer. Fetches are intentionally bounded and redirects refused; check source paths if a page moves. A consistent held-out evaluation, ambiguity improvements, refresh/replacement strategy and live trademark record searching are follow-up work.

References: [Pinecone quickstart](https://docs.pinecone.io/guides/get-started/quickstart), [Pinecone document chunks](https://docs.pinecone.io/guides/data/manage-document-chunks), [USPTO clearance guidance](https://www.uspto.gov/trademarks/search/comprehensive-clearance-search-similar-trademarks).

## Production retrieval boundary (proposed)

The current direct, user-supplied Pinecone key is a development configuration. For distribution of the shared IconEvolver trademark corpus, use a server-side retrieval endpoint so that installing the app does not require a Pinecone account or expose an EnterpriseEvolver project key. Keep the user's separate AI provider key in the existing BYOK workflow.

```text
IconEvolver desktop -- HTTPS query --> Azure retrieval endpoint
                                         | server-only search credential
                                         v
                                      Pinecone
                              fixed index / namespace / top-k
```

The endpoint would accept only a bounded question, select the server-configured trademark index and namespace, cap retrieval at five records, return source passages and provenance, and enforce per-user or anonymous rate limits and a service-wide usage ceiling. Do not embed a shared APIM subscription secret in the desktop executable. Use short-lived authenticated user tokens if requiring sign-in, or deliberately limited anonymous access if preserving a no-account experience. Keep ingestion/write access separate, with a least-privilege search key for the server where available. Store server secrets in Azure Key Vault accessed by managed identity or the existing VM's protected service credential mechanism during the pilot. Avoid logging query text or credentials by default.

The existing Azure Community VM and HTTPS service can host a small, separately scoped Python retrieval route initially, subject to load and security review. Azure API Management (APIM) is an appropriate optional gateway for policy enforcement, request limits, authentication, and Key Vault-backed named values. A dedicated APIM instance or other billed resource should be sized and priced before deployment. No gateway or proxy has been provisioned yet.

References: [Microsoft APIM named values and Key Vault](https://learn.microsoft.com/en-us/azure/api-management/api-management-howto-properties), [APIM rate limit by key](https://learn.microsoft.com/en-us/azure/api-management/rate-limit-by-key-policy), [Pinecone roles and permissions release notes](https://docs.pinecone.io/release-notes/2026).
