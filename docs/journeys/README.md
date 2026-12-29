# IconEvolver picturebook journeys

Updated for 0.7.13. Guide 01 covers the automatic federal wording check, optional app-store research, inspecting serial numbers, and sorting image results. Screenshots from earlier sessions show the original projects.

The five illustrated workflow guides use IconEvolver branding and current branded screenshots. The sixth Help guide explains the architecture and technology flows. A new verified CC0 frog photograph was edited through the actual Google image API using IconEvolver 0.7.4. The result and provenance are in the brand journey. Earlier captures are retained as historical evidence in the repository.

The catalog repository is now `EnterpriseEvolver/IconEvolver-Community`. The new HTTPS portal at https://enterpriseevolver-iconevolver-community.eastus.cloudapp.azure.com and the existing OAuth callback are live. Owner sign-in succeeded after the coordinated DNS/TLS/origin change. The Community journey includes current portal and rules screenshots.

Each guide combines a practical sequence of steps, relevant current screenshots, and source links. The frog guide shows the real source and actual Google output in IconEvolver's native editor.

1. [Name an app, create a logo and prepare trademark filing materials](01-brand-image-and-trademark-filing.md) — start with the application description, explore names, screen selected candidates and preview editable search terms. Follow the frog example through editing, brand reservation and export.
2. [Create from scratch and save](02-create-from-scratch-and-save.md).
3. [My Images to Community](03-my-images-to-community.md) — detailed ZIP, itch.io and portal walkthrough. The new cabin remains local; the existing Dogs Playing Billards example is linked. A fresh upload was not completed because itch.io presented a security check.
4. [Holiday card photo collage](04-holiday-card-photo-collage.md) — named list, order, A7 front, preview and print export.
5. [Google AI account and IconEvolver settings](05-google-ai-account-and-settings.md) — signup, API project/key, billing, text/image models, private storage and access checks.
6. **Understand the IconEvolver Architecture** — system diagram and technology flows for each user journey, available in Help I Want To as `06-understand-iconevolver-architecture.pdf`.

PDFs live in `output/pdf` in the source checkout and beside this README in the portable package. The standalone documentation ZIP includes PDFs, Markdown, current guide images, source references, and actual sample brand/holiday exports. Screenshots preserve observed UI; no screens or success states were fabricated. Some long browser pages are cropped for readability in the PDF, with full captures retained.

The supplementary guide `IconEvolver-Pinecone-RAG-Explained.pdf` explains the Trademark Advisor's retrieval approach and includes the Week 2 evaluation questions, failure analysis, and official USPTO source links. It is included alongside the customer journeys in new distributions.

## Start with an application idea

In **Trademark Advisor > Build naming shortlist**, describe what the product does. Generate local ideas or add your own. Select up to five names for optional AI screening. Select one name, choose **Pick a visual treatment…**, then **Use these keywords**. Review **Describe your image** before clicking **Find & modify**. **Return to shortlist…** lets you try another direction. The name stays out of the catalog query unless you type it. See guides 01, 02, 05 and 06 for the steps, alternatives, AI costs and data flows.

## Official USPTO guidance

- [Current application requirements](https://www.uspto.gov/trademarks/apply/base-application-requirements)
- [Trademark drawings](https://www.uspto.gov/trademarks/basics/mark-drawings-trademarks)
- [Registration Toolkit PDF](source/USPTO-Registration-Toolkit_2026-12-18.pdf)
- [Pre-filing Checklist PDF](source/USPTO-Pre-filing-Checklist_2026-12-18.pdf)
- [Retrieval URLs and SHA-256](source/uspto-sources.json)

The date suffix is the download date, not a claim about publication date. Official PDFs are also included in new brand exports under `FORUSPTO_TRADEMARK_FILING`, beside the separate JPG drawing. The export prepares artwork and reference material; it does not file an application.

## Capture and generation evidence

The selected photorealistic frog example used a successful Google edit followed by two successful refinements. Ten initial photorealistic candidates were generated for owner review. The real photo is by Rob Mitchell (CC0 1.0); source page 64163635, revision 1006446852. See source/frog-photoreal-edit-evidence.json for the prompt, decisions and original/output hashes. The earlier winter cabin and three supporting winter scenes were also created through IconEvolver. No new Community listing or USPTO application was submitted. Edge required no settings change for the captured pages.

Rebuild the PDF/Markdown documents using `tools/render_journeys.py` in a Python environment containing ReportLab and Pillow. Its input is `journeys.json` and the real files in `screenshots/`.
