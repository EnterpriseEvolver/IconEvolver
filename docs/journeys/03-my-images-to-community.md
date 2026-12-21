# From My Images to the public Community catalog

This journey separates five states: saved locally, Community ZIP prepared, ZIP hosted on itch.io, listing posted to IconEvolver Community, and catalog refreshed in the desktop. Saving locally or uploading to itch.io alone does not create a Community listing.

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
11. Read the Community rules and public report notice
12. Confirm rights and choose Post to Community
13. Check the public license record
14. Handle browser security checks manually

Updated 21 December 2026. Screens showing IconEvolver 0.7.2 and actual third-party pages illustrate the workflow. Detailed steps without current captures are provided as text.
The Winter Cabin was previously saved and exported locally. The existing Dogs playing Billards listing linked below illustrates successful publication.
Private drafts lack the required public provenance. Brand assets are blocked from Community. Text-only creations and exact reverified Commons CC0 1.0 remixes use the Community export path.
The portal may suggest the last used itch.io project. In this capture it suggested the Dogs project for Winter Cabin. Verify the URL and choose the matching project; do not trust the suggestion blindly.

## 1. Select the saved image

Open My Images and select the Winter Cabin Community artwork entry. This label means the export workflow is available, not that the artwork is public. Click Copy to Community.

Current capture: IconEvolver 0.7.2, Windows, 19 December 2026. No paid request made during this refresh.

![Select the saved image](screenshots/current-072-community-selection.jpg)

## 2. Review public title and keywords

These fields will be placed in the ZIP as community-draft.json. Correct the title and comma-separated keywords before clicking OK. Do not include private information.

Current capture: IconEvolver 0.7.2, Windows, 19 December 2026. No paid request made during this refresh.

![Review public title and keywords](screenshots/current-072-community-details.jpg)

## 3. Read the CC0 dedication

The dialog explains copying, modification and sharing, including commercial use without credit, while third-party rights may remain. Only accept when you have the rights and intend that release. Choose No to cancel. The documentation example proceeded to a local ZIP. The 19 December refresh stopped at this confirmation; the earlier example created a local ZIP.

Current capture: IconEvolver 0.7.2, Windows, 19 December 2026. No paid request made during this refresh.

![Read the CC0 dedication](screenshots/current-072-community-consent.jpg)

## 4. Save the ZIP with its title and revision

Keep the title slug and revision suffix in the filename. The actual file here is Journey-Demo-Winter-Cabin-d1ed611f.zip. Choose Save. A new revision should use a new filename.



## 5. Review the prefilled Community portal

The app opens the portal with title, creator, filename and keywords. Sign in with itch.io if needed. The suggested project URL is an older Dogs project: replace it with the project that actually hosts your ZIP. This form is not a file upload screen. The portal pictured is the current IconEvolver hostname after OAuth sign-in.

Current browser capture: 19 December 2026, after coordinated DNS/TLS/OAuth migration.

![Review the prefilled Community portal](screenshots/current-072-portal-owner.jpg)

## 6. Set up the matching itch.io asset project

From the portal upload link, open the itch.io dashboard and create or edit the matching project. Use a descriptive title, Game assets and Downloadable. The existing published Dogs example is available from the source links; the Winter Cabin was not publicly hosted.



## 7. Choose free access and upload the exact ZIP

Use No payments for a free project. Click Upload files, select the Community ZIP on your PC, and verify the complete filename after upload. Keep Hide this file unchecked. The previously documented uploaded file belongs to the existing Dogs project. Its file-type dropdown was captured as Executable; for artwork, choose the appropriate graphical-assets classification when setting up your project.



## 8. Complete description, tags and AI disclosure

Explain the artwork, rights and use. Disclose generative AI and select Graphics for AI-created artwork. The earlier documented example showed the existing project's Yes and Graphics settings. Do not claim human photography for generated images.



## 9. Save and publish the itch.io project

Review as Draft first. When ready to release, choose Public and Save; ensure the uploaded ZIP is visible and freely downloadable. This captured project was already public. Publication on itch.io still does not create an IconEvolver catalog listing.



## 10. Return to the portal and fill from the hosted ZIP

Enter the exact public project URL and full uploaded ZIP filename. Choose Fill from uploaded ZIP. The live Dogs example returned a success message and restored its title and keywords from community-draft.json. This reads hosted metadata; it does not post the listing.



## 11. Read the Community rules and public report notice

Public Community content excludes nudity, sexually explicit content and graphic real-world violence. Reports are public text-only GitHub issues. Review is manual; hiding does not recall downloads or a valid CC0 dedication.

Current browser capture: 19 December 2026, new HTTPS hostname.

![Read the Community rules and public report notice](screenshots/current-072-community-rules.jpg)

## 12. Confirm rights and choose Post to Community

Review title, creator, URL, ZIP and keywords. Confirm the rights/CC0 checkbox, then choose Post to Community when you intend to publish. The earlier documented example left the checkbox unchecked because this capture did not create another listing. The existing published example is linked in the sources.



## 13. Check the public license record

A visible listing links to a public record containing the creator, exact filename, ZIP SHA-256 and artwork SHA-256. This existing Dogs record demonstrates the result of a successful post. Keep the hashes to identify the downloaded revision.



## 14. Handle browser security checks manually

itch.io may show this security-verification page when opening a public page or a new-project form. Wait for it to finish or complete the human check yourself. This capture did not bypass the check. Browser checks and file-picker access are separate issues.



## Sources and capture notes

Current implementation: src/iconevolver/clients/windows and src/iconevolver/services. Supporting source documents are in source/.
Workflow and eligibility: docs/COMMUNITY_CATALOG.md. Public exports contain artwork.png, community-provenance.json, LICENSE.txt and community-draft.json.
Desktop export: src/iconevolver/clients/windows/export_options.py and services/community_pack.py. Hosted verification: src/iconevolver/community_server.
Portal: https://enterpriseevolver-iconevolver-community.eastus.cloudapp.azure.com/
Existing hosted example: https://iconevolveruser.itch.io/early-20th-century-dogs-playing-billards
Existing public license record: https://enterpriseevolver-iconevolver-community.eastus.cloudapp.azure.com/license/c38eb2a587275768da9b02cf868f6eea5752bc951eb066e8fac74c4fd310ec2a
After posting, return to Search Community Creations in IconEvolver and Refresh. If the publisher and GitHub catalog generations differ, wait for synchronization and retry; a freshness error is not proof the post failed.
