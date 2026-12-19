"""Match cited, unconditional grants to the exact public file revision."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256
import json
import os

from iconevolver.compatibility import profile_root
from pathlib import Path
import re

from iconevolver.domain.intent import ReasoningConfig, bounded_text
from iconevolver.domain.licenses import license_uri
from iconevolver.domain.verification import utcnow
from iconevolver.policy.federal import MARK

TTL = timedelta(minutes=15)
CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"
# These links identify a template, never a grant by themselves.
TEMPLATE_LINKS = {
    "https://commons.wikimedia.org/wiki/Template:Copyrighted_free_use": "Free use",
    "https://commons.wikimedia.org/wiki/Template:PD-self": "PD-self",
    "https://commons.wikimedia.org/wiki/Template:Cc-zero": "CC0",
    "https://commons.wikimedia.org/wiki/Template:CC-zero": "CC0",
}
RATINGS = ("Favorable", "Unclear", "Concern")
CHECKS = ("use", "modify", "package", "commercial", "no_credit", "unconditional")


@dataclass(frozen=True)
class Report:
    rating: str
    basis: str
    conditions: str
    provider: str
    requested: str
    reported: str
    checked: str
    quote: str
    permissions: dict
    snapshot_time: str
    binding: str

    def __post_init__(self):
        if self.rating not in RATINGS or not isinstance(self.permissions, dict):
            raise ValueError
        if set(self.permissions) != set(CHECKS) or any(type(v) is not bool for v in self.permissions.values()):
            raise ValueError
        ReasoningConfig(self.provider, self.requested)
        bounded_text(self.quote, 1000, empty=True)
        for value in (self.basis, self.conditions, self.reported, self.checked, self.snapshot_time, self.binding):
            bounded_text(value, 500)

    @property
    def expires(self):
        return datetime.fromisoformat(self.snapshot_time) + TTL

    def description(self, *, show_expiry=True):
        rights = ("Use", "Edit", "Package", "Commercial", "No credit", "No other conditions")
        details = "   ".join(f"{label}: {'yes' if self.permissions[key] else 'unconfirmed'}"
                             for label, key in zip(rights, CHECKS))
        expiry = f"\nExpires {self.expires.astimezone():%Y-%m-%d %H:%M:%S %Z}" if show_expiry else ""
        return (f"AI assessment · {self.rating}\n{details}\n\n{self.basis}\n\n{self.conditions}\n"
                f"Source excerpt: {self.quote or 'none'}\n\n"
                f"{self.provider} · requested {self.requested} · reported {self.reported}{expiry}")


def cache_path(ev, preferences, policy):
    if (not ev or not ev.page_id or not ev.revision or not ev.media_sha1
            or ev.provider != "wikimedia_commons" or not policy.validated()
            or {"IDENTITY_MISMATCH", "SOURCE_UNAPPROVED", "SOURCE_UNAVAILABLE"} & set(ev.reasons)):
        return None
    identity = (ev.page_id, ev.revision, ev.media_sha1, ev.snapshot_sha256,
                preferences.intended_use, preferences.software_license_label, policy.digest)
    name = sha256(json.dumps(identity).encode()).hexdigest()
    return profile_root() / "LicenseReviews" / (name + ".json")


def read_report(path, now=None):
    if path is None:
        return None
    try:
        with path.open("rb") as stream:
            data = stream.read(16385)
        if len(data) > 16384:
            return None
        report = Report(**json.loads(data))
        checked = datetime.fromisoformat(report.checked)
        if (report.binding == path.stem and datetime.fromisoformat(report.snapshot_time)
                <= checked <= (now or utcnow()) < report.expires):
            return report
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        pass
    return None


def explicit_release(text):
    """Recognize affirmative grants only. Never infer rights from loose keywords."""
    active = (r"(?:i, the copyright holder, (?:allow|permit) anyone to |"
              r"(?:anyone|you) (?:may|can|are free to) )(?:freely )?"
              r"(?:copy, )?use, (?:edit|modify|adapt),? and (?:redistribute|distribute|package) "
              r"(?:this|the) (?:image|file|work|photo|photograph)")
    passive = (r"(?:this|the) (?:image|file|work|photo|photograph) may be (?:freely )?used, (?:edited|modified|adapted),? "
               r"and (?:redistributed|distributed|packaged)")
    purpose = (r"(?:for any purpose,? )?(?:including |even )?(?:for )?commercial (?:use|purposes)"
               r"|for any purpose")
    credit = r"without (?:requiring )?(?:credit|attribution)(?: or permission)?"
    separate = r"[.] (?:no (?:credit|attribution) (?:is )?(?:required|necessary)|(?:credit|attribution) is not required)"
    if re.fullmatch(r"(?:you|anyone) (?:may|can) (?:freely )?(?:re)?use, (?:modify|adapt|edit),? and "
                    r"(?:re)?distribute this (?:image|file|work|photo|photograph) "
                    r"for any purpose,? including commercial (?:use|purposes)[.] "
                    r"(?:no attribution (?:is )?required|credit is optional|attribution is optional)[.]?", text.casefold()):
        return True
    return bool(re.fullmatch(rf"(?:{active}|{passive}),? (?:(?:{purpose})(?:,? {credit}|{separate})|"
                             rf"{credit},? (?:{purpose}))[.]?", text.casefold()))


def grant_from_page(page):
    """Only a standalone licensing section, never a caption, comment or link label."""
    try:
        content = page["revisions"][0]["slots"]["main"]["content"]
        meta = page["imageinfo"][0]["extmetadata"]

        def field(key):
            return meta.get(key, {}).get("value", "").strip().casefold()

        if (not isinstance(content, str) or len(content) > 16000
                or field("AttributionRequired") not in {"", "false"}
                or any(field(k) for k in ("Attribution", "Restrictions", "CopyrightNotice", "Permission"))
                or re.search(r"(?i)<!--|<nowiki|<pre\b|<syntaxhighlight|<includeonly|<noinclude|"
                             r"\b(?:noncommercial|no derivatives|"
                             r"third.party|trademark|all rights reserved|copyvio|disputed|share.alike|non-commercial|editorial only|no commercial use)\b|"
                             r"\{\{\s*(?:delete|permission|OTRS|GFDL|cc.by|PD.USGov|restricted)", content)):
            return None
        parts = re.split(r"(?im)^==[ \t]*(?:\{\{int:license-header\}\}|licensing|license)[ \t]*==[ \t]*$", content)
        if len(parts) != 2 or re.search(r"(?i)\{\{\s*(?:pd[-_]|cc[-_0]|self\b|copyrighted)", parts[0]):
            return None
        if re.search(r"(?i)\b(?:credit|attribution) (?:is )?(?:required|mandatory)\b|"
                     r"\bmust (?:give credit|credit|attribute)|personal use only|no modifications|"
                     r"\|permission\s*=\s*[^\s|}]", parts[0]):
            return None
        section = re.sub(r"(?im)^\[\[Category:[^\]\n]+\]\]\s*$", "", parts[1]).strip()
        if not section or len(section) > 1000:
            return None
        grant = " ".join(section.split())
        template = grant.lower().replace("_", " ")
        label, code = field("LicenseShortName"), field("License")
        terms = field("UsageTerms")
        if re.search(r"(?i)noncommercial|no derivatives|share.alike|cc.by", terms):
            return None
        if re.fullmatch(r"\{\{\s*(?:self\s*\|\s*)?(?:cc-zero|cc0)\s*\}\}", template):
            if (label in {"cc0", "cc0 1.0"} and code in {"cc0", "cc-zero"}
                    and field("Copyrighted") == "false" and terms in {
                        "cc0", "cc0 1.0", "creative commons cc0 waiver",
                        "creative commons zero, public domain dedication"}):
                return "CC0", grant
        if (re.fullmatch(r"\{\{\s*(?:self\s*\|\s*)?pd-self\s*\}\}", template) and label == terms == "public domain" and code == "pd"
                and field("Copyrighted") == "false" and re.search(r"(?i)\{\{own\}\}", parts[0])):
            return "PD-self", grant
        free = re.fullmatch(r"\{\{\s*copyrighted free use(?:\s*\|\s*([\w .'-]{1,100}))?\s*\}\}", template)
        if (free and (not free[1] or free[1].strip() == field("Artist"))
                and label == "copyrighted free use" and code == "copyrighted free use"):
            if terms in {"copyrighted free use", "free use"}:
                return "Free use", grant
        if (label in {"", "free use", "copyrighted free use"} and code in {"", "free use", "copyrighted free use"}
                and terms in {"", "free use", "copyrighted free use", grant.casefold()}
                and explicit_release(grant)):
            return "Explicit grant", grant
    except (KeyError, IndexError, ValueError, AttributeError, TypeError):
        pass
    return None


def confirmed_grant(asset, evidence, preferences, policy, now):
    if (not evidence or not evidence.creator or evidence.restrictions or asset.restrictions
            or set(evidence.reasons) - {"LICENSE_MISSING"} or "LICENSE_CONFLICT" in asset.warnings
            or asset.license_code not in (None, "pdm", "cc0") or asset.license_version not in (None, "1.0")
            or evidence.license_uri not in (None, MARK, CC0)):
        return None
    report = read_report(cache_path(evidence, preferences, policy), now)
    if not report or report.rating != "Favorable" or not all(report.permissions.values()):
        return None
    try:
        page = json.loads(evidence.snapshot)["query"]["pages"][0]
        match = grant_from_page(page)
        if (not match or match[1] != report.quote or page["pageid"] != evidence.page_id
                or page["revisions"][0]["revid"] != evidence.revision
                or page["imageinfo"][0]["sha1"] != evidence.media_sha1):
            return None
        uri = {"CC0": CC0, "PD-self": MARK}.get(match[0])
        code = {"CC0": "cc0", "PD-self": "pdm"}.get(match[0])
        if asset.license_code not in (None, code) or evidence.license_uri not in (None, uri):
            return None
        source_url = page["imageinfo"][0]["extmetadata"].get("LicenseUrl", {}).get("value")
        for url in (asset.declared_license_uri, source_url):
            if url and TEMPLATE_LINKS.get(url) != match[0] and (not uri or license_uri(url) != uri):
                return None
        return match[0], report
    except (KeyError, TypeError, IndexError, ValueError, RecursionError):
        return None
