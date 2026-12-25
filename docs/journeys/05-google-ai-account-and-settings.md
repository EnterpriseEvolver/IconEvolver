# Set up a Google AI account and configure IconEvolver

Follow two connected phases: create or reuse a Google account and prepare its Gemini API project, key and billing; then configure the Google provider, separate text/image models and private key storage in IconEvolver. Finish with separate text and image access checks.

## Journey sequence

1. Review privacy before configuring a provider
2. Create or reuse your Google account
3. Finish account verification yourself
4. Open Google AI Studio with that account
5. Choose the API project
6. Create or reuse the project API key
7. Set up billing if your chosen model requires it
8. Check credits and spending before generation
9. Open AI settings in IconEvolver
10. Select Google and the intent model
11. Paste the key and choose storage
12. Configure the separate Google image model
13. Apply settings without sending a paid request
14. Verify text access with a small request
15. Verify image access separately and troubleshoot

Naming shortlist: Suggest names runs locally without a key. Refine with AI and Check selected names use the configured text model and may incur charges. An image model is only needed for image generation or paid editing.
Updated 21 December 2026. Screens showing IconEvolver 0.7.2 and actual third-party pages illustrate the workflow. Detailed steps without current captures are provided as text.
The first signup form is captured; subsequent identity, verification and terms steps are described from Google's official instructions. Billing screenshots use public documentation. Journey 2 describes a previously successful Google image generation.

## 1. Review privacy before configuring a provider

The offline notice explains what selected AI operations send. Viewing the notice makes no provider request. Account verification, terms, payments and new key entry remain owner-controlled steps.

Current capture: IconEvolver 0.7.2, Windows, 19 December 2026. No paid request made during this refresh.

![Review privacy before configuring a provider](screenshots/current-072-privacy.jpg)

## 2. Create or reuse your Google account

If you already use Gmail or another Google service, sign in with that account. Otherwise open https://accounts.google.com/signup and enter your real name. The screenshot is the actual first signup page; this documentation did not create an account.

Actual Google page captured 18 December 2026.

![Create or reuse your Google account](screenshots/60-google-create-account.png)

## 3. Finish account verification yourself

Continue through Google's prompts: birthday and other basic information, a Gmail address or an existing email address, password creation and any requested email/phone verification. Review the terms yourself and complete signup. Never put your Google password into IconEvolver.

## 4. Open Google AI Studio with that account

Visit https://aistudio.google.com/welcome and choose Get started or Get an API key. Sign in, check the intended Google account and review any AI Studio terms yourself. IconEvolver uses an API key rather than signing into your Google account inside the app.

Actual Google page captured 18 December 2026.

![Open Google AI Studio with that account](screenshots/61-google-ai-studio.png)

## 5. Choose the API project

Open https://aistudio.google.com/api-keys. New AI Studio users may receive a default project and key after accepting the terms. Existing Cloud users may need to use Projects and Import projects. The earlier documented example showed an existing account with two masked keys and a paid project; your new account may look different.

Actual Google page captured 18 December 2026.

![Choose the API project](screenshots/62-google-api-keys.png)

## 6. Create or reuse the project API key

Reuse a suitable existing key, or choose Create API key. Give the key a recognizable name and select the intended imported project, then create it yourself. Keep Google's generated restrictions. Copy the key privately using Copy API key; never paste it into a prompt, chat or this guide. This screenshot stops at the creation dialog: no new key was created.

Actual Google page captured 18 December 2026.

![Create or reuse the project API key](screenshots/63-google-create-key.png)

## 7. Set up billing if your chosen model requires it

In AI Studio API keys or Projects, find the intended project and choose Set up billing. Select/create its billing account, then complete Google's country, terms, contact and payment steps yourself. The earlier documented example showed Google's public instructions instead of private payment information. Free-tier availability depends on the chosen model; paid image generation is a separate choice.

Actual Google page captured 18 December 2026.

![Set up billing if your chosen model requires it](screenshots/64-google-billing-instructions.png)

## 8. Check credits and spending before generation

For a Prepay account, follow Google's displayed purchase requirements and confirm a usable balance. Review Spend and any project cap, plus auto-reload settings. Reporting delays can allow overages. Check eligibility of course/promotional credits with Google; OpenAI credits do not fund this Google key. No purchase or billing setting was changed for this guide.

Actual Google page captured 18 December 2026.

![Check credits and spending before generation](screenshots/65-google-prepay-guidance.png)

## 9. Open AI settings in IconEvolver

Return to IconEvolver and click AI settings beside Search with AI. The settings cover optional AI keyword interpretation and a separate Google image model. Ordinary Find & modify keyword search and local image adjustments do not need an AI key.

Current capture: IconEvolver 0.7.2, Windows, 19 December 2026. No paid request made during this refresh.

![Open AI settings in IconEvolver](screenshots/current-072-ai-settings.jpg)

## 10. Select Google and the intent model

Set Provider to google. Intent model ID is for text interpretation used by Search with AI. Choose an exact available text model ID with function calling; the screenshot shows gemini-4-hydrogen as the app's suggestion, not a live account entitlement. Use the model guide and pricing links to check access. The right-hand guide has Back/Next step navigation.

## 11. Paste the key and choose storage

Paste your API key only into the masked API key field. Leave Save this key in Windows Credential Manager unchecked for session use; check it only if you want persistent storage on this Windows profile. Blank fields deliberately keep secrets out of these captures. A blank field on later visits can reuse a session, environment or saved Windows key.

## 12. Configure the separate Google image model

Google image editing has its own model field. IconEvolver suggests gemini-nano-banana-3; the earlier creation journey used that exact model successfully. Its API model ID belongs here, not in Intent model ID. With Google as Provider, fill one Google key field or use the same key in both. If you use another text provider, the lower Google image API key field supplies the image credential separately.

## 13. Apply settings without sending a paid request

Click Apply settings after entering your values. It configures the session and optional credential storage; it does not contact Google to prove model access. Reopen AI settings to inspect it. Forget saved key removes the selected provider's saved/session key; environment keys must be removed separately. This capture shows the pre-apply screen; no credential was entered or replaced.

## 14. Verify text access with a small request

When ready, enable Review keywords first on the Advisor, type Find a common frog, and click Search with AI (Google). This sends the description to Google and may consume quota or credit. Inspect the proposed keywords before Find & modify. This guide does not run another request. Applying settings alone is not this access check.

## 15. Verify image access separately and troubleshoot

Open Create from scratch, select Google and the exact image model, and check billing before a small paid generation. Journey 2 shows an actual successful generation and save. Text-model success does not prove image-model access. On failure, inspect Error details: check the project/key, exact model, region/access, quota and billing; a newly created Google auth key can take about a minute to activate. Never fix a failure by publishing the key.

## Sources and capture notes

Google account creation: https://support.google.com/accounts/answer/27441
Google AI Studio welcome: https://aistudio.google.com/welcome
API key and project instructions: https://aistudio.google.com/docs/api-key
Current billing instructions: https://aistudio.google.com/docs/billing
Image model documentation: https://aistudio.google.com/docs/image-generation
Pricing and model access: https://aistudio.google.com/docs/pricing and https://aistudio.google.com/docs/models
App behavior verified against src/iconevolver/clients/windows/ai_settings.py, provider_setup.py and credentials/store.py.
Capture/source notes: source/google-ai-setup-sources.md. Screenshots show example account state, not a promise of access, free credit or exact onboarding screens for every customer.
