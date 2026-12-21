# IconEvolver picturebook journeys

Updated 19 December 2026 with real IconEvolver 0.7.2 captures of the advisor, repaired privacy dialog, AI settings, creation, library, local editing, Community export review and collage preview. Earlier paid generation/export captures remain individually labeled historical evidence. No paid calls, new CC0 dedication or new public listing occurred in this refresh. The prior PDFs/specification are preserved in `output/journey-history-2026-12-18/`.

The catalog repository is now `EnterpriseEvolver/IconEvolver-Community`. The new HTTPS portal at https://enterpriseevolver-iconevolver-community.eastus.cloudapp.azure.com and the existing OAuth callback are live. Owner sign-in succeeded after the coordinated DNS/TLS/origin change. The Community journey includes current portal and rules screenshots.

Originally captured 18 December 2026 in the actual IconPress 0.6.0-M6 Windows app and signed-in Edge Community pilot. The 0.6.1 source adds the official USPTO link and bundled PDFs. The fifth guide adds Google setup captures from the 0.6.2 source app. Each guide begins with its sequence, then shows one screenshot per step.

1. [Brand image and trademark filing materials](01-brand-image-and-trademark-filing.md) — includes License Advisor, original/result/prompt, brand reservation and export.
2. [Create from scratch and save](02-create-from-scratch-and-save.md).
3. [My Images to Community](03-my-images-to-community.md) — detailed ZIP, itch.io and portal walkthrough. The new cabin remains local; published-state screenshots use the existing Dogs Playing Billards example. A fresh upload was not completed because itch.io presented a security check.
4. [Holiday card photo collage](04-holiday-card-photo-collage.md) — named list, order, A7 front, preview and print export.
5. [Google AI account and IconEvolver settings](05-google-ai-account-and-settings.md) — signup, API project/key, billing, text/image models, private storage and access checks.

PDFs live in `output/pdf` in the source checkout and beside this README in the portable package. The standalone documentation ZIP includes PDFs, Markdown, original captures, source references, and actual sample brand/holiday exports. Screenshots preserve observed UI; no screens or success states were fabricated. Some long browser pages are cropped for readability in the PDF, with full captures retained.

The supplementary guide `IconEvolver-Pinecone-RAG-Explained.pdf` explains the Trademark Advisor's retrieval approach and includes the Week 2 evaluation questions, failure analysis, and official USPTO source links. It is included alongside the customer journeys in new distributions.

## Official USPTO guidance

- [Current application requirements](https://www.uspto.gov/trademarks/apply/base-application-requirements)
- [Trademark drawings](https://www.uspto.gov/trademarks/basics/mark-drawings-trademarks)
- [Registration Toolkit PDF](source/USPTO-Registration-Toolkit_2026-12-18.pdf)
- [Pre-filing Checklist PDF](source/USPTO-Pre-filing-Checklist_2026-12-18.pdf)
- [Retrieval URLs and SHA-256](source/uspto-sources.json)

The date suffix is the download date, not a claim about publication date. Official PDFs are also included in new brand exports under `FORUSPTO_TRADEMARK_FILING`, beside the separate JPG drawing. The export prepares artwork and reference material; it does not file an application.

## Capture and generation evidence

Five authorized paid Google image calls succeeded: one CC0 panda edit, one winter cabin creation, and three supporting winter scenes. Actual provider/model records and generation prompts are retained with the saved images and example exports. The supporting calls used the application's service; the cabin and panda used the Windows UI. No new Community listing or USPTO application was submitted. Edge required no settings change for the captured pages.

Rebuild the PDF/Markdown documents using `tools/render_journeys.py` in a Python environment containing ReportLab and Pillow. Its input is `journeys.json` and the real files in `screenshots/`.
