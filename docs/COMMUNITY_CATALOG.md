# Shared Community catalog

See the [administrator guide](COMMUNITY_ADMIN_GUIDE.md) for pilot status, deployment, ongoing operations, recovery and the local file inventory.

Community is off by default in IconPress. Opt in to browse from the desktop, or visit the public Community portal directly in a browser. To post, save a Community ZIP from a text-only creation or an exact, reverified Wikimedia Commons CC0 1.0 remix. Upload the ZIP as a free, visible file on a published itch.io project. Open the portal, sign in with itch.io, enter the project URL, ZIP filename and listing details, and confirm the CC0 dedication. The publisher reads the ZIP from itch.io, verifies the archive, and adds the listing automatically.

Choose **Save to Community** in the editor to save a ZIP from an eligible generated image or Commons CC0 edit. To export later, choose **Save to My Images** and use **Copy to Community** on the saved artwork. Both paths ask you to confirm the CC0 terms and choose where to save the ZIP. Private drafts do not carry the required provenance. The local ZIP export works without opting into Community browsing, and Commons remixes are reverified when exported. Upload and posting are separate actions.

Both export paths let you review the public title and keywords before saving. The ZIP filename includes the title and a short revision suffix. Inside the ZIP, `community-draft.json` holds the title and keywords. IconPress suggests keywords from the image name and available search or generation terms. Older My Images entries can use their saved title.

With Community enabled, IconPress opens the portal with the same title, ZIP filename and keywords. The signed-in portal suggests a public creator name and an existing free public itch.io project when it can identify one. It provides a link for the itch.io upload. If you reopen the Community portal later, enter the itch.io project URL and exact ZIP filename and choose **Fill from uploaded ZIP** to recover the title and keywords. Review the fields and confirm CC0 before posting. The publisher needs this update to accept ZIPs containing `community-draft.json`. Existing Community ZIPs still work.

Use **Save as Brand Asset** for a logo you are keeping out of Community. Enter the brand and owner, check the source terms and optionally confirm the TM claim. The app writes a trademark notice and blocks Community export for the exact saved artwork on that Windows profile, including any earlier copies in My Images. This does not withdraw existing posts or undo a CC0 dedication.

The catalog contains the project link, public listing details, ZIP and artwork SHA-256 checksums, and the license and source fields shown on the public license page. For Commons remixes, the page includes the exact source page revision and original media hash. The ZIP contains a matching notice. Text-only origins and the contributor's right to dedicate the artwork are contributor declarations. The publisher verifies the Commons source claim and the bytes of the upload at posting time. A project editor can change or remove an itch.io upload later. Use a new filename to share a new revision and compare the downloaded ZIP's SHA-256 with the listing before reuse.

A contributor can withdraw their own listing. A moderator or the catalog owner can hide and restore listings with a recorded reason. A withdrawal stays withdrawn. The owner can grant and revoke moderator access by numeric itch.io account ID. Each person can see their ID by signing into the portal. The owner ID comes from server configuration. Moderator assignments, ownership and the audit log live in SQLite. Session tokens stay in server process memory and expire after seven days or when the service restarts.

Removal takes effect immediately on the portal and on the next successful desktop refresh. If GitHub is behind the publisher, the desktop shows the catalog as unavailable until it catches up. Hiding a listing takes it out of current catalog results and disables its public license page. The uploader controls the ZIP on itch.io, and prior GitHub commits and downloaded copies may remain accessible.

## Opt in on Windows

For manual setup or a future installer, write the following UTF-8 JSON file to `%LOCALAPPDATA%\IconPress\community.json` for the person running IconPress. Replace both example URLs with the endpoints from the same deployment.

```json
{
  "enabled": true,
  "portal": "https://community.example.com",
  "catalog": "https://raw.githubusercontent.com/OWNER/REPO/main/catalog.json"
}
```

Use an unchecked **Enable IconPress Community** option in the installer. An unchecked choice writes `{"enabled": false}` to this file. The app reads the file at startup. A missing file, a declined choice, or invalid or incomplete settings keep Community browsing and its requests disabled. Restart IconPress after changing the file. The file holds public endpoints. The hosted publisher has its own configuration and activation flag. The standalone Share on itch.io action can still save a ZIP or upload directly to a creator's own project.

## Set up the publisher

1. Create a separate public GitHub repository dedicated to catalog data. Initialize its target branch with a README. Install a GitHub App on that repository alone with repository Contents read/write access. Keep its RSA private key in the host's private secret store. The publisher requests an installation token scoped to this repository and writes only catalog.json. Use the publisher as the sole writer of that file.
2. Register an itch.io OAuth application and configure its redirect URI to the portal's HTTPS origin followed by /oauth/callback. The portal uses the authorization code flow with PKCE and requests profile:me, profile:games and game:view:uploads. Creator uploads are handled through itch.io's web UI for this workflow.
3. Install the locked community extra with `uv sync --extra community`. Configure the server environment below and make `src` importable from the checkout. Mount `iconpress.community_server.__main__.create_app` as a WSGI factory behind HTTPS at the configured origin, with one worker process and persistent, private local disk. Set `ICONPRESS_COMMUNITY_SERVER_ENABLED=1` when ready to activate the publisher and its sync command. Without opt-in, both entry points stop before loading keys or opening the database. Limit request size and apply rate limits on the login and posting routes at the proxy. Exclude callback query strings, cookies and authorization headers from request logs. Back up SQLite using its backup facility so the database and catalog generation can be recovered together.
4. Run python -m iconpress.community_server sync under the same configuration to seed the empty catalog and schedule that command to retry failed updates, for example once per minute. The command publishes only pending catalog generations. Run from an environment where src is importable, such as one with PYTHONPATH=src.
5. Use the Windows opt-in file above to point a Community-capable IconPress build at this HTTPS origin and its raw GitHub catalog. The desktop refreshes when opened, on demand, and once per minute while open. The signed Preview 2 release predates the shared catalog implementation.

| Variable | Value |
|---|---|
| ICONPRESS_COMMUNITY_SERVER_ENABLED | Set to `1` in the hosted publisher and sync job environments to opt in |
| ICONPRESS_COMMUNITY_IDENTITY_ONLY | Optional `1` for first-time setup. Sign-in requests only the account profile and posting and moderation stay disabled |
| ICONPRESS_COMMUNITY_PORTAL | HTTPS portal origin, also used in the Windows opt-in file |
| ICONPRESS_COMMUNITY_REPO | Dedicated GitHub OWNER/REPO |
| ICONPRESS_COMMUNITY_BRANCH | Initialized target branch, such as main |
| ICONPRESS_COMMUNITY_DB | Absolute path to the private SQLite database |
| ICONPRESS_COMMUNITY_OWNER_ID | Catalog owner's authenticated numeric itch.io account ID, required for posting and moderation |
| ICONPRESS_COMMUNITY_ITCH_CLIENT_ID | Registered itch.io OAuth client ID |
| ICONPRESS_COMMUNITY_GITHUB_APP_ID | GitHub App ID |
| ICONPRESS_COMMUNITY_GITHUB_INSTALLATION_ID | GitHub App installation ID |
| ICONPRESS_COMMUNITY_GITHUB_KEY_PATH | Absolute path to the mounted GitHub App private key |

Before launch, confirm a live OAuth round trip and upload retrieval with a free public itch.io project. The adapter accepts a directly served archive or a redirect to an HTTPS subdomain of itch.zone, and sends the OAuth bearer token only to api.itch.io. Verify that an anonymous visitor can download the file and that its checksum matches. Confirm posting from one account, refreshing on a second install, and hiding with a separately assigned moderator. Review the [Community threat model](COMMUNITY_THREAT_MODEL.md) for deployment controls and open decisions.

Provider references are [itch.io OAuth](https://itch.io/docs/api/oauth), [itch.io server API](https://itch.io/docs/api/serverside), and [GitHub App installation tokens](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-an-installation-access-token-for-a-github-app).

## Azure pilot

Use one Ubuntu Linux VM with Trusted Launch, a 32 GB Standard SSD managed disk and a Standard public IP. For the East US pilot, `Standard_B2ats_v2` and `Standard_B2ts_v2` are the two low-cost candidates. Check quota for the VM family before provisioning. Put the VM in a dedicated resource group. Allow TCP 80 for certificate issuance and HTTPS redirection and TCP 443 for the publisher. Administer it through Azure Run Command with access limited to the subscription operator. The Windows desktop stays outbound-only.

Run `python deploy/community/package_azure.py HOST build/community-deploy` to produce a credential-free deployment script for the VM's assigned DNS name. Run the resulting `install-azure.sh` through Azure Run Command. It installs the locked publisher, configures Nginx and a renewing HTTPS certificate, and places Gunicorn on loopback. The publisher and sync timer stay disabled until activation.

Register the exact itch.io HTTPS callback and install a private GitHub App on the catalog repository alone. Run `deploy/community/activate-azure.sh` with the public setup fields shown in the script. Convey the base64 GitHub App key using Azure Managed Run Command's protected parameters. Keep it out of the deployment bundle, public command content, and console output. The key on disk is readable by root, and systemd passes it to the publisher and sync service as a credential.

For first-time setup, leave `ICONPRESS_OWNER_ID` empty. The portal will accept profile-only itch.io sign-in and display the authenticated account number. Confirm the account number, then rerun activation with that ID. Activation seeds the catalog through the restricted GitHub App and restarts the publisher. Keep the SQLite database on the VM's persistent disk and use SQLite's online backup command to copy it to private storage before repairs or migration. [Azure Managed Run Command protected parameters](https://learn.microsoft.com/en-us/azure/virtual-machines/linux/run-command-managed)
