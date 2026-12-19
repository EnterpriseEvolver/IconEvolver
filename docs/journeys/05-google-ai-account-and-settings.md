# Set up a Google AI account and configure IconEvolver

Current IconEvolver screens are followed by the preserved original walkthrough. Follow two connected phases: create or reuse a Google account and prepare its Gemini API project, key and billing; then configure the Google provider, separate text/image models and private key storage in IconEvolver. Finish with separate text and image access checks.

## Journey sequence

1. Open the current IconEvolver AI settings
2. Review privacy before configuring a provider
3. Create or reuse your Google account
4. Finish account verification yourself
5. Open Google AI Studio with that account
6. Choose the API project
7. Create or reuse the project API key
8. Set up billing if your chosen model requires it
9. Check credits and spending before generation
10. Open AI settings in IconPress
11. Select Google and the intent model
12. Paste the key and choose storage
13. Configure the separate Google image model
14. Apply settings without sending a paid request
15. Verify text access with a small request
16. Verify image access separately and troubleshoot

Updated 19 December 2026. Current IconEvolver 0.7.2 captures precede preserved historical screenshots. The account is IconEvolverUser; the catalog repository is IconEvolver-Community. The new HTTPS portal and existing OAuth client callback are live, and owner sign-in was verified. Historical screenshots retain their original hostname and branding.
Capture date: 18 December 2026. Real Google browser pages and the IconPress 0.6.2 source app were used. Blank key fields are intentional. No account, API key or payment was created or changed.
The first signup form is captured; subsequent identity, verification and terms steps are described from Google's official instructions. Billing screenshots use public documentation. The final image is an explicitly reused successful capture from journey 2.

## 1. Open the current IconEvolver AI settings

Reasoning and image-generation models are configured separately. Provider keys are masked; use session storage or explicitly choose the Windows credential vault. This refresh creates no account, key or billing arrangement.

Current capture: IconEvolver 0.7.2, Windows, 19 December 2026. No paid request made during this refresh.

![Open the current IconEvolver AI settings](screenshots/current-072-ai-settings.jpg)

## 2. Review privacy before configuring a provider

The offline notice explains what selected AI operations send. Viewing the notice makes no provider request. Account verification, terms, payments and new key entry remain owner-controlled steps.

Current capture: IconEvolver 0.7.2, Windows, 19 December 2026. No paid request made during this refresh.

![Review privacy before configuring a provider](screenshots/current-072-privacy.jpg)

## 3. Create or reuse your Google account

If you already use Gmail or another Google service, sign in with that account. Otherwise open https://accounts.google.com/signup and enter your real name. The screenshot is the actual first signup page; this documentation did not create an account.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Create or reuse your Google account](screenshots/60-google-create-account.png)

## 4. Finish account verification yourself

Continue through Google's prompts: birthday and other basic information, a Gmail address or an existing email address, password creation and any requested email/phone verification. Review the terms yourself and complete signup. The picture repeats the entry page; later identity/password screens were not captured. Never put your Google password into IconPress.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Finish account verification yourself](screenshots/60-google-create-account.png)

## 5. Open Google AI Studio with that account

Visit https://aistudio.google.com/welcome and choose Get started or Get an API key. Sign in, check the intended Google account and review any AI Studio terms yourself. IconPress uses an API key rather than signing into your Google account inside the app.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Open Google AI Studio with that account](screenshots/61-google-ai-studio.png)

## 6. Choose the API project

Open https://aistudio.google.com/api-keys. New AI Studio users may receive a default project and key after accepting the terms. Existing Cloud users may need to use Projects and Import projects. The screenshot shows an existing account with two masked keys and a paid project; your new account may look different.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Choose the API project](screenshots/62-google-api-keys.png)

## 7. Create or reuse the project API key

Reuse a suitable existing key, or choose Create API key. Give the key a recognizable name and select the intended imported project, then create it yourself. Keep Google's generated restrictions. Copy the key privately using Copy API key; never paste it into a prompt, chat or this guide. This screenshot stops at the creation dialog: no new key was created.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Create or reuse the project API key](screenshots/63-google-create-key.png)

## 8. Set up billing if your chosen model requires it

In AI Studio API keys or Projects, find the intended project and choose Set up billing. Select/create its billing account, then complete Google's country, terms, contact and payment steps yourself. The screenshot shows Google's public instructions instead of private payment information. Free-tier availability depends on the chosen model; paid image generation is a separate choice.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Set up billing if your chosen model requires it](screenshots/64-google-billing-instructions.png)

## 9. Check credits and spending before generation

For a Prepay account, follow Google's displayed purchase requirements and confirm a usable balance. Review Spend and any project cap, plus auto-reload settings. Reporting delays can allow overages. Check eligibility of course/promotional credits with Google; OpenAI credits do not fund this Google key. No purchase or billing setting was changed for this guide.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Check credits and spending before generation](screenshots/65-google-prepay-guidance.png)

## 10. Open AI settings in IconPress

Return to IconPress and click AI settings beside Search with AI. The settings cover optional AI keyword interpretation and a separate Google image model. Ordinary Find & modify keyword search and local image adjustments do not need an AI key.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Open AI settings in IconPress](screenshots/66-ai-settings-entry.jpg)

## 11. Select Google and the intent model

Set Provider to google. Intent model ID is for text interpretation used by Search with AI. Choose an exact available text model ID with function calling; the screenshot shows gemini-4-hydrogen as the app's suggestion, not a live account entitlement. Use the model guide and pricing links to check access. The right-hand guide has Back/Next step navigation.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Select Google and the intent model](screenshots/67-ai-settings-access.jpg)

## 12. Paste the key and choose storage

Paste your API key only into the masked API key field. Leave Save this key in Windows Credential Manager unchecked for session use; check it only if you want persistent storage on this Windows profile. Blank fields deliberately keep secrets out of these captures. A blank field on later visits can reuse a session, environment or saved Windows key.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Paste the key and choose storage](screenshots/68-ai-settings-key-guide.jpg)

## 13. Configure the separate Google image model

Google image editing has its own model field. This captured build suggests gemini-nano-banana-3; the earlier creation journey used that exact model successfully. Its API model ID belongs here, not in Intent model ID. With Google as Provider, fill one Google key field or use the same key in both. If you use another text provider, the lower Google image API key field supplies the image credential separately.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Configure the separate Google image model](screenshots/69-ai-settings-models.jpg)

## 14. Apply settings without sending a paid request

Click Apply settings after entering your values. It configures the session and optional credential storage; it does not contact Google to prove model access. Reopen AI settings to inspect it. Forget saved key removes the selected provider's saved/session key; environment keys must be removed separately. This capture shows the pre-apply screen; no credential was entered or replaced.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Apply settings without sending a paid request](screenshots/70-ai-settings-enter-verify.jpg)

## 15. Verify text access with a small request

When ready, enable Review keywords first on the Advisor, type Find a red panda, and click Search with AI (Google). This sends the description to Google and may consume quota or credit. Inspect the proposed keywords before Find & modify. The screenshot identifies the controls; this guide did not run another request. Applying settings alone is not this access check.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Verify text access with a small request](screenshots/66-ai-settings-entry.jpg)

## 16. Verify image access separately and troubleshoot

Open Create from scratch, select Google and the exact image model, and check billing before a small paid generation. Journey 2 shows an actual successful generation and save. Text-model success does not prove image-model access. On failure, inspect Error details: check the project/key, exact model, region/access, quota and billing; a newly created Google auth key can take about a minute to activate. Never fix a failure by publishing the key.

Historical capture: 18 December 2026, before the IconEvolver rename. Original UI and observed success states are preserved.

![Verify image access separately and troubleshoot](screenshots/22-create-result.jpg)

## Sources and capture notes

Current native captures: IconEvolver 0.7.2 on Windows, 19 December 2026. All are real application screenshots; no image pixels or success states were fabricated. Prior PDFs and specification are archived in output/journey-history-2026-12-18/.
Google account creation: https://support.google.com/accounts/answer/27441
Google AI Studio welcome: https://aistudio.google.com/welcome
API key and project instructions: https://aistudio.google.com/docs/api-key
Current billing instructions: https://aistudio.google.com/docs/billing
Image model documentation: https://aistudio.google.com/docs/image-generation
Pricing and model access: https://aistudio.google.com/docs/pricing and https://aistudio.google.com/docs/models
App behavior verified against src/iconevolver/clients/windows/ai_settings.py, provider_setup.py and credentials/store.py.
Capture/source notes: source/google-ai-setup-sources.md. Screenshots show example account state, not a promise of access, free credit or exact onboarding screens for every customer.
