"""UI-independent search, reclassification and bounded verified previews."""

from dataclasses import dataclass, field, replace
from datetime import datetime
from io import BytesIO

from PIL import Image

from iconevolver.discovery.commons import CommonsVerifier
from iconevolver.discovery.network import MAX_METADATA, NetworkError, fetch, fetch_thumbnail
from iconevolver.discovery.commons_search import CommonsSearch
from iconevolver.discovery.openverse import DiscoveryError, OpenverseClient, browser_response, parse_results, search_url
from iconevolver.domain.assets import Asset, LocalFilterPage, SearchResults
from iconevolver.domain.intent import SearchIntent
from iconevolver.domain.licenses import BY_VERSIONS
from iconevolver.domain.verification import Evidence, Preferences, utcnow
from iconevolver.policy.engine import Policy, evaluate
from iconevolver.services.search_plan import variants, title_score, graphic_score
from iconevolver.services.guard import AuthorizationError, MediaPin, validate_raster


@dataclass(frozen=True)
class SearchPages:
    feeds: tuple[tuple[str | None, str, int | str | LocalFilterPage], ...]
    page_size: int
    preferences: Preferences | None
    plan: SearchIntent | None
    all_licenses: bool
    buffered: tuple[Asset, ...] = ()


@dataclass(frozen=True)
class BrowserRecovery:
    url: str
    query: str
    term: str
    limit: int
    page_size: int
    wikimedia_only: bool
    batches: tuple[SearchResults, ...]
    preferences: Preferences | None
    plan: SearchIntent | None
    all_licenses: bool
    terms: tuple[str, ...]
    other_error: str
    feeds: tuple = ()


class AdvisorError(Exception):
    """Sanitized search failure for presentation clients."""

    def __init__(self, message, recovery=None):
        super().__init__(message)
        self.recovery = recovery

    @property
    def recovery_url(self):
        return self.recovery.url if self.recovery else ""


@dataclass(frozen=True)
class AdvisorRecord:
    asset: Asset
    evidence: Evidence | None
    media_pin: MediaPin = field(default_factory=MediaPin, compare=False, repr=False)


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
    recovery: BrowserRecovery | None = None
    imported_count: int = 0
    pages: SearchPages | None = None
    catalog_total: int | None = None
    display_order: tuple[int, ...] = ()

    @property
    def recovery_url(self):
        return self.recovery.url if self.recovery else ""


def merge_searches(query, batches, plan):
    """Interleave equal-ranked hits. A conflicting claim must survive filtering."""
    def claim(a):
        return a.normalized_license_uri, a.license_code, a.license_version, a.media_url

    indexed = {}
    commons_files = {}
    duplicates = sum(b.duplicates_removed for b in batches)
    for rank in range(max(len(b.assets) for b in batches)):
        for batch in batches:
            if rank >= len(batch.assets):
                continue
            asset = batch.assets[rank]
            identity = asset.canonical_source_id or asset.media_url or id(asset)
            # Commons direct uses page IDs while the index can use file titles.
            if asset.media_url and (asset.canonical_source_id or "").startswith("commons:"):
                identity = commons_files.setdefault(asset.media_url, identity)
            old = indexed.get(identity)
            if old is None:
                indexed[identity] = asset
                continue
            duplicates += 1
            if claim(old) != claim(asset) or "LICENSE_CONFLICT" in asset.warnings:
                indexed[identity] = replace(old, warnings=(*old.warnings, "LICENSE_CONFLICT"))
    ranked = list(indexed.values())
    if plan:
        ranked.sort(key=lambda a: title_score(a, plan), reverse=True)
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

    def search(self, query, limit=20, source="wikimedia", progress=None, *, editing_preferences=None, plan=None, all_licenses=False, on_results=None):
        if type(limit) is not int or not 1 <= limit <= 100:
            raise AdvisorError("Result limit must be between 1 and 100.")
        if source == "commons_direct" and editing_preferences is None:
            editing_preferences = Preferences()
        versions = self._versions(editing_preferences)
        licenses = tuple(versions) if editing_preferences and not all_licenses else ()
        terms = variants(plan) if plan and editing_preferences else (query,)
        page_size = 20 if editing_preferences else min(limit, 20)
        # An unfiltered Openverse request covers its whole index, including Wikimedia.
        sources = ("commons_direct", None) if source is None else (source,)
        batches, errors, feeds = [], [], []
        recovery = None
        completed = 0
        for catalog in sources:
            direct = catalog == "commons_direct"
            name = "Commons direct" if direct else "Openverse"
            for number, term in enumerate(terms, 1):
                if progress and (plan or source is None):
                    progress(f"Searching {name} for {term} ({number} of {len(terms)})")
                try:
                    if direct:
                        batch = self.commons_search.search(term, licenses)
                    elif editing_preferences:
                        batch = self.discovery.search(term, page_size, source=catalog, licenses=licenses)
                    else:
                        batch = self.discovery.search(term, page_size, source=catalog)
                except DiscoveryError as exc:
                    message = str(exc)
                    if source is None and not message.startswith(name):
                        message = f"{name}: {message}"
                    if not direct:
                        recovery = BrowserRecovery(
                            search_url(term, page_size, catalog, licenses), query.strip(), term,
                            limit, page_size, catalog == "wikimedia", tuple(batches),
                            editing_preferences, plan, all_licenses, terms[:max(completed, number)],
                            " ".join(errors), tuple(feeds))
                    errors.append(message)
                    break  # Stop variants for this service only.
                except ValueError as exc:
                    raise AdvisorError(str(exc)) from None
                batches.append(batch)
                if batch.continuation is not None:
                    feeds.append((catalog, term, batch.continuation))
                completed = max(completed, number)
        partial_error = " ".join(errors)
        if not batches:
            raise AdvisorError(partial_error, recovery)
        return self._evaluate_batches(query, batches, limit, progress, editing_preferences,
                                      plan, all_licenses, terms[:completed], partial_error, recovery,
                                      tuple(feeds), page_size, on_results)

    @staticmethod
    def _versions(editing_preferences):
        versions = {"cc0": ("1.0",)}
        if editing_preferences and editing_preferences.accepts_credit:
            versions["by"] = BY_VERSIONS
            if editing_preferences.accepts_share_alike:
                versions["by-sa"] = BY_VERSIONS
        return versions

    def import_browser_results(self, recovery: BrowserRecovery, text: str, progress=None):
        """Resume one failed query with untrusted metadata, never browser credentials."""
        try:
            raw = browser_response(text, recovery.url)
            batch = parse_results(raw, recovery.term, recovery.page_size, browser=True)
            if recovery.wikimedia_only and any(
                    a.source not in ("wikimedia", "wikimedia_commons") for a in batch.assets):
                raise AdvisorError("This search requires Wikimedia results. Copy the page opened by IconEvolver.")
        except DiscoveryError as exc:
            raise AdvisorError(str(exc)) from None
        except ValueError:
            raise AdvisorError("Invalid browser response. Copy the complete Openverse JSON again.") from None
        if not batch.assets:
            raise AdvisorError("The browser returned no images. Existing results are unchanged.")
        feeds = recovery.feeds
        if batch.continuation is not None:
            feeds += (("wikimedia" if recovery.wikimedia_only else None, recovery.term, batch.continuation),)
        results = self._evaluate_batches(
            recovery.query, (batch, *recovery.batches), recovery.limit, progress,
            recovery.preferences, recovery.plan, recovery.all_licenses, recovery.terms,
            recovery.other_error, None, feeds, recovery.page_size, None, imported=True)
        return replace(results, imported_count=batch.returned_count)

    def _evaluate_batches(self, query, batches, limit, progress, editing_preferences,
                          plan, all_licenses, terms, partial_error, recovery, feeds, page_size, on_results, *, imported=False):
        found = merge_searches(query.strip(), batches, plan) if len(batches) > 1 or feeds else batches[0]
        if any(batch.filename_only for batch in batches):
            partial_error = ("Commons full-text search was busy. Used filename prefixes for busy queries. "
                             + partial_error).strip()
        candidates = self._candidates(found.assets, editing_preferences, all_licenses)
        state = SearchPages(feeds, page_size, editing_preferences, plan, all_licenses, candidates)
        initial = AdvisorResults(found.query, (), found.returned_count, found.duplicates_removed,
                                 found.retrieved_at_utc, terms if plan and editing_preferences else (),
                                 partial_error=partial_error, recovery=recovery, pages=state,
                                 catalog_total=found.catalog_total if len(batches) == 1 and not recovery else None)
        # A manual clipboard import must never trigger another Openverse search.
        return self.load_more(initial, limit, progress, on_results, initial=True, fetch_pages=not imported)

    def _candidates(self, candidates, editing_preferences, all_licenses):
        versions = self._versions(editing_preferences)
        if editing_preferences:
            def matches(asset):
                return (asset.license_code in versions and asset.license_version in versions[asset.license_code]
                        and asset.width and asset.height and asset.width * asset.height <= 16_000_000)

            if all_licenses:
                candidates = sorted(candidates, key=lambda asset: not matches(asset))
            else:
                candidates = [asset for asset in candidates if matches(asset)]
        return tuple(candidates)

    def _next_round(self, state, progress):
        licenses = tuple(self._versions(state.preferences)) if state.preferences and not state.all_licenses else ()
        batches, feeds, errors = [], [], []
        failed = set()
        for catalog, term, token in state.feeds:
            if catalog in failed:
                feeds.append((catalog, term, token))
                continue
            direct = catalog == "commons_direct"
            name = "Commons direct" if direct else "Openverse"
            if progress:
                progress(f"Loading more from {name}...")
            try:
                if direct:
                    batch = self.commons_search.search(term, licenses, offset=token)
                else:
                    batch = self.discovery.search(term, state.page_size, source=catalog, licenses=licenses, page=token)
            except DiscoveryError as exc:
                errors.append(f"{name} page failed. {exc} Use Load more to retry.")
                failed.add(catalog)
                feeds.append((catalog, term, token))
                continue
            batches.append(batch)
            if batch.continuation is not None:
                feeds.append((catalog, term, batch.continuation))
        return batches, tuple(feeds), " ".join(errors)

    def load_more(self, results, count, progress=None, on_results=None, *, initial=False, fetch_pages=True):
        if type(count) is not int or not 1 <= count <= 100 or results.pages is None:
            raise AdvisorError("Choose a valid page size and run the search again.")
        state = results.pages
        records = list(results.records)
        target = len(records) + count
        plan, editing_preferences = state.plan, state.preferences
        current = results if initial or results.recovery else replace(results, partial_error="")
        # Bound each click even when filters reject every candidate or a source repeats a page.
        rounds = (count + 19) // 20 + 2 if fetch_pages else 0
        while len(records) < target:
            take = min(len(state.buffered), target - len(records))
            for asset in state.buffered[:take]:
                if progress:
                    progress(f"Checking original source {len(records) + 1} of up to {target}...")
                records.append(AdvisorRecord(asset, self.verifier.verify(asset)))
                if on_results:
                    on_results(replace(current, records=tuple(records), pages=None))
            state = replace(state, buffered=state.buffered[take:])
            if len(records) == target or not state.feeds or not rounds:
                break
            batches, feeds, error = self._next_round(state, progress)
            rounds -= 1
            if any(batch.filename_only for batch in batches) and "filename prefixes" not in current.partial_error:
                current = replace(current, partial_error=(current.partial_error +
                                  " Commons full-text search was busy. Used filename prefixes for busy queries.").strip())
            state = replace(state, feeds=feeds)
            if error:
                current = replace(current, partial_error=(current.partial_error + " " + error).strip())
                rounds = 0
            if not batches:
                break
            incoming = merge_searches(current.query, batches, plan)
            # Preserve indices and object identity for accepted terms. A newly conflicting
            # claim replaces the old asset, automatically invalidating its acceptance.
            existing = tuple(row.asset for row in records)
            combined = replace(incoming, assets=existing + incoming.assets)
            merged = merge_searches(current.query, (combined,), None)
            for index, asset in enumerate(merged.assets[:len(existing)]):
                if asset is not existing[index]:
                    records[index] = replace(records[index], asset=asset)
            pending = self._candidates(merged.assets[len(existing):], editing_preferences, state.all_licenses)
            state = replace(state, buffered=pending)
            current = replace(current, returned_count=current.returned_count + incoming.returned_count,
                              duplicates_removed=current.duplicates_removed + merged.duplicates_removed)
        previews = dict(results.previews)
        if initial and plan and editing_preferences and plan.style.lower() in {"cartoon", "line art", "clipart", "sketch", "comic book", "pixel art"}:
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
            order = sorted(range(len(records)), reverse=True, key=lambda i:
                           title_score(records[i].asset, plan) + scores.get(id(records[i]), 0))
            if on_results:
                current = replace(current, display_order=tuple(order))
            else:
                records = [records[i] for i in order]
            previews = {i: previews[id(r)] for i, r in enumerate(records) if id(r) in previews}
        return replace(current, records=tuple(records), previews=tuple(previews.items()),
                       pages=state if state.feeds or state.buffered else None)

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
        return replace(record, evidence=fresh)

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
        record.media_pin.check(data)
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
        if decision.reason_codes == ("FEDERAL_SCOPE",):
            return True
        return decision.status == "blocked" and bool(decision.reason_codes) and set(decision.reason_codes) <= {
            "ATTRIBUTION_DECLINED", "SHARE_ALIKE_DECLINED"}

    def accept_terms(self, index):
        _, record, decision = self.rows()[index]
        if not self.can_accept(decision):
            return False
        if decision.reason_codes == ("FEDERAL_SCOPE",):
            preferences = replace(self.preferences, federal_snapshot=record.evidence.snapshot_sha256)
        else:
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
