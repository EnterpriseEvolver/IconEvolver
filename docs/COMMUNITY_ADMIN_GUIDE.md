# IconEvolver Community administrator guide

**December 19, 2026 checkpoint:** the existing itch.io account was renamed to
IconEvolverUser with owner approval; all six projects remain (five published, one
draft). The two live catalog records now use the new mutable creator label and
URLs, with ownership/provenance unchanged. Portal and GitHub catalog agree at
generation **4**. Server-only Community rules/reporting deployment is documented
below; older checkpoint tables remain historical.

Current endpoints (December 19 cutover): https://enterpriseevolver-iconevolver-community.eastus.cloudapp.azure.com and `EnterpriseEvolver/IconEvolver-Community`. Existing OAuth application 3173/client ID, owner, data and service paths are retained. HTTPS and owner sign-in passed; catalog generation 4/two listings retained. Private origin backup: `/var/backups/iconevolver-origin-20261219T181930Z`. Older checkpoint tables below are historical.

## Hosted trademark retrieval

**December 21, 2026 checkpoint.** The existing East US VM now also hosts the Trademark Advisor retrieval gateway. No additional Azure hosting resource or Pinecone plan upgrade was needed. The updated desktop uses HTTPS without a Pinecone key. Optional AI answer generation still uses BYOK on the desktop. The public endpoints are `/api/trademark/v1/health` (GET) and `/api/trademark/v1/search` (POST JSON with a single `question` field, at most 2,000 characters). Health checks establish that the gateway is running. A search also exercises Pinecone. The unchanged Community OAuth and listing routes use the existing publisher.

| Component | Administration |
| --- | --- |
| Azure VM | `iconpress-community-vm` in `iconpress-community-pilot`, East US. Use Azure Run Command. Public inbound TCP 80/443 only. |
| Retrieval process | `iconevolver-trademark.service`, separate unprivileged service account, Gunicorn on `127.0.0.1:8082`, source in `/opt/iconevolver-trademark/src`. Publisher remains on port 8081. |
| HTTPS and limits | Nginx snippet `/etc/nginx/snippets/iconevolver-trademark.conf`, rate zone `/etc/nginx/conf.d/iconevolver-trademark-limits.conf`. Six requests/minute per IP with burst 3, plus 100 upstream search attempts per UTC day across all users. |
| Persistent usage | `/var/lib/iconevolver-trademark/usage.sqlite3`, updated atomically. The UTC calendar day resets the shared allowance. |
| Pinecone | Existing `iconevolver-trademark` index, namespace `uspto-guidance-v1`. Ingestion and management remain administrator operations. |
| Credential | Root-owned mode 0600 `/etc/iconevolver-trademark/pinecone-key`, loaded with systemd `LoadCredential`. Fixed index host in `/etc/iconevolver-trademark/retrieval.env`. The existing admin key remains in Windows Credential Manager as `IconEvolver.trademark/pinecone`. No new local secret file was created. |

The public gateway accepts only bounded question text and returns up to five passages from allowlisted USPTO sources. It exposes no ingestion, arbitrary index selection or other Pinecone operations. Request bodies and API keys are excluded from application logs. The service rejects queries when its daily allowance is exhausted. HTTP 429 can also indicate the short per-IP limit. Wait for the applicable limit to reset. There is no direct Pinecone fallback in the desktop. Starter currently offers only full-project API keys in the console. When scoped keys become available, rotate to a dedicated retrieval-only credential. Monitor the Pinecone usage dashboard and the Azure subscription budget. The public pilot is shared and can exhaust its daily allowance under heavy use.

### Deploy or rotate the key

From the repo, with the Azure CLI signed into the existing subscription and the owner's Pinecone administrator credential saved locally, run:

```powershell
python deploy/community/deploy_trademark.py --azure-cli build/azure-cli-2.94.1-x64/bin/az.cmd
```

The script finds the existing index host and sends the deployment through Azure Managed Run Command protected parameters. Keep the credential out of shell arguments, repo and ticket/chat text. For rotation, update the saved administrator credential through the local masked CLI setup, run the deployment and verify a search before revoking the previous key in Pinecone. The installer backs up the prior Nginx site in `/etc/iconevolver-trademark/community-nginx.*`, validates configuration and reloads Nginx. It restarts the retrieval service; the separate publisher continues to handle publishing.

### Verify and troubleshoot

Trademark Advisor shows the remaining percentage and count of the shared daily
allowance when opened and after each retrieval attempt. Refresh allowance uses
the health endpoint without consuming a Pinecone search. Both health and search
return an `allowance` object with `limit` and `remaining` counts (including daily
limit responses and upstream failures when the counter is readable). The health
endpoint still shares the Nginx per-IP request limit. All counts are snapshots for
the UTC calendar day and may change as other users search.

```powershell
$base = 'https://enterpriseevolver-iconevolver-community.eastus.cloudapp.azure.com'
Invoke-RestMethod "$base/api/trademark/v1/health"
Invoke-RestMethod "$base/api/trademark/v1/search" -Method Post -ContentType 'application/json' -Body '{"question":"What is a trademark specimen?"}'
Invoke-RestMethod "$base/catalog-generation"
```

Expected: health status `ok`, a JSON response with USPTO passages, and the current Community catalog generation (4 at deployment). The search uses the daily allowance. If retrieval fails, use Azure Run Command to check `systemctl is-active iconevolver-trademark.service iconpress-community.service nginx`, `nginx -t`, and `journalctl -u iconevolver-trademark.service --no-pager -n 50`. Review Pinecone availability and quota before rotating credentials. Avoid dumping environment or credential files into Run Command output. If the gateway needs temporary shutdown, `systemctl stop iconevolver-trademark.service` leaves the publisher running. Restart it with `systemctl start iconevolver-trademark.service`. To remove its public routing, restore the previous site configuration from the matching backup and validate with `nginx -t` before reloading. Review subsequent publisher changes before restoring a historical backup.

Live acceptance returned five passages from the hosted desktop search with no client key. [Screenshot](screenshots/trademark-hosted/live-retrieval.jpg). The existing catalog-generation and rules routes returned HTTP 200. See the [current architecture diagram](diagrams/IconEvolver-hosted-architecture.pdf).

## Community content rules and reports

Public Community artwork, listing text and the linked Community download must not
contain nudity, sexually explicit material or graphic real-world violence. This
policy was explicitly approved by the owner on December 19. Contributors must
separately confirm the rules when posting; the server rejects missing confirmation
before fetching the upload. The rules are at `/rules`, linked from portal pages.
This policy does not change source-license eligibility or claim automated screening.

The Report Community content link opens a **public GitHub issue** on the existing
IconEvolver support repository and requires a GitHub account. Ask for the listing
URL/ID and a text explanation only; do not request image attachments, private
details, credentials or API keys. Review manually using the existing hide/restore
controls and record a reason. No response-time guarantee or private report channel
is implemented. Hiding affects the current catalog after refresh; remove an itch.io
upload separately if authorized. Prior downloads/history and valid CC0 rights
cannot be recalled. A visible record does not establish human content review.

**December 18, 2026 migration checkpoint:** the publisher now runs the tested
`iconevolver` Python package and displays **IconEvolver Community** over verified
HTTPS. Catalog generation remains **3**, with the two previously published listings.
The older setup-state table below is historical and must not be read as current
catalog/sign-in evidence. Resource/service identifiers, DNS and owner registration
remain unchanged pending coordinated cutover. Integrity-verified SQLite backup,
prior source and systemd units are retained in
`/var/backups/iconevolver-rebrand-20261218T214420Z`. See
[migration state](ICONEVOLVER_STORE_MIGRATION.md). No account transfer or new listing
was made during the code update.

**Last reviewed December 17, 2026 Eastern.** This runbook covers the shared Community pilot. The [Community catalog setup](COMMUNITY_CATALOG.md) describes the app configuration and [standalone itch.io sharing](ITCH_SHARING.md) covers creator uploads and Butler.

## Current state and where to manage it

| Component | Where to look | Current state |
| --- | --- | --- |
| Azure subscription and quota | **Azure subscription 1 → Help + support → All support requests** | Microsoft approved case **2612170040000960**. The East US Basv2 family limit is **2 vCPUs**. The billing-account budget named **Budget** is **$35/month**, with its existing 100% actual-cost alert. |
| Azure network | **Resource groups → iconpress-community-pilot** | East US. `iconpress-community-web` allows TCP 80 and 443. Reserved Standard public IP `iconpress-community-address` is attached through `iconpress-community-nic`. |
| Publisher | `https://enterpriseevolver-iconpress-community.eastus.cloudapp.azure.com` | Trusted Launch VM `iconpress-community-vm` and 32 GiB Standard SSD are deployed. Public HTTPS, normal itch.io sign-in and the owner dashboard are verified. Posting and moderation are enabled. Live posting, desktop refresh and moderator behavior still need an acceptance test. |
| itch.io registration | [itch.io account settings](https://itch.io/user/settings) and [Creator Dashboard](https://itch.io/dashboard) | OAuth registration was confirmed with callback `https://enterpriseevolver-iconpress-community.eastus.cloudapp.azure.com/oauth/callback`. Owner sign-in remains untested. |
| Public catalog | [EnterpriseEvolver/IconPress-Community](https://github.com/EnterpriseEvolver/IconPress-Community) | Empty generation 1 was verified. The dedicated private GitHub App installation has Contents read/write access to this repository. |

The publisher handles sign-in, ZIP verification and moderation. itch.io hosts the artwork ZIPs. GitHub hosts the public listing snapshot. SQLite on the VM is the authoritative private state for roles, listings, audit history and pending catalog syncs.

## Bring the pilot online when quota is granted

1. **Confirm Azure can allocate it.** In **Quotas → Compute**, select Azure subscription 1 and East US. Verify at least two available **Standard Basv2 Family vCPUs** and sufficient total regional quota. A quota grant can still leave the exact VM size unavailable at deployment time. Keep any capacity follow-up in the existing case.
2. **Check cost and network before creating.** Use Ubuntu on one regional `Standard_B2ats_v2` VM with Trusted Launch and a 32 GiB Standard SSD OS disk. Reuse the existing resource group, NSG and static IP. Confirm the NIC associates with the intended NSG and public IP, the hostname stays the same, and public inbound access is limited to TCP 80 and 443. Use Azure Run Command for administration. Leave public SSH disabled. Check the estimate against **$14/month in base hosting costs** before proceeding.
3. **Build and install.** From the repository root, run the command below into a fresh staging directory. Use the generated `install-azure.sh` as script content through Azure Run Command. The locked publisher needs Python 3.12 or newer. Use Ubuntu 24.04 for a fresh VM. The current Ubuntu 22.04 pilot uses Python 3.12.16 installed privately under `/opt/iconpress-python`. The bootstrap uses that runtime when present, configures Nginx and certificate renewal, and leaves a fresh publisher disabled. Run Command access can execute code inside the VM, so limit it to trusted operators. [Azure Managed Run Command](https://learn.microsoft.com/en-us/azure/virtual-machines/linux/run-command-managed)

   ```powershell
   python deploy/community/package_azure.py enterpriseevolver-iconpress-community.eastus.cloudapp.azure.com build/community-deploy-next
   ```

4. **Check HTTPS before signing in.** Test from outside the VM. Confirm HTTP redirects to HTTPS except for the ACME challenge path and the browser trusts the certificate for the exact hostname. An app-level response may be unavailable until activation. Check Nginx and the `certbot.timer` on the host.
5. **Activate in profile-only mode.** Run `deploy/community/activate-azure.sh` with the host, catalog repository, itch.io client ID, GitHub App ID and installation ID. Leave `ICONPRESS_OWNER_ID` empty. Use Azure **Managed Run Command protected parameters** for `ICONPRESS_GITHUB_KEY_B64`. The script expects environment variables. Verify that the invocation passes the named Linux parameters to that environment. Disable shell tracing and keep the key out of command source, command-line arguments, debug output and build archives. Base64 is a transport encoding. [Azure protected parameters](https://learn.microsoft.com/en-us/azure/virtual-machines/linux/run-command-managed#protected-parameters)
6. **Verify the owner.** Open the HTTPS portal and have the intended owner sign into itch.io directly. On the profile-only page, confirm the numeric account ID displayed for that account. Rerun activation with the confirmed ID. The script can reuse the existing root-protected key on subsequent runs. Sign in again to authorize the normal Community scopes. Profile-only mode requests `profile:me`. Normal mode also requests `profile:games` and `game:view:uploads`. [itch.io OAuth](https://itch.io/docs/api/oauth)
7. **Run live acceptance before inviting contributors.** Post one approved test ZIP from a free public itch.io project. Verify the download while signed out, check its SHA-256 against the listing, and refresh the catalog from a second Community-capable desktop install. Test a separate moderator hiding a listing and confirm that moderator loses access when revoked. The signed Preview 2 predates the shared catalog. Use a Community-capable build and the Windows opt-in settings in the [catalog guide](COMMUNITY_CATALOG.md#opt-in-on-windows).

## Routine maintenance

| When | In Azure, itch.io or GitHub |
| --- | --- |
| Weekly during the pilot | Open the HTTPS landing page. Check the VM, disk and IP spend in **Cost Management → Cost analysis**, filtered to the pilot resource group. Check disk space, publisher and sync status, and certificate expiry. |
| Before a deployment | Back up SQLite, retain the prior known-good deployment bundle, review dependency changes and test the new bundle offline. Keep the DNS name and callback URI stable. Schedule a window because a publisher restart clears active sessions. |
| After a deployment | Verify HTTPS, sign in and inspect `/catalog-generation`. Its generation should agree with [GitHub's public catalog](https://raw.githubusercontent.com/EnterpriseEvolver/IconPress-Community/main/catalog.json) after sync. Keep GitHub's `catalog.json` under publisher control. |
| When a creator replaces a ZIP | Use a new filename for the revision and verify the public download and its digest again. The publisher checks the ZIP at posting time. itch.io project owners can change or remove uploads later. |
| When handling a report | Hide or restore the listing in the portal with a reason. Contributors can withdraw their own posts. Use the owner account to grant or revoke moderators by numeric itch.io account ID. On successful refresh, hidden items disappear from desktop results. Remove the actual upload separately through itch.io if you control the project. GitHub history and previously downloaded copies may persist. |

Use the itch.io dashboard to manage project visibility, pricing, files, AI disclosure and page text. Keep a Community ZIP free, visible and downloadable while signed out. Community submission is done in the browser portal after upload. Standalone Butler uploads update a creator's project channel and have a separate backup workflow. [itch.io project visibility](https://itch.io/docs/creators/access-control) · [Standalone sharing guide](ITCH_SHARING.md)

### Host checks through Run Command

```bash
systemctl is-active nginx iconpress-community.service iconpress-community-sync.timer certbot.timer
systemctl list-timers iconpress-community-sync.timer certbot.timer
sudo nginx -t
df -h /var/lib/iconpress-community
```

The sync service is a one-shot job, so it can be inactive between successful runs. If the site returns **502**, check the publisher and its loopback listener on `127.0.0.1:8081`. If sign-in fails, check exact callback spelling, the active OAuth client ID and HTTPS trust. If catalog generations differ, check the sync service and GitHub App installation, key and repository permissions. After correcting the cause, run `systemctl start iconpress-community-sync.service` and compare generations again. Review targeted service logs privately. Keep OAuth callback queries, authorization headers, cookies and secrets out of exported logs and support attachments.

### Backups, recovery and key rotation

- **Back up the database.** The live database will be `/var/lib/iconpress-community/catalog.sqlite3`. Use SQLite's online backup API, available through Python's `sqlite3.Connection.backup()`, and copy the backup into access-controlled storage off the VM. Verify that the backup opens and passes `PRAGMA integrity_check`. Back up before updates, moderator changes and recovery work. [SQLite online backup](https://sqlite.org/backup.html)
- **Restore without reviving old listings.** Stop the publisher and sync timer before replacing the database. Restore with the service account ownership and original restrictive file permissions. Compare the database generation with GitHub before restarting sync. If GitHub is ahead, reconcile the catalog and moderation state before serving it. Keep an off-host copy of configuration and protected credentials separately from the SQLite backup.
- **Rotate the GitHub App key.** Generate a replacement, load it via protected parameters, and verify the publisher can authenticate and sync. Then delete the old GitHub App key and handle old copies as sensitive. If a key is exposed, revoke it promptly. Maintain the installation scope on the dedicated catalog repository. On the VM the root-controlled copy is `/etc/iconpress-community/github-app.pem`. The services receive it through systemd credentials. [GitHub App key management](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps)
- **Pause safely.** Deallocating the VM stops compute billing and takes the portal offline. Managed disks and the reserved IP can continue to accrue charges. Keep the IP while this callback is registered. Releasing it may lose the hostname or require re-registration. Azure budget alerts do not shut down resources. [VM billing states](https://learn.microsoft.com/en-us/azure/virtual-machines/states-billing) · [Azure budgets](https://learn.microsoft.com/en-us/azure/cost-management/tutorial-acm-create-budgets)

Microsoft retail rates put the running pilot at **$12.91/month** for the VM, 32 GiB disk and IP at 730 hours. Recheck prices before resizing. The reserved IP accounts for about **$3.65/month**. These estimates exclude variable usage, taxes and the separate Azure support subscription. The billing-account budget sends alerts and does not stop spending.

## What was saved on this PC

| Location | What it contains and what to do with it |
| --- | --- |
| `C:\Users\jonat\.azure\iconpress-community-publisher.private-key.pem` | **Private GitHub App signing key** downloaded during setup. I verified the Windows access list allows your user, Administrators and SYSTEM. It is the key to provision on the VM through protected parameters once quota is granted. Keep the file outside the workspace and shared folders. |
| `D:\git\IconPress\build\community-deploy\azure-admin` and `azure-admin.pub` | Local **private SSH key** and matching public key staged for the VM. I verified the private file's Windows access list is limited to your user, Administrators and SYSTEM. The containing build directory is Git-ignored. Use only the public half if Azure requires an SSH public key to create the VM. Administration is planned through Run Command. |
| `C:\Users\jonat\.azure\` | The Microsoft Azure CLI's normal account profile, MSAL caches and command logs from prior sessions. Treat the cache as credential material. If you need to sign out on this PC, use Azure CLI `az logout` and expect later commands to require sign-in. |
| `D:\git\IconPress\build\azure-cli-2.94.1-x64\` and `build\azure-cli-2.94.1-x64.zip` | Portable Microsoft Azure CLI and its downloaded archive. |
| `D:\git\IconPress\build\community-deploy\` | Contains the credential-free deployment outputs `install-azure.sh`, `publisher.tar.gz` and `requirements.txt`, bootstrap Run Command JSONs, a profile-only activation helper, the prior quota request JSONs, a local catalog smoke-test SQLite database, and the SSH pair noted above. If you share a deployment artifact, use the specific generated bundle. The whole directory also contains private material. |
| `D:\git\IconPress\build\community-qa\` | Isolated Windows QA launcher, synthetic ZIP and test profile. The regular `%LOCALAPPDATA%\IconPress\community.json` was absent when checked. Ordinary local creator collections, if used, live in `%LOCALAPPDATA%\IconPress\itch`. |
| `C:\Users\jonat\.codex\visualizations\2026\12\11\01a26732-910c-7a52-92b7-8535b7b12c67\` | Local copy of `azure-quota-2612170040000960-manual-review.txt`, also uploaded to the private Azure case. The folder also holds `azure-support-2612160040001751-follow-up.txt` from the separate Windows signing case. Those notes contain case context and no identity-document images. |

The publisher's database, service configuration, deployed key and HTTPS certificates will be created on Azure after provisioning. Browser sessions may persist in the signed-in profiles used for setup. This inventory covers items relevant to the Community pilot, its Azure tooling and the associated support work.
