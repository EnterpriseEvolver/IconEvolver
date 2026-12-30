"""Offline advisor workflows. Synthetic source, bytes and injected transports."""

from dataclasses import replace
from datetime import timedelta
from hashlib import sha1, sha256
from io import BytesIO
from unittest.mock import MagicMock

from PIL import Image
import pytest

from iconevolver.discovery.normalize import normalize
from iconevolver.discovery.openverse import DiscoveryError
from iconevolver.domain.assets import SearchResults
from iconevolver.domain.verification import Evidence, Preferences, fingerprint, utcnow
from iconevolver.policy.engine import Policy, evaluate
from iconevolver.services.advisor import AdvisorError, AdvisorRecord, AdvisorResults, AdvisorService, AdvisorSession, display
from iconevolver.services.guard import AuthorizationError


@pytest.fixture
def record():
    buffer = BytesIO()
    Image.new("RGB", (80, 40), "teal").save(buffer, format="PNG")
    data = buffer.getvalue()
    asset = normalize(dict(id="synthetic-advisor", title="Synthetic rectangle", creator="Synthetic Creator",
        foreign_landing_url="https://commons.wikimedia.org/wiki/File:Synthetic.png",
        url="https://upload.wikimedia.org/wikipedia/commons/a/ab/Synthetic.png",
        license_url="https://creativecommons.org/licenses/by-sa/4.0/", license="by-sa", license_version="4.0",
        source="wikimedia", provider="wikimedia", width=80, height=40))
    evidence = Evidence(fingerprint(asset), asset.canonical_source_id, "wikimedia_commons", 123, 456,
        "2026-01-01T00:00:00+00:00", asset.media_url, sha1(data, usedforsecurity=False).hexdigest(), "image/png", 80, 40,
        asset.declared_license_uri, "Synthetic Creator", "Synthetic Creator", (), utcnow().isoformat(),
        "{}", sha256(b"{}").hexdigest(), ())
    return AdvisorRecord(asset, evidence), data


def session_with(record, policy_loader=Policy.load):
    session = AdvisorSession(policy_loader)
    session.results = AdvisorResults("synthetic", (record,), 1, 0, utcnow().isoformat())
    session.preferences = Preferences("commercial", "MIT", True, True)
    return session


def test_reclassification_and_counts_do_not_refetch(record):
    item, _ = record
    discovery, verifier = MagicMock(), MagicMock()
    discovery.search.return_value = SearchResults("synthetic", (item.asset,), 1, 0, utcnow().isoformat())
    verifier.verify.return_value = item.evidence
    service = AdvisorService(discovery, verifier)
    progress = MagicMock()
    session = session_with(item)
    session.results = service.search("synthetic", 1, progress=progress)
    assert session.counts() == dict(eligible=1, review=0, blocked=0)
    session.preferences = replace(session.preferences, accepts_credit=False)
    assert session.rows("eligible") == []
    assert session.counts() == dict(eligible=0, review=0, blocked=1)
    assert "ATTRIBUTION_DECLINED" in session.rows("blocked")[0][2].reason_codes
    session.preferences = Preferences("brand", "MIT", True, True)
    assert session.counts() == dict(eligible=0, review=1, blocked=0)
    discovery.search.assert_called_once_with("synthetic", 1, source="wikimedia")
    verifier.verify.assert_called_once_with(item.asset)
    progress.assert_called_once()


def test_expiry_and_invalid_policy_reclassified(record):
    item, _ = record
    expired = replace(item, evidence=replace(item.evidence, retrieved_at_utc=(utcnow()-timedelta(hours=1)).isoformat()))
    assert "EVIDENCE_STALE" in session_with(expired).rows()[0][2].reason_codes
    assert session_with(item, lambda: Policy("{}")).counts()["blocked"] == 1


def test_mixed_counts_filters_and_missing_evidence(record):
    item, _ = record
    missing = replace(item, evidence=None)
    blocked = replace(item, asset=replace(item.asset, declared_license_uri="https://creativecommons.org/licenses/by-nc/4.0/"))
    session = session_with(item)
    session.results = replace(session.results, records=(item, missing, blocked), returned_count=50)
    assert session.counts() == dict(eligible=1, review=1, blocked=1)
    assert len(session.rows("all")) == 3  # counts reflect evaluated records, not remote total
    assert session.rows("review")[0][0] == 1
    with pytest.raises(ValueError): session.rows("approved")


def test_empty_and_search_failure():
    discovery = MagicMock()
    discovery.search.return_value = SearchResults("none", (), 0, 0, utcnow().isoformat())
    service = AdvisorService(discovery, MagicMock())
    session = AdvisorSession()
    session.results = service.search("none")
    assert session.rows() == [] and sum(session.counts().values()) == 0
    service.verifier.verify.assert_not_called()
    discovery.search.side_effect = DiscoveryError("Openverse timed out; retry the search.")
    with pytest.raises(AdvisorError, match="timed out"): service.search("none")


def test_verified_preview_is_reduced_locally(record):
    item, data = record
    verifier, fetch = MagicMock(), MagicMock(return_value=data)
    verifier.verify.return_value = item.evidence
    service = AdvisorService(verifier=verifier, media_fetch=fetch)
    output = service.preview(item, Preferences(accepts_credit=True, accepts_share_alike=True))
    with Image.open(BytesIO(output)) as image:
        assert image.format == "PNG" and image.size == (80, 40)
    fetch.assert_called_once_with(item.evidence.media_url, media=True)


@pytest.mark.parametrize("case", ["declined", "missing", "changed", "bytes", "policy-change"])
def test_preview_fail_closed(record, case):
    item, data = record
    verifier, fetch = MagicMock(), MagicMock(return_value=data)
    verifier.verify.return_value = item.evidence
    prefs = Preferences(accepts_credit=True, accepts_share_alike=True)
    loader = MagicMock(return_value=Policy.load())
    if case == "declined": prefs = replace(prefs, accepts_credit=False)
    if case == "missing": item = replace(item, evidence=None)
    if case == "changed": verifier.verify.return_value = replace(item.evidence, revision=999, snapshot="changed")
    if case == "bytes": fetch.return_value = b"<svg>not raster</svg>"
    if case == "policy-change": loader.side_effect = [Policy.load(), Policy("{}")]
    service = AdvisorService(verifier=verifier, media_fetch=fetch, policy_loader=loader)
    with pytest.raises(AuthorizationError): service.preview(item, prefs)
    if case in {"declined", "missing", "changed"}: fetch.assert_not_called()


def test_display_inert_bounded_control_free():
    assert display(None) == "Unknown"
    assert display("abc\x00\u202edef", 5) == "abcde"
    assert display("<script>text</script>") == "<script>text</script>"


def test_expanded_search_dedup_conflicts_and_visual_ranking(record):
    from iconevolver.services.search_plan import plan_search, variants
    plan = plan_search("printing press cartoon")
    assert plan.search_terms == "printing press" and "cartoon" in plan.edit_prompt
    assert variants(plan) == ("printing press cartoon", '"printing press"', "letterpress", "Gutenberg press")
    row, png = record
    discovery, verifier = MagicMock(), MagicMock()
    discovery.search.return_value = SearchResults("test", (row.asset,), 1, 0, utcnow().isoformat())
    verifier.verify.return_value = row.evidence
    svc = AdvisorService(discovery, verifier, media_fetch=MagicMock(return_value=png))
    result = svc.search("printing press cartoon", 2, plan=plan, editing_preferences=Preferences(accepts_credit=True, accepts_share_alike=True))
    assert len(result.records) == 1 and result.duplicates_removed == 3
    assert len(result.previews) == 1 and discovery.search.call_count == 4
    batch = discovery.search.return_value
    discovery.search.side_effect = [batch, replace(batch, assets=(replace(row.asset, license_version="2.0"),)), batch, batch]
    result = svc.search("test", 2, plan=plan, editing_preferences=Preferences(accepts_credit=True, accepts_share_alike=True))
    assert "LICENSE_CONFLICT" in result.records[0].asset.warnings and not result.previews


def test_rank_matches_before_unrelated_titles(record):
    from iconevolver.services.search_plan import plan_search, title_score, graphic_score
    plan = plan_search("printing press cartoon")
    assert title_score(replace(record[0].asset, title="Vintage printing press"), plan) > title_score(record[0].asset, plan)
    assert graphic_score(record[1]) == 0


def test_stop_expansion_on_challenge_keep_completed_batch(record):
    from iconevolver.services.search_plan import plan_search
    plan = plan_search("cartoon of a printing press")
    assert plan.search_terms == "printing press"
    row, _ = record
    discovery, verifier = MagicMock(), MagicMock()
    discovery.search.side_effect = [SearchResults("test", (row.asset,), 1, 0, utcnow().isoformat()),
                                    DiscoveryError("HTTP 403")]
    verifier.verify.return_value = row.evidence
    svc = AdvisorService(discovery, verifier, media_fetch=MagicMock(side_effect=OSError))
    found = svc.search("test", 1, plan=plan, editing_preferences=Preferences(accepts_credit=True, accepts_share_alike=True))
    assert found.partial_error == "HTTP 403" and len(found.records) == 1
    assert discovery.search.call_count == 2 and len(found.searches) == 1


def test_view_only_never_downloads_an_original(record):
    item, png = record
    original = MagicMock()
    thumbnail = MagicMock(return_value=png)
    service = AdvisorService(media_fetch=original, thumbnail_fetch=thumbnail)
    assert service.viewing_preview(item).startswith(b"\x89PNG")
    for invalid in (b"<svg/>", b"x" * 2_000_001):
        thumbnail.return_value = invalid
        with pytest.raises((AdvisorError, OSError)):
            service.viewing_preview(item)
    original.assert_not_called()


def test_future_and_replaced_media_are_not_timer_expiry(record):
    row, _ = record
    session = session_with(row)
    for bad in (replace(row.evidence, retrieved_at_utc=(utcnow() + timedelta(days=1)).isoformat()),
                replace(row.evidence, reasons=("EVIDENCE_STALE",))):
        item = replace(row, evidence=bad)
        decision = evaluate(item.asset, bad, session.preferences, Policy.load())
        assert decision.reason_codes == ("EVIDENCE_STALE",)
        assert not session.expired_only(item, decision)


def test_all_sources_interleaves_and_checks_conflicts_before_limit(record):
    item, _ = record
    asset = item.asset
    other = replace(asset, canonical_source_id="commons:pageid:8", media_url="other")
    extra = replace(asset, canonical_source_id="commons:pageid:9", media_url="extra")
    discovery, direct, verifier = MagicMock(), MagicMock(), MagicMock()
    batch = SearchResults("test", (asset, extra), 2, 0, utcnow().isoformat())
    discovery.search.return_value = batch
    direct.search.return_value = replace(batch, assets=(other, replace(asset, canonical_source_id="commons:pageid:123", license_version="2.0")))
    result = AdvisorService(discovery, verifier, commons_search=direct).search("test", 2, source=None)
    discovery.search.assert_called_once_with("test", 2, source=None)
    direct.search.assert_called_once_with("test", ())
    assert result.returned_count == 4 and result.duplicates_removed == 1
    assert "LICENSE_CONFLICT" in result.records[1].asset.warnings
    assert result.records[0].asset == other and verifier.verify.call_count == 2
    assert not result.partial_error and not result.recovery_url


def test_all_sources_keeps_other_service_and_respects_filters(record):
    item, _ = record
    discovery, direct = MagicMock(), MagicMock()
    batch = SearchResults("test", (item.asset,), 1, 0, utcnow().isoformat())
    discovery.search.return_value = batch
    direct.search.side_effect = DiscoveryError("offline")
    svc = AdvisorService(discovery, MagicMock(), commons_search=direct)
    result = svc.search("test", source=None)
    assert result.records and "Commons direct" in result.partial_error and not result.recovery_url
    discovery.search.side_effect = DiscoveryError("HTTP 403")
    with pytest.raises(AdvisorError, match="Commons direct.*Openverse.*403") as failure:
        svc.search("test", source=None)
    assert failure.value.recovery_url.startswith("https://api.openverse.org/v1/images/?")
    direct.search.side_effect = None
    direct.search.return_value = batch
    result = svc.search("test", source=None, editing_preferences=Preferences(accepts_credit=False))
    direct.search.assert_called_with("test", ("cc0",))
    assert not result.records and "license=cc0" in result.recovery_url
    discovery.search.side_effect = None
    discovery.search.return_value = replace(batch, assets=(), returned_count=0)
    result = svc.search("test", source=None)
    assert result.records and not result.partial_error


def test_browser_import_reuses_batches_and_blocks_conflicting_claim(record):
    import json
    item, _ = record
    direct, discovery, verifier = MagicMock(), MagicMock(), MagicMock()
    calls = []
    direct.search.side_effect = lambda *_: calls.append("commons") or SearchResults(
        "test", (item.asset,), 1, 0, utcnow().isoformat())
    def blocked(*args, **kwargs):
        calls.append("openverse")
        raise DiscoveryError("HTTP 403")
    discovery.search.side_effect = blocked
    svc = AdvisorService(discovery, verifier, commons_search=direct)
    result = svc.search("test", source=None)
    data = {"id": "12345678-1234-4234-8234-123456789abc", "source": "wikimedia",
            "provider": "wikimedia", "foreign_landing_url": item.asset.source_page_url,
            "url": item.asset.media_url, "license": "cc0", "license_version": "1.0",
            "license_url": "https://creativecommons.org/publicdomain/zero/1.0/"}
    merged = svc.import_browser_results(result.recovery, json.dumps({"results": [data]}))
    assert calls == ["commons", "openverse"]
    assert not merged.recovery and merged.duplicates_removed == 1
    assert verifier.verify.call_count == 2
    assert "LICENSE_CONFLICT" in merged.records[0].asset.warnings


def test_browser_import_rejects_invalid_input_before_verification():
    discovery, verifier = MagicMock(), MagicMock()
    discovery.search.side_effect = DiscoveryError("HTTP 403")
    svc = AdvisorService(discovery, verifier)
    with pytest.raises(AdvisorError) as failure:
        svc.search("test", limit=1)
    for value in ("<html>private</html>", "x" * 2_000_001, '{"results":[]}', '{"results":[{}]}',
                  '{"results":[],"results":[{}]}', '{"results":[{"id":"a","source":"flickr"}]}',
                  '{"results":[{"id":"a","source":"wikimedia"},{"id":"b","source":"wikimedia"}]}'):
        with pytest.raises(AdvisorError) as invalid:
            svc.import_browser_results(failure.value.recovery, value)
        assert "private" not in str(invalid.value)
    verifier.verify.assert_not_called()
    discovery.search.assert_called_once()


# Synthetic representation of Edge Select All on the Openverse browsable API.
BROWSER_PAGE = """Django REST framework
Spectacular Redoc
/ Image List
GET
Extra Actions
Image List
Viewset for all endpoints pertaining to images.
GET /v1/images/?page=1&page_size=20&q=red+panda
HTTP 200 OK
Allow: GET, HEAD, OPTIONS
Content-Type: application/json
Vary: Accept
X-RateLimit-Available-anon_burst: 99

{
    "result_count": 240,
    "page_count": 12,
    "page_size": 20,
    "page": 1,
    "results": [
        {
            "id": "12345678-1234-4234-8234-123456789abc",
            "title": "Synthetic {panda}",
            "source": "flickr",
            "provider": "flickr"
        }
    ]
}
"""


@pytest.mark.parametrize("page", [
    BROWSER_PAGE,
    BROWSER_PAGE.replace("Spectacular Redoc\n/ Image List", "Spectacular Redoc Image List") + "\nBack to top",
    "Pretty-print\n" + BROWSER_PAGE[BROWSER_PAGE.index("{"):],
])
def test_import_edge_select_all(page):
    discovery, direct, verifier = MagicMock(), MagicMock(), MagicMock()
    discovery.search.side_effect = DiscoveryError("HTTP 403")
    direct.search.return_value = SearchResults("red panda", (), 0, 0, utcnow().isoformat())
    svc = AdvisorService(discovery, verifier, commons_search=direct)
    recovery = svc.search("red panda", source=None, editing_preferences=Preferences(), all_licenses=True).recovery
    result = svc.import_browser_results(recovery, page.replace("\n", "\r\n"))
    assert result.imported_count == 1
    assert result.records[0].asset.title == "Synthetic {panda}"
    verifier.verify.assert_called_once_with(result.records[0].asset)
    discovery.search.assert_called_once()
    direct.search.assert_called_once()
    assert not result.recovery


@pytest.mark.parametrize("bad", [
    BROWSER_PAGE + "\n[]", BROWSER_PAGE + "\n<script>bad</script>",
    BROWSER_PAGE.replace("red+panda", "different"), BROWSER_PAGE.replace("200 OK", "403 Forbidden"),
    BROWSER_PAGE.replace("application/json", "text/html"), BROWSER_PAGE[:-6],
    BROWSER_PAGE + '{"results":[]}', BROWSER_PAGE.replace("/v1/images/", "/v1/audio/"),
    BROWSER_PAGE.replace('"page": 1', '"page": 1, "page": 2'),
])
def test_browser_wrapper_rejects_unrelated_or_invalid_response(bad):
    discovery, verifier = MagicMock(), MagicMock()
    discovery.search.side_effect = DiscoveryError("HTTP 403")
    svc = AdvisorService(discovery, verifier, commons_search=discovery)
    with pytest.raises(AdvisorError) as failure:
        svc.search("red panda", 20, source=None)
    with pytest.raises(AdvisorError):
        svc.import_browser_results(failure.value.recovery, bad)
    verifier.verify.assert_not_called()

def test_preview_binds_record_to_image_bytes_even_if_legacy_metadata_agrees(record):
    item, data = record
    verifier = MagicMock()
    verifier.verify.return_value = item.evidence
    fetch = MagicMock(return_value=data)
    service = AdvisorService(verifier=verifier, media_fetch=fetch)
    prefs = Preferences(accepts_credit=True, accepts_share_alike=True)
    assert service.preview(item, prefs)
    assert service.preview(replace(item), prefs)
    with pytest.raises(AuthorizationError, match="changed"):
        replace(item).media_pin.check(data + b"changed")
    assert service.preview(item, prefs)
