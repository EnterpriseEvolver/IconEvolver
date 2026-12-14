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

## Short recording version

[One-page narration script in Markdown](M7_SHORT.md) accompanies dist/IconPress-M7-Short.zip. Record from the beginning with manual advance in IconPress-Record.pptx. The silent reference video runs 1:50. The Google comparison starts at 1:09 and the architecture follows project structure at 1:30.

## M7 extended review copy

The [timed script](M7_WALKTHROUGH.md) follows the 4 minute 2 second silent demo. The local review ZIP is dist/IconPress-M7-Refresh.zip. Open IconPress-Record-Tech.pptx in PowerPoint to record a voiceover with manual advance and speaker notes.

- 0:31 [Ten results, two eligible](screenshots/m7-latest-original.jpg). [One acceptance](screenshots/m7-latest-accepted.jpg) raises the count to three. Undo and [Brand identity](screenshots/m7-latest-review.jpg) leave two under review and eight blocked.
- 2:24 The recorded Google edit shows the original beside the sunglasses and leather jacket. The close-up starts at 2:32. Text-only creation stops at the prompt.
- 2:51 [Milestone planning](MILESTONES.md), [shared harness instructions](AGENT_GUIDE.md), the [system diagram](diagrams/IconPress-M6-architecture.pdf) at 3:14 and the [public build log](VIBE_CODING_LOG.md). Slide 21 explains Tkinter, LangChain, Python policy checks and Pillow. The closing example documents a search limitation.

The revised Google Doc is private. Check its layout, record narration if desired, arrange access to the document and video, and confirm the intended commit on the [public repository](https://github.com/EnterpriseEvolver/IconPress) before submitting. The older M6 illustrated guide above predates the new license defaults. No submission has been made.
