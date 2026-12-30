"""Synthetic source metadata and generated rasters only; no live requests."""

from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
from hashlib import sha1
from io import BytesIO
import json
from unittest.mock import MagicMock, patch

from PIL import Image
import pytest

from iconevolver.discovery.commons import CommonsVerifier
from iconevolver.discovery.network import NetworkError
from iconevolver.discovery.normalize import normalize, source_identity
from iconevolver.domain.verification import Preferences, utcnow
from iconevolver.policy.engine import Policy, evaluate
from iconevolver.services.guard import AuthorizationError, GuardedEditor, validate_raster


@pytest.fixture
def sample():
    stream = BytesIO()
    Image.new("RGB", (8, 8), "blue").save(stream, format="PNG")
    image = stream.getvalue()
    record = {
        "id": "synthetic-m2", "title": "Synthetic blue square", "creator": "Synthetic Creator",
        "provider": "wikimedia", "source": "wikimedia",
        "foreign_landing_url": "https://commons.wikimedia.org/wiki/File:Synthetic_square.png",
        "url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/Synthetic_square.png",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "license": "by", "license_version": "4.0", "width": 8, "height": 8,
        "indexed_on": "2026-01-01T00:00:00Z",
    }
    metadata = {
        "Artist": {"value": '<a href="https://example.invalid">Synthetic Creator</a>'},
        "Attribution": {"value": "Synthetic Creator"},
        "LicenseUrl": {"value": record["license_url"]},
        "LicenseShortName": {"value": "CC BY 4.0"},
        "UsageTerms": {"value": "Creative Commons Attribution 4.0"},
        "Restrictions": {"value": ""},
    }
    page = {"pageid": 1234, "ns": 6, "title": "File:Synthetic square.png",
            "revisions": [{"revid": 4567, "timestamp": "2026-01-01T00:00:00Z"}],
            "imageinfo": [{"url": record["url"], "descriptionurl": record["foreign_landing_url"],
                           "width": 8, "height": 8, "sha1": sha1(image, usedforsecurity=False).hexdigest(),
                           "mime": "image/png", "timestamp": "2025-01-01T00:00:00Z", "extmetadata": metadata}]}
    return record, {"query": {"pages": [page]}}, image


def verifier(payload):
    return CommonsVerifier(MagicMock(return_value=json.dumps(payload).encode()))


def ready(sample):
    record, payload, image = sample
    asset = normalize(record)
    source = verifier(payload)
    evidence = source.verify(asset)
    preferences = Preferences(accepts_credit=True, accepts_share_alike=True)
    return asset, source, evidence, preferences


def test_exact_source_and_policy(sample):
    asset, source, evidence, preferences = ready(sample)
    assert evidence.reasons == ()
    assert evidence.revision == 4567 and evidence.page_id == 1234
    assert evidence.creator == "Synthetic Creator"
    decision = evaluate(asset, evidence, preferences, Policy.load())
    assert decision.status == "eligible" and decision.reason_codes == ("ELIGIBLE",)
    assert decision.policy_version == "0.4.1" and decision.screening_status == "not screened"
    assert "CREDIT_CREATOR" in decision.obligations


@pytest.mark.parametrize("code,version,label,path", [
    ("cc0", "1.0", "CC0", "publicdomain/zero/1.0"),
    ("by", "4.0", "CC BY 4.0", "licenses/by/4.0"),
    ("by-sa", "4.0", "CC BY-SA 4.0", "licenses/by-sa/4.0"),
])
def test_supported_licenses(sample, code, version, label, path):
    record, payload, _ = sample
    uri = f"https://creativecommons.org/{path}/"
    record.update(license=code, license_version=version, license_url=uri)
    meta = payload["query"]["pages"][0]["imageinfo"][0]["extmetadata"]
    meta["LicenseUrl"]["value"] = uri
    meta["LicenseShortName"]["value"] = label
    asset, _, evidence, prefs = ready(sample)
    decision = evaluate(asset, evidence, prefs, Policy.load())
    assert decision.status == "eligible"
    assert ("SHARE_ALIKE_ASSET_SAME_LICENSE" in decision.obligations) == (code == "by-sa")
    assert ("CREDIT_CREATOR" in decision.obligations) == (code != "cc0")


def test_preferences_reevaluate_without_network(sample):
    asset, source, evidence, prefs = ready(sample)
    source.transport.reset_mock()
    assert evaluate(asset, evidence, prefs, Policy.load()).status == "eligible"
    declined = evaluate(asset, evidence, replace(prefs, accepts_credit=False), Policy.load())
    assert "ATTRIBUTION_DECLINED" in declined.reason_codes and declined.status == "blocked"
    brand = evaluate(asset, evidence, replace(prefs, intended_use="brand"), Policy.load())
    assert brand.status == "review" and "BRAND_REVIEW" in brand.reason_codes
    assert brand.intent_fingerprint != declined.intent_fingerprint
    source.transport.assert_not_called()


def test_share_alike_declined(sample):
    record, payload, _ = sample
    record.update(license="by-sa", license_url="https://creativecommons.org/licenses/by-sa/4.0/")
    meta = payload["query"]["pages"][0]["imageinfo"][0]["extmetadata"]
    meta["LicenseUrl"]["value"] = record["license_url"]
    meta["LicenseShortName"]["value"] = "CC BY-SA 4.0"
    asset, _, evidence, prefs = ready(sample)
    decision = evaluate(asset, evidence, replace(prefs, accepts_share_alike=False), Policy.load())
    assert decision.status == "blocked" and "SHARE_ALIKE_DECLINED" in decision.reason_codes


@pytest.mark.parametrize("uri", ["https://creativecommons.org/licenses/by/3.0/us/", "https://creativecommons.org/licenses/by-nc/4.0/", "https://creativecommons.org/licenses/by-nd/4.0/", "https://example.invalid/license", "https://creativecommons.org/licenses/by-sa/2.1/"])
def test_unsupported_never_pass(sample, uri):
    record, _, _ = sample
    record["license_url"] = uri
    asset, _, evidence, prefs = ready(sample)
    decision = evaluate(asset, evidence, prefs, Policy.load())
    assert decision.status == "blocked" and "LICENSE_UNSUPPORTED" in decision.reason_codes


def test_public_domain_requires_validator(sample):
    record, payload, _ = sample
    uri = "https://creativecommons.org/publicdomain/mark/1.0/"
    record.update(license_url=uri, license="pdm", license_version="1.0")
    meta = payload["query"]["pages"][0]["imageinfo"][0]["extmetadata"]
    meta["LicenseUrl"]["value"] = uri
    meta["LicenseShortName"]["value"] = "Public domain"
    asset, _, evidence, prefs = ready(sample)
    decision = evaluate(asset, evidence, prefs, Policy.load())
    assert decision.status == "review" and "PUBLIC_DOMAIN_UNVERIFIED" in decision.reason_codes


@pytest.mark.parametrize("field,value,reason", [
    ("url", "https://evil.invalid/image.png", "SOURCE_UNAVAILABLE"),
    ("url", "https://upload.wikimedia.org/wikipedia/commons/a/ab/Replacement.png", "IDENTITY_MISMATCH"),
    ("width", 9, "IDENTITY_MISMATCH"), ("timestamp", "2026-02-01T00:00:00Z", "EVIDENCE_STALE"),
    ("sha1", "", "SOURCE_UNAVAILABLE"), ("mime", "image/svg+xml", "THIRD_PARTY_RESTRICTION"),
])
def test_changed_source_fail_closed(sample, field, value, reason):
    _, payload, _ = sample
    payload["query"]["pages"][0]["imageinfo"][0][field] = value
    asset, _, evidence, prefs = ready(sample)
    decision = evaluate(asset, evidence, prefs, Policy.load())
    assert decision.status != "eligible" and reason in decision.reason_codes


@pytest.mark.parametrize("field,value,reason", [
    ("LicenseUrl", "", "LICENSE_MISSING"),
    ("LicenseUrl", "https://creativecommons.org/licenses/by-sa/4.0/", "LICENSE_CONFLICT"),
    ("LicenseUrl", "https://creativecommons.org/licenses/by/4.0/ OR CC0", "LICENSE_CONFLICT"),
    ("LicenseShortName", "CC BY 4.0 or GFDL", "LICENSE_CONFLICT"),
    ("Artist", "Another creator", "THIRD_PARTY_RESTRICTION"),
    ("Restrictions", "Trademark", "THIRD_PARTY_RESTRICTION"),
    ("Artist", "", "LICENSE_MISSING"),
])
def test_missing_ambiguous_restricted_metadata(sample, field, value, reason):
    _, payload, _ = sample
    payload["query"]["pages"][0]["imageinfo"][0]["extmetadata"][field] = {"value": value}
    asset, _, evidence, prefs = ready(sample)
    decision = evaluate(asset, evidence, prefs, Policy.load())
    assert decision.status != "eligible" and reason in decision.reason_codes


@pytest.mark.parametrize("payload", [{}, {"error": {}}, {"query": {"pages": []}}, {"query": {"pages": [{"missing": True}]}}, {"query": {"redirects": [{}]}}])
def test_missing_redirected_source(sample, payload):
    asset = normalize(sample[0])
    evidence = verifier(payload).verify(asset)
    assert evaluate(asset, evidence, Preferences(), Policy.load()).status != "eligible"


def test_invalid_network_response(sample):
    asset = normalize(sample[0])
    for raw in (b"bad json", b"[]", b'{"query":{},"query":{}}', b"x" * 2_000_001):
        evidence = CommonsVerifier(lambda url: raw).verify(asset)
        assert "SOURCE_UNAVAILABLE" in evidence.reasons
    transport = MagicMock(side_effect=NetworkError("source offline"))
    assert "SOURCE_UNAVAILABLE" in CommonsVerifier(transport).verify(asset).reasons


def test_exact_pageid_title_and_tracking(sample):
    record, payload, _ = sample
    record["foreign_landing_url"] = "https://commons.wikimedia.org/w/index.php?curid=1234"
    info = payload["query"]["pages"][0]["imageinfo"][0]
    info["url"] += "?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original"
    payload["continue"] = {"rvcontinue": "older-revision"}
    asset, source, evidence, prefs = ready(sample)
    assert source_identity(record["foreign_landing_url"]) == "commons:pageid:1234"
    assert "pageids=1234" in source.transport.call_args.args[0]
    assert evidence.reasons == ()
    assert evaluate(asset, evidence, prefs, Policy.load()).status == "eligible"
    payload["query"]["pages"][0]["pageid"] = 9999
    assert "IDENTITY_MISMATCH" in source.verify(asset).reasons or "IDENTITY_MISMATCH" in verifier(payload).verify(asset).reasons


@pytest.mark.parametrize("change", ["source", "title", "query"])
def test_unapproved_or_ambiguous_source_no_network(sample, change):
    record = sample[0]
    if change == "source":
        record["provider"] = "flickr"
    elif change == "title":
        record["foreign_landing_url"] += "|File:Other.png"
    else:
        record["foreign_landing_url"] += "?oldid=1"
    source = verifier(sample[1])
    evidence = source.verify(normalize(record))
    assert evidence.reasons
    source.transport.assert_not_called()


@pytest.mark.parametrize("field", ["snapshot", "asset_fingerprint", "source_id", "media_url"])
def test_tampered_evidence(sample, field):
    asset, _, evidence, prefs = ready(sample)
    assert evaluate(asset, replace(evidence, **{field: "tampered"}), prefs, Policy.load()).status != "eligible"


@pytest.mark.parametrize("age", [timedelta(minutes=16), timedelta(minutes=-1)])
def test_expired_future_evidence(sample, age):
    asset, _, evidence, prefs = ready(sample)
    evidence = replace(evidence, retrieved_at_utc=(utcnow() - age).isoformat())
    decision = evaluate(asset, evidence, prefs, Policy.load())
    assert decision.status == "review" and "EVIDENCE_STALE" in decision.reason_codes


@pytest.mark.parametrize("field,value", [("allow_review_override", True), ("schema_version", True), ("policy_version", "9.0"), ("require_license_corroboration", False), ("default_decision", "eligible"), ("rules", []), ("extra", "value")])
def test_invalid_policy_disables_approval(sample, field, value):
    data = json.loads(Policy.load().document)
    data[field] = value
    asset, _, evidence, prefs = ready(sample)
    decision = evaluate(asset, evidence, prefs, Policy(json.dumps(data)))
    assert decision.status == "blocked" and "POLICY_INVALID" in decision.reason_codes


def test_missing_policy_and_duplicate_keys(sample, tmp_path):
    asset, _, evidence, prefs = ready(sample)
    for policy in (Policy.load(tmp_path / "missing"), Policy('{"schema_version":1,"schema_version":2}')):
        assert "POLICY_INVALID" in evaluate(asset, evidence, prefs, policy).reason_codes


def test_guard_valid_bytes_only(sample):
    asset, source, evidence, prefs = ready(sample)
    editor, downloader = MagicMock(), MagicMock(return_value=sample[2])
    result, digest, decision = GuardedEditor(source, editor, media_fetch=downloader).edit(asset, evidence, prefs, "blue")
    editor.edit.assert_called_once_with(sample[2], "blue")
    assert len(digest) == 64 and decision.status == "eligible"
    assert source.transport.call_count == 3  # initial plus before/after download


@pytest.mark.parametrize("case", ["credit", "brand", "missing", "stale", "policy", "asset", "source", "bytes", "network", "changed-policy"])
def test_guard_never_calls_editor_on_rejection(sample, case):
    asset, source, evidence, prefs = ready(sample)
    editor, downloader = MagicMock(), MagicMock(return_value=sample[2])
    loader = MagicMock(return_value=Policy.load())
    if case == "credit": prefs = replace(prefs, accepts_credit=False)
    if case == "brand": prefs = replace(prefs, intended_use="brand")
    if case == "missing": evidence = None
    if case == "stale": evidence = replace(evidence, retrieved_at_utc="2000-01-01T00:00:00+00:00")
    if case == "policy": loader.return_value = Policy("")
    if case == "asset": asset = replace(asset, title="UI changed asset")
    if case == "source":
        changed = deepcopy(sample[1])
        changed["query"]["pages"][0]["revisions"][0]["revid"] += 1
        source.transport.return_value = json.dumps(changed).encode()
    if case == "bytes": downloader.return_value = b"not the source image"
    if case == "network": downloader.side_effect = NetworkError("offline")
    if case == "changed-policy": loader.side_effect = [Policy.load(), Policy("")]
    with pytest.raises(AuthorizationError):
        GuardedEditor(source, editor, loader, downloader).edit(asset, evidence, prefs, "test")
    editor.edit.assert_not_called()
    if case in {"credit", "brand", "missing", "stale", "policy", "asset", "source"}:
        downloader.assert_not_called()


def test_change_during_download_blocks(sample):
    asset, source, evidence, prefs = ready(sample)
    editor = MagicMock()
    changed = deepcopy(sample[1])
    changed["query"]["pages"][0]["revisions"][0]["revid"] += 1
    source.transport.side_effect = [json.dumps(sample[1]).encode(), json.dumps(changed).encode()]
    with pytest.raises(AuthorizationError):
        GuardedEditor(source, editor, media_fetch=lambda *a, **kw: sample[2]).edit(asset, evidence, prefs, "test")
    editor.edit.assert_not_called()


@pytest.mark.parametrize("data", [b"<svg><script/></svg>", b"<html>not image</html>", b"\x89PNG\r\n\x1a\ntruncated"])
def test_bad_image_content(sample, data):
    _, _, evidence, _ = ready(sample)
    with pytest.raises(AuthorizationError):
        validate_raster(data, replace(evidence, media_sha1=sha1(data, usedforsecurity=False).hexdigest()))


def test_pixel_and_byte_limits(sample):
    _, _, evidence, _ = ready(sample)
    with patch("iconevolver.services.guard.MAX_MEDIA", 1), pytest.raises(AuthorizationError):
        validate_raster(sample[2], evidence)
    with pytest.raises(AuthorizationError):
        validate_raster(sample[2], replace(evidence, width=100))
    with patch("iconevolver.services.guard.Image.open") as image:
        image.return_value.__enter__.return_value.width = 16000001
        image.return_value.__enter__.return_value.height = 1
        with pytest.raises(AuthorizationError):
            validate_raster(sample[2], evidence)


def test_jpeg_supported_and_animation_rejected(sample):
    _, _, evidence, _ = ready(sample)
    image = BytesIO()
    Image.new("RGB", (8, 8), "green").save(image, format="JPEG")
    data = image.getvalue()
    validate_raster(data, replace(evidence, media_sha1=sha1(data, usedforsecurity=False).hexdigest(), media_type="image/jpeg"))
    animated = BytesIO()
    Image.new("RGB", (8, 8), "green").save(animated, format="PNG", save_all=True, append_images=[Image.new("RGB", (8, 8), "red")])
    data = animated.getvalue()
    with pytest.raises(AuthorizationError):
        validate_raster(data, replace(evidence, media_sha1=sha1(data, usedforsecurity=False).hexdigest()))


def test_cli_policy_counts_and_preferences(sample, capsys):
    from iconevolver.__main__ import main
    from iconevolver.domain.assets import SearchResults
    asset, source, _, _ = ready(sample)
    results = SearchResults("synthetic", (asset,), 1, 0, utcnow().isoformat())
    with patch("iconevolver.__main__.OpenverseClient") as client, patch("iconevolver.__main__.CommonsVerifier", return_value=source):
        client.return_value.search.return_value = results
        assert main(["synthetic", "--live", "--verify", "--accept-credit", "--source", "wikimedia"]) == 0
        output = json.loads(capsys.readouterr().out)
        assert output["counts"] == {"eligible": 1, "review": 0, "blocked": 0}
        assert output["policy_version"] == "0.4.1"
        assert output["records"][0]["evidence"]["page_id"] == 1234
        assert main(["synthetic", "--live", "--verify"]) == 0
        assert json.loads(capsys.readouterr().out)["counts"]["blocked"] == 1


def test_missing_evidence_and_uri_recomputed(sample):
    asset, _, evidence, prefs = ready(sample)
    assert evaluate(asset, None, prefs, Policy.load()).status == "review"
    changed = replace(asset, declared_license_uri="https://example.invalid/no-license", normalized_license_uri=asset.normalized_license_uri)
    assert evaluate(changed, evidence, prefs, Policy.load()).status == "blocked"


def test_dual_template_and_missing_discovery_license(sample):
    record, payload, _ = sample
    payload["query"]["pages"][0]["imageinfo"][0]["extmetadata"]["License"] = {"value": "cc-by-4.0|gfdl"}
    asset, _, evidence, prefs = ready(sample)
    assert "LICENSE_CONFLICT" in evidence.reasons
    record["license_url"] = None
    asset, _, evidence, prefs = ready(sample)
    assert "LICENSE_MISSING" in evaluate(asset, evidence, prefs, Policy.load()).reason_codes


@pytest.mark.parametrize("kwargs", [{"intended_use": "unknown"}, {"accepts_credit": "yes"}, {"accepts_share_alike": 1}])
def test_invalid_preferences(kwargs):
    with pytest.raises(ValueError): Preferences(**kwargs)


@pytest.mark.parametrize("template", ["cc0", "cc-zero", "cc-by-4.0"])
def test_real_commons_cc0_template_and_conflict(sample, template):
    record, payload, _ = sample
    uri = "https://creativecommons.org/publicdomain/zero/1.0/deed.en/"
    record.update(license="cc0", license_version="1.0", license_url=uri)
    meta = payload["query"]["pages"][0]["imageinfo"][0]["extmetadata"]
    meta.update(License={"value": template}, LicenseShortName={"value": "CC0"},
                UsageTerms={"value": "Creative Commons Zero, Public Domain Dedication"},
                LicenseUrl={"value": "http://creativecommons.org/publicdomain/zero/1.0/deed.en"})
    asset, _, evidence, prefs = ready(sample)
    decision = evaluate(asset, evidence, prefs, Policy.load())
    if template == "cc-by-4.0":
        assert "LICENSE_CONFLICT" in decision.reason_codes
    else:
        assert decision.status == "eligible"


@pytest.mark.parametrize("changed", [False, True])
@pytest.mark.parametrize("overloaded", [False, True])
def test_direct_search_rechecks_file_without_openverse(sample, changed, overloaded):
    from iconevolver.discovery.commons_search import CommonsSearch
    from iconevolver.services.advisor import AdvisorService
    _, payload, _ = sample
    search = deepcopy(payload)
    page = search["query"]["pages"][0]
    page["index"] = 1
    page["imageinfo"][0]["size"] = 100
    if changed:
        payload["query"]["pages"][0]["imageinfo"][0]["extmetadata"]["LicenseUrl"]["value"] = "https://creativecommons.org/licenses/by-sa/4.0/"
    query = "cat & dog"
    if overloaded:
        query = page["title"][5:]
        del page["index"]
        busy = b'{"error":{"code":"cirrussearch-too-busy-error"}}'
        transport = MagicMock(side_effect=[busy, busy, json.dumps(search).encode()])
    else:
        transport = MagicMock(return_value=json.dumps(search).encode())
    discovery = MagicMock()
    prefs = Preferences(accepts_credit=True)
    service = AdvisorService(discovery, verifier(payload), commons_search=CommonsSearch(transport))
    results = service.search(query, 1, "commons_direct", editing_preferences=prefs)
    row, = results.records
    assert ("filename" in results.partial_error) == overloaded
    assert transport.call_args.args[0].startswith("https://commons.wikimedia.org/w/api.php?")
    if not overloaded:
        assert "cat+%26+dog" in transport.call_args.args[0]
    discovery.search.assert_not_called()
    assert (evaluate(row.asset, row.evidence, prefs, Policy.load()).status == "eligible") == (not changed)


def test_direct_broad_search_keeps_unsupported_license_for_inspection(sample):
    from iconevolver.discovery.commons_search import CommonsSearch
    _, payload, _ = sample
    page = payload["query"]["pages"][0]
    page["index"] = 1
    info = page["imageinfo"][0]
    info["size"] = 100
    info["extmetadata"]["LicenseUrl"]["value"] = "https://creativecommons.org/licenses/by-nc/3.0/"
    transport = MagicMock(return_value=json.dumps(payload).encode())
    client = CommonsSearch(transport)
    asset, = client.search("panda", ()).assets
    assert "hastemplate" not in transport.call_args.args[0]
    assert (asset.license_code, asset.license_version) == ("by-nc", "3.0")
    assert not client.search("panda", ("cc0", "by")).assets


def test_consistent_restricted_license_is_not_a_conflict(sample):
    data, payload, _ = sample
    uri = "https://creativecommons.org/licenses/by-nd/2.0/"
    data.update(license_url=uri, license="by-nd", license_version="2.0")
    meta = payload["query"]["pages"][0]["imageinfo"][0]["extmetadata"]
    meta.update(LicenseUrl={"value": uri}, LicenseShortName={"value": "CC BY-ND 2.0"},
                License={"value": "cc-by-nd-2.0"}, UsageTerms={"value": "Attribution-NoDerivs 2.0"})
    asset, _, ev, prefs = ready(sample)
    decision = evaluate(asset, ev, prefs, Policy.load())
    assert decision.status == "blocked"
    assert "LICENSE_UNSUPPORTED" in decision.reason_codes and "LICENSE_CONFLICT" not in decision.reason_codes


@pytest.mark.parametrize("terms", ["Attribution 2.5", "CC BY-NC 4.0", "Attribution-ShareAlike 4.0"])
def test_contradictory_usage_terms_require_review(sample, terms):
    sample[1]["query"]["pages"][0]["imageinfo"][0]["extmetadata"]["UsageTerms"]["value"] = terms
    asset, _, ev, prefs = ready(sample)
    assert "LICENSE_CONFLICT" in evaluate(asset, ev, prefs, Policy.load()).reason_codes


def test_busy_template_search_preserves_full_text_paging_and_filters(sample):
    from urllib.parse import parse_qs, urlsplit
    from iconevolver.discovery.commons_search import CommonsSearch
    _, payload, _ = sample
    page = payload["query"]["pages"][0]
    page["index"] = 1
    page["imageinfo"][0]["size"] = 100
    first = dict(payload, **{"continue": {"gsroffset": 20}})
    transport = MagicMock(side_effect=[b'{"error":{"code":"cirrussearch-too-busy-error"}}',
                                       json.dumps(first).encode(), json.dumps(payload).encode()])
    client = CommonsSearch(transport)
    result = client.search("tower", ("cc0",))
    assert not result.assets and result.continuation and not result.filename_only
    assert not client.search("tower", ("cc0",), offset=result.continuation).assets
    queries = [parse_qs(urlsplit(call.args[0]).query) for call in transport.call_args_list]
    assert "hastemplate" in queries[0]["gsrsearch"][0]
    assert queries[1]["gsrsearch"] == queries[2]["gsrsearch"] == ["tower filetype:bitmap"]
    assert queries[2]["gsroffset"] == ["20"]


def test_busy_second_page_restarts_query_without_duplicate_rows(sample):
    from iconevolver.discovery.commons_search import CommonsSearch
    from iconevolver.services.advisor import AdvisorService
    page = sample[1]["query"]["pages"][0]
    page["index"] = 1
    page["imageinfo"][0]["size"] = 100
    first = dict(sample[1], **{"continue": {"gsroffset": 20}})
    other = deepcopy(page)
    other.update(pageid=999, index=2, title="File:Other.png")
    other["imageinfo"][0].update(url="https://upload.wikimedia.org/wikipedia/commons/a/ab/Other.png",
                                 descriptionurl="https://commons.wikimedia.org/wiki/File:Other.png")
    second = {"query": {"pages": [page, other]}}
    transport = MagicMock(side_effect=[json.dumps(first).encode(), b'{"error":{"code":"cirrussearch-too-busy-error"}}',
                                       json.dumps(second).encode()])
    service = AdvisorService(verifier=MagicMock(), commons_search=CommonsSearch(transport))
    result = service.search("tower", 2, "commons_direct", editing_preferences=Preferences(accepts_credit=True))
    assert len(result.records) == 2 and result.duplicates_removed == 1
    assert "gsroffset=20" in transport.call_args_list[1].args[0]
    assert "gsroffset" not in transport.call_args.args[0] and "hastemplate" not in transport.call_args.args[0]
