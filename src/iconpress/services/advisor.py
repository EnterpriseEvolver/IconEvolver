"""UI-independent search, reclassification and bounded verified previews."""

from dataclasses import dataclass, replace
from io import BytesIO

from PIL import Image

from iconpress.discovery.commons import CommonsVerifier
from iconpress.discovery.network import NetworkError, fetch
from iconpress.discovery.commons_search import CommonsSearch
from iconpress.discovery.openverse import OpenverseClient
from iconpress.domain.assets import Asset
from iconpress.domain.verification import Evidence, Preferences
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
    def __init__(self, discovery=None, verifier=None, policy_loader=Policy.load, media_fetch=fetch, commons_search=None):
        self.commons_search = commons_search if commons_search is not None else CommonsSearch()
        self.discovery = discovery if discovery is not None else OpenverseClient()
        self.verifier = verifier if verifier is not None else CommonsVerifier()
        self.policy_loader, self.media_fetch = policy_loader, media_fetch

    def search(self, query, limit=10, source="wikimedia", progress=None, *, editing_preferences=None, plan=None):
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
                def discover(term):
                    if source == "commons_direct":
                        return self.commons_search.search(term, tuple(versions))
                    return self.discovery.search(term, 20, source="wikimedia", licenses=tuple(versions))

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
                terms = terms[:len(batches)]
                found = batches[0] if not plan else merge_searches(query, batches, plan)
                candidates = [a for a in found.assets if a.license_code in versions
                              and a.license_version == versions[a.license_code]
                              and a.width and a.height and a.width * a.height <= 16_000_000]
                candidates = candidates[:limit]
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

    def rows(self, status="all"):
        if status not in {"all", "eligible", "review", "blocked"}:
            raise ValueError("Unknown status filter.")
        policy = self.policy_loader()
        return [(index, record, decision) for index, record in enumerate(self.results.records if self.results else ())
                if (decision := evaluate(record.asset, record.evidence, self.preferences, policy)).status == status or status == "all"]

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
