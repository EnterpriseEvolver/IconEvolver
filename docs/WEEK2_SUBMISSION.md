# Week 2 project — IconEvolver Trademark Advisor

Jonathan Silber | December 20, 2026 | Mastering Agentic AI, Week 2 (RAG)

## Project overview

My RAG app helps independent software developers answer US trademark filing and clearance-process questions from eight official USPTO guidance pages in the IconEvolver Windows desktop application, targeting 90% faithfulness, 90% retrieval relevance (Hit@5), and answers in under ten seconds.

IconEvolver helps developers discover images with suitable reuse terms, modify them, create new artwork, and export software icons. Its Trademark Advisor extends that workflow to understanding the steps involved in protecting a software name or logo. The prototype answers questions about filing procedures and terminology. Actual trademark clearance requires separate current records and research.

## Corpus and ingestion

- Dataset: eight official public USPTO HTML guidance pages on trademark basics, clearance, likelihood of confusion, filing, drawings/specimens, specimen refusals, intent-to-use, and fees. Source URLs are in the repository's trademark corpus module.
- Ingestion: bounded HTTPS requests to explicit allowlisted URLs, main-content text extraction, removal of navigation and executable markup, stable source IDs and retrieval timestamps. All eight pages were collected on December 20, 2026.
- Chunking: 280 words, 40-word overlap, yielding 46 chunks.
- Embeddings: Pinecone Documents API (2026-10), integrated NVIDIA llama-text-embed-v2, 1,024 dimensions and cosine similarity. English full-text search is also configured for comparison. Index namespace uspto-guidance-v1.
- Retrieval: top five relevant passages with source URLs; LangChain sends these passages and the question to Google Gemini; the app validates citation numbers and opens the cited official material.
- Freshness: current experiment is a single snapshot. Proposed refresh target is 30 days, with live source confirmation before filing; automated refresh is future work.

## What RAG adds in practice

A direct official page is often easier to read when the user already knows which page contains the answer. Retrieval helps when the user does not know the government's terminology or when guidance spans multiple pages.

In a real semantic-versus-keyword retrieval comparison, the question "Could another business complain that my app name sounds like theirs?" led the semantic search to likelihood-of-confusion and similar-trademark guidance within its top three. Literal keyword search instead returned process passages twice and a specimen-refusal passage in the top three. The experiment illustrates why meaning-based retrieval can help a novice locate the relevant official terms.

A more useful multi-source example is evaluation question 11: "If I file on an intent-to-use basis, what later steps and fees should I plan for?" The live Google response retrieved both the USPTO intent-to-use forms page and the fee information page. It explained the allegation-of-use steps and six-month timing, and cited the $150 per class allegation-of-use and $125 per class extension fees from the indexed guidance. The answer took 6.781 seconds, and all five grouped claims were supported in the review. This gives a developer a consolidated planning answer plus sources to verify. The example is based on the December 20 corpus snapshot.

Sources:
- https://www.uspto.gov/trademarks/apply/intent-use-itu-forms
- https://www.uspto.gov/trademarks/trademark-fee-information

## Prompt and implementation

The project uses Python, Tkinter, Pinecone, and LangChain. The system instruction limits the assistant to supplied passages, treats the question and retrieved content as untrusted data, requests concise answers with citations on factual claims, requires abstention when evidence is insufficient, and prohibits definitive clearance or legal-outcome predictions. Human input is a JSON question with numbered retrieved passages. Citation validity is checked programmatically. The exact prompt is in src/iconevolver/services/trademark_advisor.py.

AI-assisted development used Codex through shared repository entrypoints (AGENTS.md and other harness stubs), a canonical agent guide, milestone planning and a factual vibe-coding evidence log. Prompts directed implementation of the advisor, Pinecone setup, real evaluation, and readable passage formatting preserving citation numbers. Formatting is deterministic code and the source links remain clickable. The Google key uses the existing BYOK workflow. The development Pinecone key is entered locally and stored in Windows Credential Manager when requested. A future hosted retrieval endpoint on the existing Azure VM will remove the need for each desktop user to supply a Pinecone key.

## Evaluation and iterations

Fifteen questions included single-source, three multi-source, two ambiguous, and two unsupported cases. The final live Google model was gemini-4-hydrogen. Targets and outcomes:
- Citation validity: 15/15 completed final answers.
- Retrieval relevance: 11/11 answerable questions had a relevant top-five hit; 3/3 multi-source questions contained both required sources.
- Faithfulness: 64/65 grouped claims supported (98.5%), reviewed by the coding agent using retrieved passages; this is not independent legal review.
- Full quality rubric: 13/15; two partial answers. Both unsupported questions abstained.
- Latency: median 7.219 seconds, p95 12.422 seconds; 13/15 under ten seconds. The latency target was missed.
- Failures: initial maximum-token response yielded no visible answer; increased output budget and fixed content-block/grouped-citation parsing. A transport failure was recovered with a fresh client and bounded timeout. Both initial failures are retained outside the final-success latency calculation. Thinking settings varied across the run.
- Improvement areas: ask clarifying questions for ambiguous inputs; avoid overgeneralizing attachment limits; evaluate consistently on a held-out set and measure refreshed-source accuracy. The current corpus does not query live trademark registrations.

The source regression suite following the passage-formatting changes passed 512 tests with 84 skipped. The desktop displayed one additional actual live Google answer, and the evaluation answers are retained with sources and reviewer notes. The practical achievement is faster discovery and consolidation of official guidance with traceability; raw passages can still be easier to read on the official site.

## Repository and evidence

- GitHub: https://github.com/EnterpriseEvolver/IconEvolver
- Implementation guide: https://github.com/EnterpriseEvolver/IconEvolver/blob/master/docs/TRADEMARK_ADVISOR_RAG.md
- Full 15-question answers and review: https://github.com/EnterpriseEvolver/IconEvolver/blob/master/output/week2-trademark-evaluation/full-answers-and-review.md
- Evaluation PDF: https://github.com/EnterpriseEvolver/IconEvolver/blob/master/output/pdf/IconEvolver-Week2-RAG-Evaluation.pdf
- Retrieval explainer: https://github.com/EnterpriseEvolver/IconEvolver/blob/master/output/pdf/IconEvolver-Pinecone-RAG-Explained.pdf
- Demo: narrated screenshots from the actual desktop and Pinecone, including a labeled replay of recorded Q11 and the measured evaluation.
