"""Reviewed provider onboarding copy and fixed public links; no account access.

Verified against official documentation on 2026-12-13. Limits and plan benefits
change; users check their own provider account before enabling API usage.
"""

STEPS = ("1. Access and costs", "2. Create your key", "3. Choose a model", "4. Enter and verify")
# UI suggestions only, verified 2026-12-13; not a claim of account/model access.
TEXT_MODELS = {
    "google": ("gemini-4-hydrogen", "gemini-4-neon", "gemini-4-carbon"),
    "openai": ("gpt-6-luna", "gpt-6.2-sol", "gpt-6.3-astra"),
    "anthropic": ("claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"),
}
OPENAI_IMAGE_MODELS = ("gpt-image-2.5-sunburst", "gpt-image-2.5-flare")
GOOGLE_IMAGE_MODELS = ("gemini-nano-banana-3", "gemini-nano-banana-2.1", "gemini-3.1-flash-image", "gemini-2.5-flash-image")
SETUP = {
    "google": {
        "name": "Google Gemini",
        "access": "Start in Google AI Studio using your Google account. New accounts start on the Free tier, with limited access to certain models and quotas; some projects require verification. A paid Gemini chat subscription is not required for this path. Check that your project's tier is Free before testing. Enabling paid billing is a separate choice.",
        "benefit": "Free-tier prompts may be used to improve Google's products. Use nonsensitive test descriptions. Availability and limits depend on your project and region.",
        "keys": "Open Google AI Studio, sign in, and accept the applicable terms yourself. Open API keys and create a key in a project, or use the default project/key if offered. For a free start, use a Free-tier project. Keep Google's generated key restrictions. If verification or billing is requested, read the options; IconEvolver does not require you to upgrade to a paid tier.",
        "models": "Open the model guide and pricing. Choose a text model available on your project's free tier that supports function calling. Copy its exact API model ID, not a display name or an image-only model. Free access and model names can change; IconEvolver does not select a paid replacement.",
        "signup": "https://aistudio.google.com/apikey",
        "pricing": "https://ai.google.dev/gemini-api/docs/pricing",
        "billing": "https://aistudio.google.com/billing",
        "spend": "https://aistudio.google.com/spend",
        "benefits": "https://ai.google.dev/gemini-api/docs/billing",
        "model_url": "https://ai.google.dev/gemini-api/docs/models",
        "key_help": "https://ai.google.dev/gemini-api/docs/api-key",
        "account": ("Open Google AI Studio", "https://aistudio.google.com/"),
    },
    "openai": {
        "name": "OpenAI",
        "access": "Sign in to the OpenAI API Platform. ChatGPT and API billing are separate. ChatGPT Plus does not include API usage. Eligible Pro and Business subscriptions may offer API credits, but you must activate the benefit and link an API organization. Paying for chat alone does not prove API credit is available.",
        "benefit": "Check your exact ChatGPT plan and the API organization's credits/billing before buying anything. Free API credit is not guaranteed for every account; IconEvolver cannot see your plan or balance.",
        "keys": "Open the API Platform, sign in, and choose the intended API organization/project. Create a secret API key for that project and copy it privately. If no usable credit is available, decide yourself whether to set up API billing. A ChatGPT sign-in or subscription is not an API key.",
        "models": "Open the model documentation and API pricing. Pick an available text model with function calling, then copy the exact API model ID. Model access depends on your API project, credits and permissions, not only your ChatGPT plan.",
        "signup": "https://platform.openai.com/api-keys",
        "pricing": "https://openai.com/api/pricing/",
        "billing": "https://platform.openai.com/settings/organization/billing/overview",
        "benefits": "https://help.openai.com/en/articles/20001626-api-credits-benefit-for-eligible-chatgpt-subscriptions",
        "model_url": "https://platform.openai.com/docs/models",
        "key_help": "https://platform.openai.com/docs/quickstart",
        "account": ("Check my ChatGPT plan", "https://chatgpt.com/"),
    },
    "anthropic": {
        "name": "Anthropic Claude",
        "access": "Sign in to the Claude Console. Claude app subscriptions and API billing are separate. Claude Pro does not include Console API usage. Some Max, Ultra and Team plans include monthly API credits that require linking a Console organization. Check the benefit and your organization before purchasing API credits.",
        "benefit": "A Claude chat subscription is not an API key. Free or included API credits are not guaranteed for every plan/account. IconEvolver cannot inspect your subscription, claim a benefit or confirm your balance.",
        "keys": "Open the Claude Console, sign in, and choose the intended organization/workspace. Create an API key and copy it privately. Check Billing for available credit. If a payment is required, you choose whether to proceed; the app does not buy credit or upgrade your subscription.",
        "models": "Open the Claude model guide and pricing. Choose a text model your Console organization can use with tool/function calling and copy its exact model ID. Your Claude app's model selector is not proof of Console API access.",
        "signup": "https://platform.claude.com/settings/keys",
        "pricing": "https://platform.claude.com/docs/en/about-claude/pricing",
        "billing": "https://platform.claude.com/settings/billing",
        "benefits": "https://support.claude.com/en/articles/9876003-why-is-claude-api-usage-billed-separately-from-my-paid-claude-plan",
        "model_url": "https://platform.claude.com/docs/en/about-claude/models/overview",
        "key_help": "https://support.claude.com/en/articles/8114521-how-can-i-access-the-claude-api",
        "account": ("Check my Claude plan", "https://claude.ai/settings/billing"),
    },
}


def setup_step(provider, index):
    item = SETUP[provider]
    if index == 0:
        return (item["access"] + "\n\n" + item["benefit"],
                (item["account"], ("Free tier / subscription benefits", item["benefits"]), ("Pricing and limits", item["pricing"])))
    if index == 1:
        return (item["keys"], (("Open sign-in / API keys", item["signup"]), ("Key setup instructions", item["key_help"])))
    if index == 2:
        return ("Select a suggested intent model from the dropdown or type an exact API model ID. Suggestions are not a live list of your account's models. "
                + item["models"] + "\n\nThe separate Google image-model field defaults to Nano Banana 3 for image editing. "
                "It does not power text interpretation and has no API free tier. Edit with Google is a separate, explicit paid action.",
                (("Open model guide", item["model_url"]), ("Check API billing / project", item["billing"])))
    if index == 3:
        return ("Return to the fields beside this guide. Enter the model ID and paste the key only in the masked API key field. "
                "Apply settings stores configuration; it does not validate access or make an API request.\n\n"
                "Then type 'Find a red panda' in the advisor and click Search with AI. This is a real API request that may use credits. "
                "Review the extracted keywords and click Find & modify. On failure, check model access, key, quota and project billing. "
                "Ordinary keyword search needs no AI key. Never paste a key into chat or a description.",
                (("Recheck pricing / free allowance", item["pricing"]), ("Check API billing / project", item["billing"])))
    raise ValueError("Unknown onboarding step.")
