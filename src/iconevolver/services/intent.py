"""Application-facing intent and credential operations with sanitized failures."""

from iconevolver.credentials.store import CredentialStore, valid_key
from iconevolver.domain.intent import ReasoningConfig, bounded_text


class IntentError(Exception):
    """Safe error for UI; no SDK message, response body, key or traceback."""


class MissingIntentKey(IntentError):
    """The selected provider has no configured credential."""


class IntentService:
    def __init__(self, credentials=None, factory=None):
        self.credentials = credentials if credentials is not None else CredentialStore()
        self.factory = factory

    def configure(self, provider, model, key="", *, remember=False):
        config = ReasoningConfig(provider, model)
        if key and key in model:
            raise IntentError("Keep the API key in the masked key field, separate from the model ID.")
        if key:
            self.credentials.set(provider, key, remember=remember)
        elif not self.credentials.get(provider):
            raise IntentError("Enter an API key locally or configure the provider's environment variable.")
        elif remember:
            raise IntentError("Enter a key in the masked field to save it in Windows.")
        return config

    def parse(self, description, config):
        try:
            description = bounded_text(description, 2000)
            config = ReasoningConfig(config.provider, config.model)
            key = self.credentials.get(config.provider)
            if not key:
                raise MissingIntentKey(f"No API key found for {config.provider}. Set one up or use keyword search.")
            valid_key(key)
            if key in description or key in config.model:
                raise IntentError("API key detected in description/model. Remove it and use the masked key field.")
            from iconevolver.providers.reasoning import create_chat
            from iconevolver.orchestration.intent import parse_intent
            return parse_intent(description, config, key, self.factory or create_chat)
        except IntentError:
            raise
        except ImportError:
            raise IntentError("AI dependencies unavailable. Install with uv sync --extra ai; keyword search still works.") from None
        except Exception:
            raise IntentError("AI interpretation failed. Check the selected provider, model access, key, quota and connection. "
                              "No alternate provider was called. You can retry or use keyword search.") from None
