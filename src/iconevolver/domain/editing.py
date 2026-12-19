"""Immutable editing records; no provider SDK or licensing authority."""

from dataclasses import dataclass, field

from iconevolver.domain.assets import Asset
from iconevolver.domain.intent import ReasoningConfig
from iconevolver.domain.verification import Decision, Evidence, Preferences


LOCAL_PRESETS = ("Rounded square", "Circle", "Square crop")


class ImageProviderError(Exception):
    """Controlled adapter failure with optional masked diagnostic data."""

    def __init__(self, message, diagnostic=None):
        super().__init__(message)
        self.diagnostic = diagnostic


@dataclass(frozen=True)
class ImageEditConfig:
    provider: str
    model: str

    def __post_init__(self):
        if self.provider == "local":
            if self.model not in LOCAL_PRESETS:
                raise ValueError("Choose a local icon style.")
            return
        if self.provider not in {"google", "openai"}:
            raise ValueError("Choose Local, Google or OpenAI.")
        ReasoningConfig(self.provider, self.model)


@dataclass(frozen=True)
class ImageResult:
    data: bytes = field(repr=False)
    mime_type: str
    provider: str
    requested_model: str
    reported_model: str | None = None
    request_id: str | None = None


@dataclass(frozen=True)
class EditedAsset:
    asset: Asset
    evidence: Evidence
    preferences: Preferences
    decision: Decision
    original: bytes = field(repr=False)
    source_sha256: str
    result: ImageResult
    result_sha256: str
    prompt: str
    edited_at_utc: str
    previous_image_sha256: str | None = None


@dataclass(frozen=True)
class EditPreview:
    handle: str
    original_png: bytes = field(repr=False)
    edited_png: bytes = field(repr=False)
    provider: str
    requested_model: str
    reported_model: str | None


@dataclass(frozen=True)
class GeneratedImage:
    preferences: Preferences
    policy_sha256: str
    result: ImageResult
    result_sha256: str
    prompt: str
    edited_at_utc: str
    previous_image_sha256: str | None = None
