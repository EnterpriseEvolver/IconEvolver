# From My Images to the public Community catalog

This journey separates five states: saved locally, Community ZIP prepared, ZIP hosted on itch.io, listing posted to IconPress Community, and catalog refreshed in the desktop. Saving locally or uploading to itch.io alone does not create a Community listing.

## Journey sequence

1. Select the saved image
2. Review public title and keywords
3. Read the CC0 dedication
4. Save the ZIP with its title and revision
5. Review the prefilled Community portal
6. Set up the matching itch.io asset project
7. Choose free access and upload the exact ZIP
8. Complete description, tags and AI disclosure
9. Save and publish the itch.io project
10. Return to the portal and fill from the hosted ZIP
11. Confirm rights and choose Post to Community
12. Check the public license record
13. Handle browser security checks manually

The new Winter Cabin example was saved and exported locally during this capture. Hosting, upload settings, ZIP prefill and published-result screens use the existing Dogs playing Billards example, clearly identified at the handoff below. No new public listing was created for documentation.
Private drafts lack the required public provenance. Brand assets are blocked from Community. Text-only creations and exact reverified Commons CC0 1.0 remixes use the Community export path.
The portal may suggest the last used itch.io project. In this capture it suggested the Dogs project for Winter Cabin. Verify the URL and choose the matching project; do not trust the suggestion blindly.

## 1. Select the saved image

Open My Images and select the Winter Cabin Community artwork entry. This label means the export workflow is available, not that the artwork is public. Click Copy to Community.

![Select the saved image](screenshots/25-my-images-saved.jpg)

## 2. Review public title and keywords

These fields will be placed in the ZIP as community-draft.json. Correct the title and comma-separated keywords before clicking OK. Do not include private information.

![Review public title and keywords](screenshots/31-community-public-details.jpg)

## 3. Read the CC0 dedication

The dialog explains copying, modification and sharing, including commercial use without credit, while third-party rights may remain. Only accept when you have the rights and intend that release. Choose No to cancel. The documentation example proceeded to a local ZIP.

![Read the CC0 dedication](screenshots/32-community-cc0-consent.jpg)

## 4. Save the ZIP with its title and revision

Keep the title slug and revision suffix in the filename. The actual file here is Journey-Demo-Winter-Cabin-d1ed611f.zip. Choose Save. A new revision should use a new filename.

![Save the ZIP with its title and revision](screenshots/33-community-save-zip.jpg)

## 5. Review the prefilled Community portal

The app opens the portal with title, creator, filename and keywords. Sign in with itch.io if needed. The suggested project URL is an older Dogs project: replace it with the project that actually hosts your ZIP. This form is not a file upload screen.

![Review the prefilled Community portal](screenshots/34-community-prefilled.png)

## 6. Set up the matching itch.io asset project

From the portal upload link, open the itch.io dashboard and create or edit the matching project. Use a descriptive title, Game assets and Downloadable. From this step onward the screenshot demonstrates the existing published Dogs example, not the unhosted Winter Cabin.

![Set up the matching itch.io asset project](screenshots/35-itch-project-full.png)

## 7. Choose free access and upload the exact ZIP

Use No payments for a free project. Click Upload files, select the Community ZIP on your PC, and verify the complete filename after upload. Keep Hide this file unchecked. The illustrated uploaded file belongs to the existing Dogs project. Its file-type dropdown was captured as Executable; for artwork, choose the appropriate graphical-assets classification when setting up your project.

![Choose free access and upload the exact ZIP](screenshots/35-itch-project-full.png)

## 8. Complete description, tags and AI disclosure

Explain the artwork, rights and use. Disclose generative AI and select Graphics for AI-created artwork. The screenshot shows the existing project's Yes and Graphics settings. Do not claim human photography for generated images.

![Complete description, tags and AI disclosure](screenshots/35-itch-project-full.png)

## 9. Save and publish the itch.io project

Review as Draft first. When ready to release, choose Public and Save; ensure the uploaded ZIP is visible and freely downloadable. This captured project was already public. Publication on itch.io still does not create an IconPress catalog listing.

![Save and publish the itch.io project](screenshots/35-itch-project-full.png)

## 10. Return to the portal and fill from the hosted ZIP

Enter the exact public project URL and full uploaded ZIP filename. Choose Fill from uploaded ZIP. The live Dogs example returned a success message and restored its title and keywords from community-draft.json. This reads hosted metadata; it does not post the listing.

![Return to the portal and fill from the hosted ZIP](screenshots/36-community-fill-from-zip.png)

## 11. Confirm rights and choose Post to Community

Review title, creator, URL, ZIP and keywords. Confirm the rights/CC0 checkbox, then choose Post to Community when you intend to publish. The screenshot leaves the checkbox unchecked because this capture did not create another listing. Existing visible listings below are the published end-state examples.

![Confirm rights and choose Post to Community](screenshots/36-community-fill-from-zip.png)

## 12. Check the public license record

A visible listing links to a public record containing the creator, exact filename, ZIP SHA-256 and artwork SHA-256. This existing Dogs record demonstrates the result of a successful post. Keep the hashes to identify the downloaded revision.

![Check the public license record](screenshots/37-community-public-license.png)

## 13. Handle browser security checks manually

itch.io may show this security-verification page when opening a public page or a new-project form. Wait for it to finish or complete the human check yourself. This capture did not bypass the check. Browser checks and file-picker access are separate issues.

![Handle browser security checks manually](screenshots/38-itch-security-check.png)

## Sources and capture notes

Captured in the real IconPress 0.6.0 Windows preview on 2026-12-18. Screenshots are actual application or browser states, not mockups.
Current implementation: src/iconpress/clients/windows and src/iconpress/services. Supporting source documents are in source/.
Workflow and eligibility: docs/COMMUNITY_CATALOG.md. Public exports contain artwork.png, community-provenance.json, LICENSE.txt and community-draft.json.
Desktop export: src/iconpress/clients/windows/export_options.py and services/community_pack.py. Hosted verification: src/iconpress/community_server.
Portal: https://enterpriseevolver-iconpress-community.eastus.cloudapp.azure.com/
Existing hosted example: https://iconpressuser.itch.io/early-20th-century-dogs-playing-billards
Existing public license record: https://enterpriseevolver-iconpress-community.eastus.cloudapp.azure.com/license/c38eb2a587275768da9b02cf868f6eea5752bc951eb066e8fac74c4fd310ec2a
After posting, return to Search Community Creations in IconPress and Refresh. If the publisher and GitHub catalog generations differ, wait for synchronization and retry; a freshness error is not proof the post failed.
If browser automation cannot select a local file, manually choose it in the native picker. The ChatGPT Edge extension may require Allow access to file URLs for its automated file chooser; change that only if you choose to enable it. No Edge setting was changed during this capture.
