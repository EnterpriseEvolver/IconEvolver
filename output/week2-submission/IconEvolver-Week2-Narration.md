# IconEvolver Week 2 — narration script

Opening in a few words: **Find, modify and reuse openly licensed images, or create your own.**

Aim to finish in four minutes. Read the text exactly as written. Times are suggested cumulative targets.

## Slide 1 — IconEvolver | Trademark Advisor (0:00–0:23)

IconEvolver helps software developers find openly licensed images to reuse or modify, or create new artwork from scratch. For Week Two, I added a Trademark Advisor. This recording uses actual project screenshots and recorded live results to demonstrate retrieval-augmented generation for U.S. trademark filing guidance.

## Slide 2 — From government pages to searchable evidence (0:23–0:45)

Eight official U S P T O guidance pages were collected and cleaned, then divided into forty-six overlapping text chunks. Pinecone stores the passage content, source URL and semantic embeddings. The Python application retrieves five passages for each question, then LangChain supplies them to Google Gemini.

## Slide 3 — Search by meaning (0:45–1:08)

Here is a real retrieval comparison. Asking whether another business could complain that an app name sounds like theirs led semantic search to likelihood of confusion and similar trademark guidance. Keyword search returned more general process passages and a specimen refusal. The improved discovery helps someone who does not know the official terminology.

## Slide 4 — A real desktop answer (1:08–1:29)

In the Trademark Advisor, the user enters a natural-language question. The live result shown here uses retrieved official material. Numbered citations allow the user to inspect the evidence. The model is instructed to abstain when the passages do not support an answer and to avoid definitive trademark clearance.

## Slide 5 — One question, two useful official sources (1:29–1:55)

Consider this practical question: if I file on an intent to use basis, what later steps and fees should I plan for? The actual recorded response combines the official intent to use forms page and trademark fee information. It explains the allegation of use and six month timing, then identifies the fees from the indexed source. Five of five grouped claims were supported in review.

## Slide 6 — Measured results and limitations (1:55–2:25)

Fifteen final answers were evaluated. All eleven answerable questions had a relevant top five hit, and sixty-four of sixty-five grouped claims were supported by coding-agent review. Thirteen passed the full rubric. Both unsupported questions abstained. Two failed attempts were recovered and recorded. The ninety-fifth percentile latency missed the ten second target. Known official pages can still be easier to read directly.

## Slide 7 — Two initial failures and recovery (2:25–2:56)

Two initial attempts failed. Question one exhausted the model's output token budget without a visible answer. We raised the budget and improved response and citation parsing. Question five encountered a remote protocol error after about five minutes and forty-two seconds. We retried with a fresh client, a bounded timeout and a low thinking setting. Both eventually produced cited answers. The reported final latency excludes these failed attempts.

## Slide 8 — How the project was built (2:56–3:25)

I used Codex to build the Python and Tkinter application, using shared agent instructions, planned milestones and a factual evidence log. We used feedback to improve citations, response parsing and readable text formatting. The project currently uses local developer credentials, and a hosted retrieval service is proposed for distribution. The source, evaluation and evidence are in the project repository.

## Slide 9 — Appendix | Evaluation questions (3:25–3:42)

The appendix lists all fifteen questions, including straightforward filing questions, three requiring multiple sources, two ambiguous requests, and two questions beyond the corpus. The complete answers and review are included in the repository.
