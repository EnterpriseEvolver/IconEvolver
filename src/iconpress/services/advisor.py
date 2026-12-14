"""UI-independent search, reclassification and bounded verified previews."""

from dataclasses import dataclass
from io import BytesIO

from PIL import Image

from iconpress.discovery.commons import CommonsVerifier
from iconpress.discovery.network import fetch
from iconpress.discovery.commons_search import CommonsSearch
from iconpress.discovery.openverse import OpenverseClient
from iconpress.domain.assets import Asset
from iconpress.domain.verification import Evidence, Preferences
from iconpress.policy.engine import Policy, evaluate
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


class AdvisorService:
    def __init__(self, discovery=None, verifier=None, policy_loader=Policy.load, media_fetch=fetch, commons_search=None):
        self.commons_search = commons_search if commons_search is not None else CommonsSearch()
        self.discovery = discovery if discovery is not None else OpenverseClient()
        self.verifier = verifier if verifier is not None else CommonsVerifier()
        self.policy_loader, self.media_fetch = policy_loader, media_fetch

    def search(self, query, limit=10, source="wikimedia", progress=None, *, editing_preferences=None):
        from iconpress.discovery.openverse import DiscoveryError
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
                if source == "commons_direct":
                    found = self.commons_search.search(query, tuple(versions))
                else:
                    found = self.discovery.search(query, 20, source="wikimedia", licenses=tuple(versions))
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
        return AdvisorResults(found.query, tuple(records), found.returned_count,
                              found.duplicates_removed, found.retrieved_at_utc)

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
