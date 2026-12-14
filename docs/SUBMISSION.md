# Week 1 submission checklist

Source: user-supplied Week 1 Project Handout (Dec 2026), pp. 2–5. Path C / Path 3 permits any app and stack. Suggested workflow is guidance; the assignment focuses on data applications and AI-assisted prototyping. No instructor approval is asserted.

Deadline: Sunday Dec 13, 2026, 11:59 PM PT (Mon Dec 14, 2:59 AM ET) for Builder of the Week. Late submissions accepted without award consideration. https://forms.gle/eboNdqzE5MwtVYJW8

- [ ] Google Doc: overview, problem, datasets and provenance, steps, exact prompts, iterations/bugs, screenshots, lessons, limitations.
- [ ] Video <=5 minutes: working app and AI-assisted workflow, not slides alone.
- [ ] GitHub code link: verify reviewer access; sanitize secrets, images and fixtures; document setup and actual status.

[Combined architecture and annotated UI PDF](screenshots/m6-advisor/IconPress-M6-architecture-and-UI.pdf) | [Windows guide alone](screenshots/m6-advisor/IconPress-M6-guide.pdf)

Individual figures for the Google Doc

1. [Advisor and live red panda results](screenshots/m6-advisor/advisor-map.png)
2. [License preferences and filters](screenshots/m6-advisor/license-controls.png)
3. [BYOK (Bring Your Own Key) setup](screenshots/m6-advisor/byok-setup.png)
4. [Text-only creation and local editing](screenshots/m6-advisor/create-and-edit.png)
5. [Quick save, Windows icons and Teams](screenshots/m6-advisor/save-and-export.png)

The red panda example uses Mathias Appel's Red Panda (24986761703), recorded as CC0 1.0 by the M6 advisor. The rounded square is a local edit. The creation screen shows a prompt before submission.

Architecture artifact for the Google Doc: [PNG](diagrams/IconPress-M6-architecture.png) | [PDF](diagrams/IconPress-M6-architecture.pdf) | [editable SVG](diagrams/IconPress-M6-architecture.svg).

Suggested caption: IconPress checks source rights and file identity on the Windows PC before a paid edit can upload an image. Text-only generation sends the prompt directly to the chosen provider. Both paths export locally with provenance.

Suggested demo (under five minutes): 0:00 problem and intended use; 0:35 live image metadata search; 1:20 inspect source corroboration and license evidence; 2:00 change attribution/share-alike preference and show actual classifications; 2:45 LangChain intent and edit/export if implemented; 3:35 actual coding prompt, correction, and tests; 4:20 limitations and next steps. If editing or packaging unavailable, demonstrate data workflow honestly. Use live results or clearly labeled fixtures, never pass simulated results as live.

Document each data source, fields, transformations, exclusions, rule version and test results. Explain why a standalone dashboard was removed. Include only actual work and screenshots.
