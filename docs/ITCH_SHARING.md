# Share a collection on itch.io

Use **Create from scratch → Share on itch.io** after generating an image. Sharing uses the existing result and costs no additional generation credits. The same form can save a single ZIP locally without an itch.io account. For a local ZIP choose a new filename.

## What happens when you share

**Share with people on itch.io** is selected by default. Review the project, public details and CC0 terms. The per-image permission box starts unchecked.

- **Save ZIP & open itch.io** saves the file locally and opens the dashboard. The image has not been uploaded yet. Use **Copy ZIP path**, edit your selected project, choose **Upload files** and paste the path into the file picker. Choose Graphical assets and wait for Success.
- **Upload collection to itch.io** uses Butler when available. An update to an already public project may be visible immediately. Select **Upload in browser** to use the manual route instead.
- **Save ZIP only** makes a local copy without opening a browser or adding a listing.

Review the download and project description, check the AI disclosure, then select Public and Save when ready. Check the download while signed out to confirm public visibility.

## Guided setup for standalone itch.io sharing

After generating an image, open **Share on itch.io > Project help**. Choose any tab to skip completed steps. The guide opens links in your default browser when you click. Complete sign-in and any account verification in your browser.

1. [Register on itch.io](https://itch.io/register) and choose the option to distribute content, or sign in with an existing account.
2. Verify the email before uploading. For repeated human checks, keep the same browser profile open and check that JavaScript and cookies work on itch.io. See [Cloudflare challenge help](https://developers.cloudflare.com/cloudflare-challenges/challenge-types/challenge-pages/resolve-challenge/) or [itch.io support](https://itch.io/support).
3. Save a draft on your dashboard. In the guide opened from Share, paste the public project address without private keys and click **Use this project**. This fills the form without uploading.
4. For a first upload, use **Save ZIP & open itch.io** and upload the file as Graphical assets on the dashboard. For repeated updates, follow the Butler steps below. Review the draft before making it public.

## Fill the form faster

- Choose an existing **itch.io project** from the drop-down or paste its public URL. IconPress suggests the account handle for a blank public name. Edit it and click **Remember** to save the pair. Successful uploads and ZIP saves with a valid project also remember it. The picker stores up to 100 recent projects on this PC, including the last project from the older settings format. It does not sign into your account or fetch your online project list. Use **Project help > Open dashboard** to find a project you haven't saved.
- The starter title uses up to six common visual words from the prompt, matched locally against a fixed vocabulary. If none match, it uses a short image fingerprint. Review the public title before sharing.
- **Save ZIP & open itch.io** works without Butler. Upload the resulting file through your itch.io dashboard. **Direct upload setup** explains how to get Butler and select the local file. IconPress checks the saved selection and the active version in the [itch desktop app](https://itch.io/docs/butler/installing). It does not bundle, download or run Butler during detection. Finding it does not verify sign-in. Click **Direct upload setup** to review or change the selected program before publishing.

## Set up once

1. From the [itch.io dashboard](https://itch.io/dashboard), create a free downloadable asset pack. Pick a public handle and a project URL. Add a cover, sample artwork and a description. Start in Draft while you check the files.
2. Complete **AI Disclosure** for generated graphics. Describe the human curation, disclose the generator, add a CC0 tag and link the [CC0 dedication](https://creativecommons.org/publicdomain/zero/1.0/). Review [itch.io’s quality rules](https://itch.io/docs/creators/quality-guidelines) and [publisher terms](https://itch.io/docs/legal/terms). Select distinctive, useful artwork. Avoid bulk posting and near duplicates.
3. Follow the [official Butler setup](https://itch.io/docs/butler/installing). Extract the Windows download, open PowerShell in its folder and run ` .\butler.exe login` to authorize your itch.io account. Use the same Windows account as IconPress. Butler manages authentication.
4. In the share form, enter a title and public name or alias, choose the project and review the selected butler.exe in upload setup. Review the preview and rights statement. If you agree, check the CC0 box and click **Upload collection to itch.io**. After Butler accepts the upload, use **View project** and the dashboard to check processing, download the pack and set the project to Public when ready. Project visibility, pricing, AI disclosure, screenshots and page text are managed on itch.io.
5. For each later addition, enter a title, confirm CC0 for that image and publish. The previous credit, URL and Butler path are filled in. Review them before publishing.

## Public name and license

Enter the name you want people to see after **Shared by**, such as your itch.io username or an alias. This is optional credit for people reusing the work. The name is required to create the pack. Avoid private information.

Only a current AI image generated from text through Create from scratch gets a proposed CC0 notice in Share. **Copy license** copies that wording to paste into the project description. It does not change the itch.io page, publish the image or accept the dedication. Confirm permission separately for each image before saving or uploading. The ZIP includes the same wording in CREDITS.txt. Existing edits and imported images do not receive this proposal.

## Example page copy

**Against All Odds · A collection of playful animal icons**

Curated by [your public name]. These AI illustrations were generated from text with IconPress using [provider/model]. Download the PNGs to use or remix, including commercially. I dedicate any copyright and related rights I hold in these contributions under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). Credit is optional. If you make something with these, I’d love to see it in the comments.

## What gets shared

Each download includes full-size PNGs with source metadata removed and CREDITS.txt with each title, contributor, provider, reported model when available, SHA-256 and CC0 notice. Raw prompts and provider request IDs are excluded. Any prompt words you choose as your title become public with the download. Review visible details in the image itself. The dedication is permanent and covers only rights you can grant. IconPress does not verify third-party rights. Search results and edits of existing images are excluded.

## Managing the collection

Keep a backup of `%LOCALAPPDATA%\IconPress\itch`. It contains settings and a SQLite collection per project, including images and public credits. [Butler push](https://itch.io/docs/butler/pushing) updates a dedicated channel with the full local collection, up to 250 images or 400 MB of PNGs. Use one PC per collection. A fresh installation without the database creates a new channel. Do not edit that channel separately or remove a remote image and expect the local collection to change. There is no remote sync or removal tool in this preview.

If the upload times out or the app closes during a push, check the dashboard before retrying. A server update can succeed even if local confirmation failed. Check your login and project URL. A successful push does not confirm that processing is complete or the page is public.

## Bundled catalog in older builds

Choose **Search  Community Creations  (itch.io)** beside **Create from scratch**. If you typed a description, the window starts with those words. Choose **Show all** to browse. Try **dog playing poker**, **handstand** or **IconPressUser** to find *Against All Odds*. The search matches all words across title, creator and keywords, ignoring punctuation, word order and case. It runs locally without an API key. Select **Open on itch.io** to see the artwork, check current terms and download from the creator.

The Community catalog ships with this release. It does not crawl itch.io, index arbitrary project tags or check whether a page is still public. Listings are discovery links. A creator's CC0 claim cannot unlock advisor editing, previews or export.

### Add a listing

In Share on itch.io, leave **Share with people on itch.io** selected and review 1 to 12 comma-separated keywords (40 characters each). Choose or enter the itch.io project URL. After saving the ZIP or a successful Butler upload, reopen Community. **This PC** identifies a local listing. A ZIP still needs uploading, and the project must be made public separately. Local metadata lives under %LOCALAPPDATA%\IconPress\itch\community. Reusing the same project, title and creator updates that listing.

Once the project is public, select the local entry and choose **Save listing for review**. Choose a new JSON filename. Review the title, creator, URL, keywords and license, then send the file to the catalog maintainer for consideration. No automatic submission occurs. The JSON contains no artwork, prompt or provider settings.

### Maintainer review

Check the public project URL, credits, AI disclosure, downloadable item, creator consent and CC0 statement for that specific image. Review keywords for relevance and personal information. Add the reviewed JSON object to the array in [community.json](../src/iconevolver/services/community.json) and run the Community tests before distributing a new build. Keep project, title and creator combinations unique. Remove stale or withdrawn links in subsequent builds. Older offline copies retain their bundled entries.

The steps above describe the older bundled catalog. In builds with the [shared Community catalog](COMMUNITY_CATALOG.md), Community is off until the Windows user opts in. **Share to Community** uses the configured publisher. **Share on itch.io** saves a ZIP or uploads to the creator's own itch.io project.
