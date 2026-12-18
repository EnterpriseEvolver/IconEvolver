# Google AI setup sources and capture record

Checked 18 December 2026.

- Google account signup: https://support.google.com/accounts/answer/27441 — reuse an existing account or provide accurate signup details, choose an address, create a password and complete requested verification. Existing non-Gmail addresses are supported.
- Gemini keys/projects: https://aistudio.google.com/docs/api-key — AI Studio manages keys associated with Cloud projects. New users may receive a default project/key; existing Cloud users may import a project. Current new keys use Google's auth-key flow and default restrictions. A new key may take about a minute to activate.
- Billing: https://aistudio.google.com/docs/billing — use the intended project's billing setup. Google guides the customer through country, terms, payment and the applicable Prepay/Postpay path. Review the exact requirements in that account. Credit eligibility and spend reporting vary; caps and prepayment do not promise zero overage. The guide intentionally omits fixed prices/minimums and private payment screenshots.
- Image models: https://aistudio.google.com/docs/image-generation — confirms the exact Nano Banana 3 image model ID used in the earlier journey.
- Pricing and models: https://aistudio.google.com/docs/pricing and https://aistudio.google.com/docs/models — check current access/prices before using the selected model.

Real browser captures 60–65 show the empty signup entry page, AI Studio landing page, existing masked-key dashboard, unsubmitted Create key form and public billing documentation. No new account, credential, terms acceptance, purchase or billing change was performed. Later identity/password/verification screens are described rather than invented. Only partial masked key suffixes are visible on the dashboard; no full key was revealed or copied. Private billing-account/payment screens were excluded from the artifacts.

Real Windows captures 66–70 show the IconPress 0.6.2 source QA window and each guided-setup panel. Keys remain blank; no credential was changed. Applying settings and credential behavior were checked against ai_settings.py and credentials/store.py. The final image-access illustration deliberately reuses 22-create-result.jpg from the actual earlier authorized paid generation. No new API inference was required for this setup guide.
