"""Corroborate one exact Commons file; never follow titles or HTTP redirects."""

from datetime import datetime
from hashlib import sha256
from html.parser import HTMLParser
import json
import re
from urllib.parse import urlencode, urlsplit

from iconevolver.discovery.network import MAX_METADATA, NetworkError, canonical_media_url, fetch
from iconevolver.discovery.normalize import license_uri, source_identity
from iconevolver.domain.assets import Asset
from iconevolver.domain.licenses import BY_CLAIMS
from iconevolver.policy.federal import STATUTE, agency_for
from iconevolver.policy.license_text import TEMPLATE_LINKS, grant_from_page
from iconevolver.domain.verification import Evidence, fingerprint, utcnow


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def plain(value: str) -> str:
    parser = PlainText()
    parser.feed(value)
    return " ".join(" ".join(parser.parts).split())


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate source metadata field")
        result[key] = value
    return result


class CommonsVerifier:
    def __init__(self, transport=fetch, clock=utcnow):
        self.transport, self.clock = transport, clock

    def verify(self, asset: Asset) -> Evidence:
        reasons = []
        snapshot = "{}"
        fields = dict(page_id=None, revision=None, media_timestamp=None, media_url=None,
                      media_sha1=None, media_type=None, width=None, height=None,
                      license_uri=None, creator=None, attribution=None, restrictions=())
        source_id = source_identity(asset.source_page_url)
        def evidence():
            return Evidence(fingerprint(asset), source_id, "wikimedia_commons", **fields,
                            retrieved_at_utc=self.clock().isoformat(), snapshot=snapshot,
                            snapshot_sha256=sha256(snapshot.encode()).hexdigest(),
                            reasons=tuple(dict.fromkeys(reasons)))
        if not source_id or not source_id.startswith("commons:") or asset.source not in {"wikimedia", "wikimedia_commons"} or asset.provider not in {"wikimedia", "wikimedia_commons"}:
            reasons.append("SOURCE_UNAPPROVED")
            return evidence()
        page_url = urlsplit(asset.source_page_url)
        by_id = source_id.startswith("commons:pageid:")
        title = source_id.removeprefix("commons:")
        if (asset.canonical_source_id != source_id or (page_url.query and not by_id) or page_url.fragment
                or "|" in title or len(title) > 255 or any(ord(c) < 32 for c in title)):
            reasons.append("IDENTITY_MISMATCH")
            return evidence()
        url = "https://commons.wikimedia.org/w/api.php?" + urlencode({
            "action": "query", "format": "json", "formatversion": 2,
            "prop": "imageinfo|revisions", "iilimit": 1,
            ("pageids" if by_id else "titles"): source_id.rsplit(":", 1)[-1] if by_id else title,
            "iiprop": "timestamp|url|size|sha1|mime|extmetadata",
            "rvprop": "ids|timestamp|content", "rvslots": "main", "rvlimit": 1,
            "iiextmetadatalanguage": "en", "maxlag": 5,
            "iiextmetadatafilter": "Artist|Attribution|License|LicenseShortName|LicenseUrl|UsageTerms|Restrictions|Permission|CopyrightNotice|AttributionRequired|Credit|Copyrighted",
        })
        try:
            raw = self.transport(url)
            if len(raw) > MAX_METADATA:
                raise ValueError
            payload = json.loads(raw, object_pairs_hook=unique_pairs)
            snapshot = json.dumps(payload, sort_keys=True, ensure_ascii=True)
            if "error" in payload or "warnings" in payload:
                raise ValueError
            query = payload["query"]
            if query.get("redirects") or query.get("interwiki"):
                reasons.append("IDENTITY_MISMATCH")
                return evidence()
            pages = query["pages"]
            if len(pages) != 1:
                raise ValueError
            page = pages[0]
            if "missing" in page or "invalid" in page:
                raise ValueError
            actual_title = page.get("title", "").replace("_", " ")
            if (page.get("ns") != 6 or not actual_title.startswith("File:")
                    or (by_id and page.get("pageid") != int(source_id.rsplit(":", 1)[-1]))
                    or (not by_id and actual_title != title)):
                reasons.append("IDENTITY_MISMATCH")
                return evidence()
            fields["page_id"] = page["pageid"]
            revisions, images = page["revisions"], page["imageinfo"]
            if len(revisions) != 1 or len(images) != 1:
                raise ValueError
            fields["revision"] = revisions[0]["revid"]
            if any(type(fields[key]) is not int or fields[key] <= 0 for key in ("page_id", "revision")):
                raise ValueError
            info = images[0]
            for target, key in (("media_timestamp", "timestamp"), ("media_url", "url"), ("media_sha1", "sha1"), ("media_type", "mime"), ("width", "width"), ("height", "height")):
                fields[target] = info[key]
            if not isinstance(fields["media_sha1"], str) or not re.fullmatch(r"[0-9a-f]{40}", fields["media_sha1"]):
                raise ValueError
            fields["media_url"] = canonical_media_url(fields["media_url"])
            if fields["media_type"] not in {"image/png", "image/jpeg"}:
                reasons.append("THIRD_PARTY_RESTRICTION")
            if any(type(fields[key]) is not int or fields[key] <= 0 for key in ("width", "height")):
                raise ValueError
            if fields["width"] * fields["height"] > 16_000_000:
                reasons.append("THIRD_PARTY_RESTRICTION")
            if (canonical_media_url(asset.media_url) != fields["media_url"]
                    or asset.width != fields["width"] or asset.height != fields["height"]
                    or source_identity(info.get("descriptionurl")) not in {
                        f"commons:{actual_title}", f"commons:pageid:{page['pageid']}"}):
                reasons.append("IDENTITY_MISMATCH")
            media_time = datetime.fromisoformat(fields["media_timestamp"].replace("Z", "+00:00"))
            if media_time.utcoffset() is None or media_time > self.clock():
                raise ValueError
            if asset.indexed_on:
                indexed = datetime.fromisoformat(asset.indexed_on.replace("Z", "+00:00"))
                if indexed.utcoffset() is None:
                    raise ValueError
                if media_time > indexed:
                    reasons.append("EVIDENCE_STALE")
            metadata = info["extmetadata"]
            def value(key):
                item = metadata.get(key, {})
                content = item.get("value", "")
                if not isinstance(content, str):
                    raise ValueError
                return content.strip()
            raw_license = value("LicenseUrl")
            fields["license_uri"] = license_uri(raw_license)
            fields["creator"] = plain(value("Artist")) or None
            if agency_for(page, fields["creator"]):
                fields["license_uri"] = STATUTE
            elif not raw_license or raw_license in TEMPLATE_LINKS:
                reasons.append("LICENSE_MISSING")
            elif not fields["license_uri"]:
                reasons.append("LICENSE_CONFLICT")
            fields["attribution"] = plain(value("Attribution")) or fields["creator"]
            restrictions = [plain(value(key)) for key in ("Restrictions", "Permission", "CopyrightNotice") if value(key)]
            fields["restrictions"] = tuple(restrictions)
            if restrictions:
                reasons.append("THIRD_PARTY_RESTRICTION")
            if not value("LicenseShortName") or not value("UsageTerms"):
                reasons.append("LICENSE_MISSING")
            known_labels = {
                **{f"CC {code.upper()} {version}": uri for uri, (code, version) in BY_CLAIMS.items()},
                "CC0": "https://creativecommons.org/publicdomain/zero/1.0/",
                "CC0 1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
                "Public domain": "https://creativecommons.org/publicdomain/mark/1.0/",
            }
            # Identify restricted CC families too. A consistent ND/NC claim is unsupported, not contradictory.
            label = value("LicenseShortName")
            uri = fields["license_uri"]
            if uri and uri.startswith("https://creativecommons.org/licenses/"):
                family, version = uri.rstrip("/").split("/")[-2:]
                known_labels[f"CC {family.upper()} {version}"] = uri
                if value("License") and value("License") != f"cc-{family}-{version}":
                    reasons.append("LICENSE_CONFLICT")
                terms = value("UsageTerms")
                if uri in BY_CLAIMS and terms:
                    versions = re.findall(r"\b[1-9]\.\d+\b", terms)
                    if (any(v != version for v in versions)
                            or re.search(r"non[ -]?commercial|no[ -]?deriv|all rights reserved|\b(?:NC|ND)\b", terms, re.I)
                            or (family == "by" and re.search(r"share[ -]?alike|\bSA\b", terms, re.I))):
                        reasons.append("LICENSE_CONFLICT")
            if uri == "https://creativecommons.org/publicdomain/zero/1.0/" and value("AttributionRequired").lower() == "true":
                reasons.append("LICENSE_CONFLICT")
            if fields["license_uri"] != STATUTE and label and (label not in known_labels or known_labels[label] != fields["license_uri"]):
                # An absent URL is a gap, not a contradiction, for an exact file-level grant.
                if (raw_license and raw_license not in TEMPLATE_LINKS) or not grant_from_page(page):
                    reasons.append("LICENSE_CONFLICT")
            license_templates = {
                "https://creativecommons.org/publicdomain/zero/1.0/": {"cc0", "cc-zero"},
            }
            if (value("License") and fields["license_uri"] in license_templates
                    and value("License") not in license_templates[fields["license_uri"]]):
                reasons.append("LICENSE_CONFLICT")
            if asset.creator and fields["creator"] and plain(asset.creator).casefold() != fields["creator"].casefold():
                reasons.append("THIRD_PARTY_RESTRICTION")
        except (NetworkError, OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError):
            reasons.append("SOURCE_UNAVAILABLE")
        return evidence()
