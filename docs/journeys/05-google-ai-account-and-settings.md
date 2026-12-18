# Set up a Google AI account and configure IconPress

Follow two connected phases: create or reuse a Google account and prepare its Gemini API project, key and billing; then configure the Google provider, separate text/image models and private key storage in IconPress. Finish with separate text and image access checks.

## Journey sequence

1. Create or reuse your Google account
2. Finish account verification yourself
3. Open Google AI Studio with that account
4. Choose the API project
5. Create or reuse the project API key
6. Set up billing if your chosen model requires it
7. Check credits and spending before generation
8. Open AI settings in IconPress
9. Select Google and the intent model
10. Paste the key and choose storage
11. Configure the separate Google image model
12. Apply settings without sending a paid request
13. Verify text access with a small request
14. Verify image access separately and troubleshoot

Capture date: 18 December 2026. Real Google browser pages and the IconPress 0.6.2 source app were used. Blank key fields are intentional. No account, API key or payment was created or changed.
The first signup form is captured; subsequent identity, verification and terms steps are described from Google's official instructions. Billing screenshots use public documentation. The final image is an explicitly reused successful capture from journey 2.

## 1. Create or reuse your Google account

If you already use Gmail or another Google service, sign in with that account. Otherwise open https://accounts.google.com/signup and enter your real name. The screenshot is the actual first signup page; this documentation did not create an account.

![Create or reuse your Google account](screenshots/60-google-create-account.png)

## 2. Finish account verification yourself

Continue through Google's prompts: birthday and other basic information, a Gmail address or an existing email address, password creation and any requested email/phone verification. Review the terms yourself and complete signup. The picture repeats the entry page; later identity/password screens were not captured. Never put your Google password into IconPress.

![Finish account verification yourself](screenshots/60-google-create-account.png)

## 3. Open Google AI Studio with that account

Visit https://aistudio.google.com/welcome and choose Get started or Get an API key. Sign in, check the intended Google account and review any AI Studio terms yourself. IconPress uses an API key rather than signing into your Google account inside the app.

![Open Google AI Studio with that account](screenshots/61-google-ai-studio.png)

## 4. Choose the API project

Open https://aistudio.google.com/api-keys. New AI Studio users may receive a default project and key after accepting the terms. Existing Cloud users may need to use Projects and Import projects. The screenshot shows an existing account with two masked keys and a paid project; your new account may look different.

![Choose the API project](screenshots/62-google-api-keys.png)

## 5. Create or reuse the project API key

Reuse a suitable existing key, or choose Create API key. Give the key a recognizable name and select the intended imported project, then create it yourself. Keep Google's generated restrictions. Copy the key privately using Copy API key; never paste it into a prompt, chat or this guide. This screenshot stops at the creation dialog: no new key was created.

![Create or reuse the project API key](screenshots/63-google-create-key.png)

## 6. Set up billing if your chosen model requires it

In AI Studio API keys or Projects, find the intended project and choose Set up billing. Select/create its billing account, then complete Google's country, terms, contact and payment steps yourself. The screenshot shows Google's public instructions instead of private payment information. Free-tier availability depends on the chosen model; paid image generation is a separate choice.

![Set up billing if your chosen model requires it](screenshots/64-google-billing-instructions.png)

## 7. Check credits and spending before generation

For a Prepay account, follow Google's displayed purchase requirements and confirm a usable balance. Review Spend and any project cap, plus auto-reload settings. Reporting delays can allow overages. Check eligibility of course/promotional credits with Google; OpenAI credits do not fund this Google key. No purchase or billing setting was changed for this guide.

![Check credits and spending before generation](screenshots/65-google-prepay-guidance.png)

## 8. Open AI settings in IconPress

Return to IconPress and click AI settings beside Search with AI. The settings cover optional AI keyword interpretation and a separate Google image model. Ordinary Find & modify keyword search and local image adjustments do not need an AI key.

![Open AI settings in IconPress](screenshots/66-ai-settings-entry.jpg)

## 9. Select Google and the intent model

Set Provider to google. Intent model ID is for text interpretation used by Search with AI. Choose an exact available text model ID with function calling; the screenshot shows gemini-4-hydrogen as the app's suggestion, not a live account entitlement. Use the model guide and pricing links to check access. The right-hand guide has Back/Next step navigation.

![Select Google and the intent model](screenshots/67-ai-settings-access.jpg)

## 10. Paste the key and choose storage

Paste your API key only into the masked API key field. Leave Save this key in Windows Credential Manager unchecked for session use; check it only if you want persistent storage on this Windows profile. Blank fields deliberately keep secrets out of these captures. A blank field on later visits can reuse a session, environment or saved Windows key.

![Paste the key and choose storage](screenshots/68-ai-settings-key-guide.jpg)

## 11. Configure the separate Google image model

Google image editing has its own model field. This captured build suggests gemini-nano-banana-3; the earlier creation journey used that exact model successfully. Its API model ID belongs here, not in Intent model ID. With Google as Provider, fill one Google key field or use the same key in both. If you use another text provider, the lower Google image API key field supplies the image credential separately.

![Configure the separate Google image model](screenshots/69-ai-settings-models.jpg)

## 12. Apply settings without sending a paid request

Click Apply settings after entering your values. It configures the session and optional credential storage; it does not contact Google to prove model access. Reopen AI settings to inspect it. Forget saved key removes the selected provider's saved/session key; environment keys must be removed separately. This capture shows the pre-apply screen; no credential was entered or replaced.

![Apply settings without sending a paid request](screenshots/70-ai-settings-enter-verify.jpg)

## 13. Verify text access with a small request

When ready, enable Review keywords first on the Advisor, type Find a red panda, and click Search with AI (Google). This sends the description to Google and may consume quota or credit. Inspect the proposed keywords before Find & modify. The screenshot identifies the controls; this guide did not run another request. Applying settings alone is not this access check.

![Verify text access with a small request](screenshots/66-ai-settings-entry.jpg)

## 14. Verify image access separately and troubleshoot

Open Create from scratch, select Google and the exact image model, and check billing before a small paid generation. Journey 2 shows an actual successful generation and save. Text-model success does not prove image-model access. On failure, inspect Error details: check the project/key, exact model, region/access, quota and billing; a newly created Google auth key can take about a minute to activate. Never fix a failure by publishing the key.

![Verify image access separately and troubleshoot](screenshots/22-create-result.jpg)

## Sources and capture notes

Google account creation: https://support.google.com/accounts/answer/27441
Google AI Studio welcome: https://aistudio.google.com/welcome
API key and project instructions: https://aistudio.google.com/docs/api-key
Current billing instructions: https://aistudio.google.com/docs/billing
Image model documentation: https://aistudio.google.com/docs/image-generation
Pricing and model access: https://aistudio.google.com/docs/pricing and https://aistudio.google.com/docs/models
App behavior verified against src/iconpress/clients/windows/ai_settings.py, provider_setup.py and credentials/store.py.
Capture/source notes: source/google-ai-setup-sources.md. Screenshots show example account state, not a promise of access, free credit or exact onboarding screens for every customer.
