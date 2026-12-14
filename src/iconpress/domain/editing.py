"""Immutable editing records; no provider SDK or licensing authority."""

from dataclasses import dataclass, field

from iconpress.domain.assets import Asset
from iconpress.domain.intent import ReasoningConfig
from iconpress.domain.verification import Decision, Evidence, Preferences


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
        if self.provider != "google":
            raise ValueError("M5 image editing currently supports Google only.")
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


@dataclass(frozen=True)
class EditPreview:
    handle: str
    original_png: bytes = field(repr=False)
    edited_png: bytes = field(repr=False)
    provider: str
    requested_model: str
    reported_model: str | None
