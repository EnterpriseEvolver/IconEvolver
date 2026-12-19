"""Immutable evidence and deterministic policy contracts, independent of adapters."""

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json


def fingerprint(value) -> str:
    return sha256(json.dumps(asdict(value), sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class Preferences:
    intended_use: str = "private"
    software_license_label: str = "unspecified"
    accepts_credit: bool = False
    accepts_share_alike: bool = False
    federal_snapshot: str = ""

    def __post_init__(self):
        if not isinstance(self.federal_snapshot, str) or len(self.federal_snapshot) > 64:
            raise ValueError("Invalid federal use confirmation.")
        if self.intended_use not in {"private", "noncommercial", "commercial", "brand"}:
            raise ValueError("Unknown intended use.")
        if type(self.accepts_credit) is not bool or type(self.accepts_share_alike) is not bool:
            raise ValueError("Notice preferences must be booleans.")
        if not isinstance(self.software_license_label, str) or len(self.software_license_label) > 100:
            raise ValueError("Software license label must be at most 100 characters.")


@dataclass(frozen=True)
class Evidence:
    asset_fingerprint: str
    source_id: str | None
    provider: str
    page_id: int | None
    revision: int | None
    media_timestamp: str | None
    media_url: str | None
    media_sha1: str | None
    media_type: str | None
    width: int | None
    height: int | None
    license_uri: str | None
    creator: str | None
    attribution: str | None
    restrictions: tuple[str, ...]
    retrieved_at_utc: str
    snapshot: str
    snapshot_sha256: str
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class Decision:
    status: str
    reason_codes: tuple[str, ...]
    obligations: tuple[str, ...]
    policy_version: str | None
    policy_sha256: str
    asset_fingerprint: str
    evidence_fingerprint: str | None
    intent_fingerprint: str
    screening_status: str = "not screened"
    explanations: tuple[str, ...] = ()
