"""Session credentials and explicit Windows vault persistence, no plaintext fallback."""

import os
import sys

from iconevolver.domain.intent import PROVIDERS

ENV_KEYS = {"google": "GEMINI_API_KEY", "openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}
VAULT_SERVICES = ("IconEvolver.reasoning", "IconPress.reasoning")


class CredentialError(Exception):
    """Controlled message; no credential or underlying exception details."""


def valid_key(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 4096 or any(ord(c) < 33 or ord(c) > 126 for c in value):
        raise CredentialError("Enter a valid API key in the masked local field.")
    return value


class CredentialStore:
    def __init__(self, backend=None, environ=None):
        self._session = {}
        self._backend = backend
        self._environ = os.environ if environ is None else environ

    def _vault(self):
        if self._backend is not None:
            return self._backend
        if sys.platform != "win32":
            raise CredentialError("Persistent keys require Windows Credential Manager; use session entry instead.")
        try:
            from keyring.backends.Windows import WinVaultKeyring
            self._backend = WinVaultKeyring()
            return self._backend
        except Exception:
            raise CredentialError("Windows Credential Manager unavailable. Install the ai extra or use a session key.") from None

    def _check(self, provider):
        if provider not in PROVIDERS:
            raise CredentialError("Unsupported API key provider.")

    def get(self, provider):
        self._check(provider)
        if provider in self._session:
            return self._session[provider]
        value = self._environ.get(ENV_KEYS[provider])
        if value:
            return valid_key(value)
        try:
            vault = self._vault()
            value = next((key for service in VAULT_SERVICES
                          if (key := vault.get_password(service, provider))), None)
        except CredentialError:
            return None
        except Exception:
            raise CredentialError("Could not read Windows Credential Manager; enter a session key.") from None
        return valid_key(value) if value else None

    def set(self, provider, value, *, remember=False):
        self._check(provider)
        value = valid_key(value)
        if remember:
            try:
                self._vault().set_password("IconEvolver.reasoning", provider, value)
            except Exception:
                raise CredentialError("Key was not saved. Windows Credential Manager is unavailable; use session entry.") from None
        self._session[provider] = value

    def forget(self, provider):
        self._check(provider)
        self._session.pop(provider, None)
        try:
            vault = self._vault()
            for service in VAULT_SERVICES:
                if vault.get_password(service, provider):
                    vault.delete_password(service, provider)
        except Exception:
            raise CredentialError("Could not remove the saved Windows key. Session key cleared.") from None

    def clear(self):
        self._session.clear()
