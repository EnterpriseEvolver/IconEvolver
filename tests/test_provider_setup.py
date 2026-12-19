"""Onboarding content/links; no browsing, signup, credentials or API calls."""

from urllib.parse import urlsplit
import pytest

from iconevolver.clients.windows.provider_setup import SETUP, STEPS, setup_step
from iconevolver.domain.intent import PROVIDERS


def test_all_guides_have_four_actionable_steps_and_fixed_official_https_links():
    assert set(SETUP) == set(PROVIDERS)
    allowed = {"aistudio.google.com", "ai.google.dev", "platform.openai.com", "openai.com",
               "help.openai.com", "platform.claude.com", "support.claude.com", "chatgpt.com", "claude.ai"}
    for provider in PROVIDERS:
        for index in range(len(STEPS)):
            text, links = setup_step(provider, index)
            assert text and len(links) == (3 if index == 0 else 2)
            for label, url in links:
                parsed = urlsplit(url)
                assert label and parsed.scheme == "https" and parsed.netloc in allowed
                assert not parsed.query and not parsed.fragment and not parsed.username
        with pytest.raises(ValueError): setup_step(provider, 4)


def test_no_guarantee_of_free_access_or_subscription_api_entitlement():
    google = setup_step("google", 0)[0]
    assert "Free tier" in google and "limits" in google and "nonsensitive" in google
    openai = setup_step("openai", 0)[0]
    assert "Plus does not include API" in openai and "activate" in openai
    anthropic = setup_step("anthropic", 0)[0]
    assert "Pro does not include" in anthropic and "linking" in anthropic


def test_text_and_image_suggestions_are_separate_and_valid_configuration_ids():
    from iconevolver.clients.windows.provider_setup import TEXT_MODELS, GOOGLE_IMAGE_MODELS
    from iconevolver.domain.intent import ReasoningConfig
    assert set(TEXT_MODELS) == set(PROVIDERS)
    for provider, models in TEXT_MODELS.items():
        for model in models:
            assert ReasoningConfig(provider, model).model == model
            assert model not in GOOGLE_IMAGE_MODELS
    assert GOOGLE_IMAGE_MODELS[0] == "gemini-nano-banana-3"
