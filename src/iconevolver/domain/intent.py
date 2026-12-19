"""Validated intent contracts; no SDKs, credentials or licensing authority."""

from dataclasses import dataclass
import re
import unicodedata

PROVIDERS = ("google", "openai", "anthropic")
USES = ("unspecified", "private", "noncommercial", "commercial", "brand")


def bounded_text(value, maximum, *, empty=False):
    if (not isinstance(value, str) or len(value) > maximum or (not empty and not value.strip())
            or any(unicodedata.category(c).startswith("C") for c in value)):
        raise ValueError("Intent text is missing, too long or contains unsupported characters.")
    return value.strip()


@dataclass(frozen=True)
class ReasoningConfig:
    provider: str
    model: str

    def __post_init__(self):
        if (self.provider not in PROVIDERS or not isinstance(self.model, str)
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,119}", self.model)
                or "://" in self.model or any(part in {".", ".."} for part in self.model.split("/"))):
            raise ValueError("Choose a supported provider and enter a valid model ID.")


@dataclass(frozen=True)
class SearchIntent:
    search_terms: str
    edit_prompt: str
    requested_use: str
    style: str = ""
    alternatives: tuple[str, ...] = ()

    @classmethod
    def from_mapping(cls, value):
        if not isinstance(value, dict) or set(value) - {"style", "alternatives"} != {"search_terms", "edit_prompt", "requested_use"}:
            raise ValueError("AI returned unexpected intent fields.")
        terms = bounded_text(value["search_terms"], 200)
        prompt = bounded_text(value["edit_prompt"], 1000, empty=True)
        use = value["requested_use"]
        if not isinstance(use, str) or use not in USES:
            raise ValueError("AI returned an unsupported intended use.")
        style = bounded_text(value.get("style", ""), 60, empty=True)
        alternatives = value.get("alternatives", [])
        if not isinstance(alternatives, list) or len(alternatives) > 2:
            raise ValueError("Expected up to two alternate subjects.")
        return cls(terms, prompt, use, style, tuple(bounded_text(a, 100) for a in alternatives))


@dataclass(frozen=True)
class IntentResult:
    intent: SearchIntent
    provider: str
    requested_model: str
    reported_model: str | None
