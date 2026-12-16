"""Unverified discovery claims; no approval flag or image bytes."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Asset:
    discovery_id: str | None
    canonical_source_id: str | None
    source_page_url: str | None
    media_url: str | None
    thumbnail_url: str | None
    provider: str | None
    source: str | None
    title: str | None
    creator: str | None
    declared_license_uri: str | None
    normalized_license_uri: str | None
    license_code: str | None
    license_version: str | None
    width: int | None
    height: int | None
    attribution: str | None
    indexed_on: str | None
    restrictions: tuple[str, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class LocalFilterPage:
    """Continue a Commons full-text query whose license filtering is local."""
    offset: int


@dataclass(frozen=True)
class SearchResults:
    query: str
    assets: tuple[Asset, ...]
    returned_count: int
    duplicates_removed: int
    retrieved_at_utc: str
    filename_only: bool = False
    continuation: int | str | LocalFilterPage | None = None
    catalog_total: int | None = None
