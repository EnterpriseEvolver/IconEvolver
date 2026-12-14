"""UI-independent search, reclassification and bounded verified previews."""

from dataclasses import dataclass, replace
from datetime import datetime
from io import BytesIO

from PIL import Image

from iconpress.discovery.commons import CommonsVerifier
from iconpress.discovery.network import MAX_METADATA, NetworkError, fetch, fetch_thumbnail
from iconpress.discovery.commons_search import CommonsSearch
from iconpress.discovery.openverse import OpenverseClient
from iconpress.domain.assets import Asset
from iconpress.domain.verification import Evidence, Preferences, utcnow
from iconpress.policy.engine import Policy, evaluate
from iconpress.services.search_plan import variants, title_score, graphic_score
from iconpress.services.guard import AuthorizationError, validate_raster


class AdvisorError(Exception):
    """Sanitized search failure for presentation clients."""


@dataclass(frozen=True)
class AdvisorRecord:
    asset: Asset
    evidence: Evidence | None


@dataclass(frozen=True)
class AdvisorResults:
    query: str
    records: tuple[AdvisorRecord, ...]
    returned_count: int
    duplicates_removed: int
    retrieved_at_utc: str
    searches: tuple[str, ...] = ()
    previews: tuple[tuple[int, bytes], ...] = ()
    partial_error: str = ""


def merge_searches(query, batches, plan):
    """Interleave equal-ranked hits. A conflicting claim must survive filtering."""
    def claim(a):
        return a.normalized_license_uri, a.license_code, a.license_version, a.media_url

    indexed = {}
    duplicates = sum(b.duplicates_removed for b in batches)
    for rank in range(max(len(b.assets) for b in batches)):
        for batch in batches:
            if rank >= len(batch.assets):
                continue
            asset = batch.assets[rank]
            identity = asset.canonical_source_id or asset.media_url or id(asset)
            old = indexed.get(identity)
            if old is None:
                indexed[identity] = asset
                continue
            duplicates += 1
            if claim(old) != claim(asset) or "LICENSE_CONFLICT" in asset.warnings:
                indexed[identity] = replace(old, warnings=(*old.warnings, "LICENSE_CONFLICT"))
    ranked = sorted(indexed.values(), key=lambda a: title_score(a, plan), reverse=True)
    return replace(batches[0], query=query, assets=tuple(ranked),
                   returned_count=sum(b.returned_count for b in batches), duplicates_removed=duplicates)


class AdvisorService:
    def __init__(self, discovery=None, verifier=None, policy_loader=Policy.load, media_fetch=fetch, commons_search=None,
                 thumbnail_fetch=fetch_thumbnail):
        self.thumbnail_fetch = thumbnail_fetch
        self.commons_search = commons_search if commons_search is not None else CommonsSearch()
        self.discovery = discovery if discovery is not None else OpenverseClient()
        self.verifier = verifier if verifier is not None else CommonsVerifier()
        self.policy_loader, self.media_fetch = policy_loader, media_fetch

    def search(self, query, limit=10, source="wikimedia", progress=None, *, editing_preferences=None, plan=None, all_licenses=False):
        from iconpress.discovery.openverse import DiscoveryError
        partial_error = ""
        terms = ()
        try:
            if source == "commons_direct" and editing_preferences is None:
                editing_preferences = Preferences()
            if editing_preferences is None:
                found = self.discovery.search(query, limit, source=source)
                candidates = found.assets
            else:
                if type(limit) is not int or not 1 <= limit <= 20:
                    raise ValueError("Result limit must be between 1 and 20.")
                versions = {"cc0": "1.0"}
                if editing_preferences.accepts_credit:
                    versions["by"] = "4.0"
                    if editing_preferences.accepts_share_alike:
                        versions["by-sa"] = "4.0"
                # Narrow only after discovery has marked conflicting duplicate claims.
                licenses = () if all_licenses else tuple(versions)

                def discover(term):
                    if source == "commons_direct":
                        return self.commons_search.search(term, licenses)
                    return self.discovery.search(term, 20, source=source, licenses=licenses)

                terms = variants(plan) if plan else (query,)
                batches = []
                for term in terms:
                    if progress and plan:
                        progress(f"Searching for {term} ({len(batches)+1} of {len(terms)})")
                    try:
                        batches.append(discover(term))
                    except DiscoveryError as exc:
                        if not any(b.assets for b in batches):
                            raise
                        partial_error = str(exc)
                        break  # Keep completed searches and stop on throttling or a challenge.
                if source == "commons_direct" and any(b.filename_only for b in batches):
                    partial_error = "Commons full-text search was busy. Used filename prefixes for busy queries. " + partial_error
                terms = terms[:len(batches)]
                found = batches[0] if not plan else merge_searches(query, batches, plan)
                def matches(asset):
                    return (asset.license_code in versions and asset.license_version == versions[asset.license_code]
                            and asset.width and asset.height and asset.width * asset.height <= 16_000_000)

                if all_licenses:
                    # Prioritize likely matches within the bounded batch. Only policy can approve them.
                    candidates = sorted(found.assets, key=lambda asset: not matches(asset))[:limit]
                else:
                    candidates = [asset for asset in found.assets if matches(asset)][:limit]
        except (DiscoveryError, ValueError) as exc:
            raise AdvisorError(str(exc)) from None
        records = []
        for number, asset in enumerate(candidates, 1):
            if progress:
                progress(f"Checking original source {number} of {len(candidates)}…")
            records.append(AdvisorRecord(asset, self.verifier.verify(asset)))
        previews = {}
        if plan and editing_preferences and plan.style.lower() in {"cartoon", "line art", "clipart", "sketch", "comic book", "pixel art"}:
            policy = self.policy_loader()
            eligible = [r for r in records if evaluate(r.asset, r.evidence, editing_preferences, policy).status == "eligible"]
            scores = {}
            for record in eligible[:4]:
                if progress:
                    progress("Comparing verified previews on this PC...")
                try:
                    png = self.preview(record, editing_preferences)
                    scores[id(record)] = graphic_score(png)
                    previews[id(record)] = png
                except (AuthorizationError, OSError, ValueError, NetworkError):
                    continue
            records.sort(key=lambda r: title_score(r.asset, plan) + scores.get(id(r), 0), reverse=True)
        return AdvisorResults(found.query, tuple(records), found.returned_count,
                              found.duplicates_removed, found.retrieved_at_utc,
                              terms if plan and editing_preferences else (),
                              tuple((i, previews[id(r)]) for i, r in enumerate(records) if id(r) in previews), partial_error)

    def refresh_evidence(self, record, preferences):
        """Renew only a matching file and rights snapshot, never just its timestamp."""
        old = record.evidence
        fresh = self.verifier.verify(record.asset)
        if old is None or not fresh or "SOURCE_UNAVAILABLE" in fresh.reasons:
            raise AdvisorError("Source unavailable. Repeat Find & modify to retry.")
        if replace(fresh, retrieved_at_utc=old.retrieved_at_utc) != old:
            raise AdvisorError("Source evidence changed. Review the file and license before using it.")
        decision = evaluate(record.asset, fresh, preferences, self.policy_loader())
        if decision.status != "eligible":
            raise AdvisorError("The source check could not confirm current evidence. Review the source.")
        return AdvisorRecord(record.asset, fresh)

    def viewing_preview(self, record):
        """Display-only thumbnail, never evidence or input to edit/export."""
        asset = record.asset
        data = self.thumbnail_fetch(asset.media_url, asset.discovery_id)
        if not data or len(data) > MAX_METADATA:
            raise AdvisorError("Invalid preview size.")
        with Image.open(BytesIO(data), formats=("PNG", "JPEG")) as image:
            if image.width * image.height > 2_000_000 or getattr(image, "n_frames", 1) != 1:
                raise AdvisorError("Unsupported thumbnail.")
            image.thumbnail((320, 240))
            output = BytesIO()
            image.convert("RGB").save(output, format="PNG")
            return output.getvalue()

    def preview(self, record, preferences):
        """Preview only policy-eligible exact originals; never use remote thumbnail URLs.

        This is a local display operation, not an editor authorization. Images are
        reverified and checked against the source hash before reducing to a PNG.
        """
        policy = self.policy_loader()
        old = record.evidence
        if evaluate(record.asset, old, preferences, policy).status != "eligible":
            raise AuthorizationError("Preview requires current policy eligibility. Review the reasons or refresh the search.")
        fresh = self.verifier.verify(record.asset)
        if (evaluate(record.asset, fresh, preferences, policy).status != "eligible"
                or old.snapshot_sha256 != fresh.snapshot_sha256):
            raise AuthorizationError("Source changed; search again before previewing.")
        data = self.media_fetch(fresh.media_url, media=True)
        validate_raster(data, fresh)
        if (self.policy_loader().digest != policy.digest
                or evaluate(record.asset, fresh, preferences, policy).status != "eligible"):
            raise AuthorizationError("Policy or eligibility changed; refresh the search.")
        with Image.open(BytesIO(data), formats=("PNG", "JPEG")) as image:
            image.thumbnail((320, 240))
            output = BytesIO()
            image.convert("RGB").save(output, format="PNG")
            return output.getvalue()


class AdvisorSession:
    """A retained search can be filtered/re-evaluated with no HTTP or model calls."""

    def __init__(self, policy_loader=Policy.load):
        self.policy_loader = policy_loader
        self.results = None
        self.preferences = Preferences()
        self.accepted = {}

    def preferences_for(self, index):
        accepted = self.accepted.get(index)
        if accepted and self.results and index < len(self.results.records):
            asset, base, preferences = accepted
            if self.results.records[index].asset is asset and base is self.preferences:
                return preferences
        return self.preferences

    @staticmethod
    def can_accept(decision):
        return decision.status == "blocked" and bool(decision.reason_codes) and set(decision.reason_codes) <= {
            "ATTRIBUTION_DECLINED", "SHARE_ALIKE_DECLINED"}

    def accept_terms(self, index):
        _, record, decision = self.rows()[index]
        if not self.can_accept(decision):
            return False
        preferences = replace(self.preferences, accepts_credit=True,
                              accepts_share_alike="SHARE_ALIKE_ASSET_SAME_LICENSE" in decision.obligations)
        if evaluate(record.asset, record.evidence, preferences, self.policy_loader()).status != "eligible":
            return False
        self.accepted[index] = (record.asset, self.preferences, preferences)
        return True

    def rows(self, status="all"):
        if status not in {"all", "eligible", "review", "blocked"}:
            raise ValueError("Unknown status filter.")
        policy = self.policy_loader()
        return [(index, record, decision) for index, record in enumerate(self.results.records if self.results else ())
                if (decision := evaluate(record.asset, record.evidence, self.preferences_for(index), policy)).status == status or status == "all"]

    @staticmethod
    def expired_only(record, decision):
        evidence = record.evidence
        if not evidence or evidence.reasons or decision.reason_codes != ("EVIDENCE_STALE",):
            return False
        # The policy also marks future dates and replaced media stale. Neither is a timeout.
        try:
            return datetime.fromisoformat(evidence.retrieved_at_utc) < utcnow()
        except (ValueError, TypeError):
            return False

    def counts(self):
        counts = dict(eligible=0, review=0, blocked=0)
        for _, _, decision in self.rows():
            counts[decision.status] += 1
        return counts


def display(value, maximum=2000):
    """Bound inert metadata and remove control/bidi formatting from visual labels."""
    import unicodedata
    if value is None or value == "":
        return "Unknown"
    return "".join(c for c in str(value) if not unicodedata.category(c).startswith("C"))[:maximum]
