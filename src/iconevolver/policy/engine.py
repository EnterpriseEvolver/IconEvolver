"""Validate v0.4.1 rules and fail closed on uncorroborated claims."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path

from iconevolver.domain.assets import Asset
from iconevolver.domain.licenses import BY_CLAIMS, license_uri
from iconevolver.domain.verification import Decision, Evidence, Preferences, fingerprint, utcnow
from iconevolver.resources import resource_root
from iconevolver.policy.federal import AGENCIES, verified_agency
from iconevolver.policy.license_text import CC0, MARK, TEMPLATE_LINKS, TTL, confirmed_grant

DEFAULT_POLICY = resource_root() / "policy" / "license_rules.v0.4.1.json"

# Supported schema semantics. Widening these requires a reviewed policy version.
EXPECTED = {
    "schema_version": 1, "policy_version": "0.4.1", "status": "draft",
    "text_grant": {"ttl_minutes": 15, "requires_exact_quote": True, "requires_no_credit": True},
    "us_federal": {"agencies": list(AGENCIES), "jurisdiction": "US", "requires_scope_confirmation": True},
    "default_decision": "review", "approved_source_providers": ["wikimedia_commons"],
    "require_source_identity_match": True, "require_license_corroboration": True,
    "allow_review_override": False, "brand_use_decision": "review",
    "unsupported_license_families": ["CC-BY-NC", "CC-BY-NC-SA", "CC-BY-ND", "CC-BY-NC-ND"],
}
RULES = (
    ("CC0-1.0", "https://creativecommons.org/publicdomain/zero/1.0/", False, False),
    *((f"CC-{code.upper()}-{version}", uri, True, code == "by-sa")
      for uri, (code, version) in BY_CLAIMS.items()),
)
REASON_MESSAGES = {
    "ELIGIBLE": "Source metadata and current preferences satisfy policy; ownership and trademark rights are not guaranteed.",
    "POLICY_INVALID": "Policy is missing, malformed or unsupported; approval is disabled.",
    "SOURCE_UNAPPROVED": "Only exact Wikimedia Commons files can be corroborated in this release.",
    "SOURCE_UNAVAILABLE": "Required source evidence is missing, invalid or unavailable; retry source verification.",
    "IDENTITY_MISMATCH": "Discovery metadata and evidence do not identify the same exact source file.",
    "LICENSE_MISSING": "Required license or attribution evidence is missing.",
    "LICENSE_CONFLICT": "License or attribution claims conflict or are ambiguous; review the original source.",
    "LICENSE_UNSUPPORTED": "This exact license/version is outside the configured policy scope.",
    "PUBLIC_DOMAIN_UNVERIFIED": "Public domain basis could not be verified for this file.",
    "FEDERAL_SCOPE": "Confirm U.S. use and agency restrictions for this federal work.",
    "ATTRIBUTION_DECLINED": "This asset requires acceptance of attribution and notice obligations.",
    "SHARE_ALIKE_DECLINED": "This adapted artwork requires acceptance of the same share-alike asset license.",
    "THIRD_PARTY_RESTRICTION": "Source restrictions, attribution conflicts or media constraints require review.",
    "BRAND_REVIEW": "Brand use requires separate review of trademark and nonexclusive rights; editing is disabled.",
    "EVIDENCE_STALE": "Evidence is expired, future-dated or identifies a newer replacement; verify again.",
    "RISK_FLAGGED": "A source/output risk flag requires review and cannot promote eligibility.",
}


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False)


@dataclass(frozen=True)
class Policy:
    document: str

    @classmethod
    def load(cls, path=DEFAULT_POLICY):
        try:
            return cls(Path(path).read_text(encoding="utf-8"))
        except (OSError, UnicodeError):
            return cls("")

    @property
    def digest(self):
        return sha256(self.document.encode()).hexdigest()

    def validated(self) -> dict | None:
        try:
            def unique_pairs(pairs):
                result = {}
                for key, value in pairs:
                    if key in result:
                        raise ValueError
                    result[key] = value
                return result
            data = json.loads(self.document, object_pairs_hook=unique_pairs)
            if set(data) != {*EXPECTED, "rules", "notes"} or not isinstance(data["notes"], str):
                return None
            if any(canonical(data[key]) != canonical(value) for key, value in EXPECTED.items()):
                return None
            expected_rules = [dict(id=id_, uri=uri, commercial=True, adapt_and_distribute=True,
                                   requires_attribution=credit, requires_share_alike=share,
                                   disposition="conditional_eligible")
                              for id_, uri, credit, share in RULES]
            expected_rules.append(dict(id="PUBLIC-DOMAIN", uri="https://creativecommons.org/publicdomain/mark/1.0/",
                                       commercial=None, adapt_and_distribute=None, requires_attribution=None,
                                       requires_share_alike=None, disposition="review", reason="PUBLIC_DOMAIN_UNVERIFIED"))
            if canonical(data["rules"]) != canonical(expected_rules):
                return None
            return data
        except (ValueError, TypeError, KeyError, RecursionError):
            return None


def evaluate(asset: Asset, evidence: Evidence | None, preferences: Preferences, policy: Policy, *, now=None) -> Decision:
    now = now or utcnow()
    rules = policy.validated()
    reasons, blocked, obligations = [], [], ["PRESERVE_PROVENANCE"]
    if rules is None:
        blocked.append("POLICY_INVALID")
    if not asset.canonical_source_id or not asset.canonical_source_id.startswith("commons:") or asset.provider not in {"wikimedia", "wikimedia_commons"} or asset.source not in {"wikimedia", "wikimedia_commons"}:
        blocked.append("SOURCE_UNAPPROVED")
    declared = license_uri(asset.declared_license_uri)
    agency = verified_agency(asset, evidence)
    if agency:
        obligations.extend(("US_FEDERAL_WORK", "CREDIT_" + agency, "NO_ENDORSEMENT", "CHECK_AGENCY_RESTRICTIONS"))
        if preferences.federal_snapshot != evidence.snapshot_sha256:
            blocked.append("FEDERAL_SCOPE")
    elif not asset.declared_license_uri:
        reasons.append("LICENSE_MISSING")
    elif declared is None:
        blocked.append("LICENSE_UNSUPPORTED")
    supported = {rule[1]: rule for rule in RULES}
    if declared and not agency:
        if declared.endswith("/publicdomain/mark/1.0/"):
            reasons.append("PUBLIC_DOMAIN_UNVERIFIED")
        elif declared not in supported:
            blocked.append("LICENSE_UNSUPPORTED")
    if "LICENSE_CONFLICT" in asset.warnings:
        reasons.append("LICENSE_CONFLICT")
    # Recompute code/version agreement instead of trusting mutable UI-normalized fields.
    if declared and asset.license_code and asset.license_version:
        code = asset.license_code
        path = f"publicdomain/{'zero' if code == 'cc0' else 'mark'}/{asset.license_version}" if code in {"cc0", "pdm"} else f"licenses/{code}/{asset.license_version}"
        if declared != f"https://creativecommons.org/{path}/":
            reasons.append("LICENSE_CONFLICT")
    if asset.restrictions:
        reasons.append("THIRD_PARTY_RESTRICTION")
    if evidence is None:
        reasons.append("SOURCE_UNAVAILABLE")
    else:
        reasons.extend(evidence.reasons)
        if (evidence.asset_fingerprint != fingerprint(asset)
                or evidence.source_id != asset.canonical_source_id
                or evidence.provider != "wikimedia_commons"):
            reasons.append("IDENTITY_MISMATCH")
        if sha256(evidence.snapshot.encode()).hexdigest() != evidence.snapshot_sha256:
            reasons.append("IDENTITY_MISMATCH")
        if not all((evidence.page_id, evidence.revision, evidence.media_sha1,
                    evidence.media_timestamp, evidence.media_url, evidence.width, evidence.height)):
            reasons.append("SOURCE_UNAVAILABLE")
        if evidence.media_url and evidence.media_url != asset.media_url:
            reasons.append("IDENTITY_MISMATCH")
        if not evidence.license_uri:
            if "SOURCE_UNAVAILABLE" not in evidence.reasons:
                reasons.append("LICENSE_MISSING")
        elif not asset.declared_license_uri and evidence.license_uri in (CC0, MARK):
            reasons.append("LICENSE_MISSING")
        elif not agency and evidence.license_uri != declared:
            reasons.append("LICENSE_CONFLICT")
        if evidence.restrictions:
            reasons.append("THIRD_PARTY_RESTRICTION")
        try:
            retrieved = datetime.fromisoformat(evidence.retrieved_at_utc)
            if retrieved.utcoffset() is None or not timedelta(0) <= now - retrieved < TTL:
                reasons.append("EVIDENCE_STALE")
        except (TypeError, ValueError):
            reasons.append("EVIDENCE_STALE")
    if declared in supported:
        _, _, credit, share = supported[declared]
        if credit:
            obligations.extend(("CREDIT_CREATOR", "LINK_SOURCE_AND_LICENSE", "PRESERVE_NOTICES", "INDICATE_MODIFICATIONS"))
            if not preferences.accepts_credit:
                blocked.append("ATTRIBUTION_DECLINED")
            if not evidence or not evidence.creator or not evidence.attribution:
                reasons.append("LICENSE_MISSING")
        if share:
            obligations.append("SHARE_ALIKE_ASSET_SAME_LICENSE")
            if not preferences.accepts_share_alike:
                blocked.append("SHARE_ALIKE_DECLINED")
    if preferences.intended_use == "brand":
        reasons.append("BRAND_REVIEW")
    # A template URL can only be resolved by a matching, independently verified file grant.
    template_only = blocked == ["LICENSE_UNSUPPORTED"] and asset.declared_license_uri in TEMPLATE_LINKS
    if ((not blocked or template_only) and reasons
            and set(reasons) <= {"LICENSE_MISSING", "PUBLIC_DOMAIN_UNVERIFIED"}
            and confirmed_grant(asset, evidence, preferences, policy, now)):
        blocked.clear()
        reasons.clear()
        obligations.append("VERIFIED_TEXT_GRANT")
    status = "blocked" if blocked else "review" if reasons else "eligible"
    codes = tuple(dict.fromkeys((*blocked, *reasons))) or ("ELIGIBLE",)
    return Decision(status, codes, tuple(obligations), rules["policy_version"] if rules else None,
                    policy.digest, fingerprint(asset), fingerprint(evidence) if evidence else None,
                    fingerprint(preferences), explanations=tuple(REASON_MESSAGES.get(code, "Source evidence requires review.") for code in codes))
