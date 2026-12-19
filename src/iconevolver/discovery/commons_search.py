"""Direct Commons discovery. A separate file request still has to verify every candidate."""

import json
from urllib.parse import urlencode

from iconevolver.discovery.commons import plain, unique_pairs
from iconevolver.discovery.network import MAX_MEDIA, MAX_METADATA, NetworkError, canonical_media_url, fetch
from iconevolver.discovery.normalize import license_uri, normalize, source_identity
from iconevolver.discovery.openverse import DiscoveryError
from iconevolver.domain.assets import LocalFilterPage, SearchResults
from iconevolver.domain.licenses import BY_CLAIMS, BY_VERSIONS
from iconevolver.domain.verification import utcnow

TEMPLATES = {"cc0": "cc-zero", **{
    code: "|".join(f"cc-{code}-{version}" for version in BY_VERSIONS) for code in ("by", "by-sa")
}}
CLAIMS = {
    "https://creativecommons.org/publicdomain/zero/1.0/": ("cc0", "1.0"),
    **BY_CLAIMS,
}


def _candidate(page, licenses):
    number = page["pageid"]
    title = page["title"]
    if (type(number) is not int or number <= 0 or page["ns"] != 6 or not title.startswith("File:")
            or "redirect" in page or len(page["imageinfo"]) != 1):
        return None
    info = page["imageinfo"][0]
    if (info["mime"] not in ("image/jpeg", "image/png") or not 0 < info["size"] <= MAX_MEDIA
            or source_identity(info["descriptionurl"]) != "commons:" + title.replace("_", " ")):
        return None
    metadata = info.get("extmetadata", {})
    uri = metadata.get("LicenseUrl", {}).get("value")
    normalized = license_uri(uri)
    claim = CLAIMS.get(normalized)
    if licenses and (not claim or claim[0] not in licenses):
        return None
    if not claim:
        if normalized:
            code, version = normalized.rstrip("/").split("/")[-2:]
            claim = ("pdm" if code == "mark" else code, version)
        else:
            claim = (None, None)
    return normalize({
        "id": f"commons:{number}", "source": "wikimedia", "provider": "wikimedia",
        "foreign_landing_url": f"https://commons.wikimedia.org/w/index.php?curid={number}",
        "url": canonical_media_url(info["url"]), "title": title[5:],
        "creator": plain(metadata.get("Artist", {}).get("value", "")),
        "width": info["width"], "height": info["height"], "indexed_on": info["timestamp"],
        "license_url": uri, "license": claim[0], "license_version": claim[1],
    })


class CommonsSearch:
    def __init__(self, transport=fetch):
        self.transport = transport

    def file_by_id(self, identity):
        """Look up one title or page ID, without search, redirects or link traversal."""
        by_id = identity.startswith("commons:pageid:")
        value = identity.removeprefix("commons:pageid:" if by_id else "commons:")
        params = {"action": "query", "format": "json", "formatversion": 2, "maxlag": 5,
                  "pageids" if by_id else "titles": value, "prop": "imageinfo", "iilimit": 1,
                  "iiprop": "timestamp|url|size|mime|extmetadata",
                  "iiextmetadatafilter": "LicenseUrl|Artist", "iiextmetadatalanguage": "en"}
        raw = self.transport("https://commons.wikimedia.org/w/api.php?" + urlencode(params))
        if len(raw) > MAX_METADATA:
            raise ValueError
        data = json.loads(raw, object_pairs_hook=unique_pairs)
        query = data["query"]
        if "error" in data or "warnings" in data or "redirects" in query or "interwiki" in query:
            raise ValueError
        page, = query["pages"]
        actual = str(page["pageid"]) if by_id else page["title"].replace("_", " ")
        if actual != value:
            raise ValueError
        asset = _candidate(page, ())
        if not asset:
            raise ValueError
        return asset

    def search(self, query, licenses, *, offset=0):
        if (not isinstance(query, str) or not 1 <= len(query.strip()) <= 200
                or any(ord(c) < 32 for c in query)):
            raise ValueError("Enter a search of 1 to 200 characters without control characters.")
        local_filter = isinstance(offset, LocalFilterPage)
        if local_filter:
            offset = offset.offset
        templates = "" if local_filter else "|".join(TEMPLATES[code] for code in licenses)
        params = {
            "action": "query", "format": "json", "formatversion": 2, "maxlag": 5,
            "generator": "search", "gsrnamespace": 6,
            "gsrsearch": f"{query.strip()} filetype:bitmap" + (f" hastemplate:{templates}" if templates else ""),
            "prop": "imageinfo", "iilimit": 1, "iiprop": "timestamp|url|size|mime|extmetadata",
            "iiextmetadatafilter": "LicenseUrl|Artist", "iiextmetadatalanguage": "en",
        }
        try:
            params["gsrlimit"] = 20
            prefix = query.strip().strip('"').strip()
            if type(offset) is int and offset > 0:
                params.update(gsroffset=offset, **{"continue": "gsroffset||"})
            elif isinstance(offset, str) and offset:
                params = {k: v for k, v in params.items() if not k.startswith("gsr")}
                params.update(generator="allimages", gailimit=20, gaiprefix=prefix[0].upper() + prefix[1:],
                              gaicontinue=offset, **{"continue": "gaicontinue||"})
            # At most one retry without the template filter, then the filename index.
            for _ in range(3):
                filename_only = params["generator"] == "allimages"
                raw = self.transport("https://commons.wikimedia.org/w/api.php?" + urlencode(params))
                if len(raw) > MAX_METADATA:
                    raise ValueError
                data = json.loads(raw, object_pairs_hook=unique_pairs)
                if not isinstance(data, dict):
                    raise ValueError
                error = data.get("error")
                code = error.get("code") if isinstance(error, dict) else None
                if code == "cirrussearch-too-busy-error" and not filename_only:
                    if templates and not local_filter:
                        # A different query needs its own cursor. The advisor deduplicates
                        # earlier hits when this happens during Load more.
                        local_filter = True
                        offset = 0
                        params.pop("gsroffset", None)
                        params.pop("continue", None)
                        params["gsrsearch"] = f"{query.strip()} filetype:bitmap"
                        continue
                    # Commons also maintains a filename index independent of full-text search.
                    if len(prefix) >= 2:
                        params = {k: v for k, v in params.items() if not k.startswith("gsr")}
                        params.pop("continue", None)
                        params.update(generator="allimages", gailimit=20,
                                      gaiprefix=prefix[0].upper() + prefix[1:])
                        continue
                if code in ("cirrussearch-too-busy-error", "maxlag", "ratelimited"):
                    raise DiscoveryError("Wikimedia Commons is busy. Wait a moment and retry your search.")
                break
            if "error" in data or "warnings" in data or ("query" not in data and "batchcomplete" not in data):
                raise ValueError
            pages = data.get("query", {"pages": []})["pages"]
            if not isinstance(pages, list) or len(pages) > 20:
                raise ValueError
            assets = []
            seen = set()
            if not filename_only:
                pages = sorted(pages, key=lambda p: p["index"])
            for page in pages:
                if filename_only and not page["title"].replace("_", " ").casefold().startswith(
                        "file:" + prefix.replace("_", " ").casefold()):
                    continue
                if page["pageid"] in seen:
                    raise ValueError
                seen.add(page["pageid"])
                try:
                    asset = _candidate(page, licenses)
                except (NetworkError, KeyError, ValueError, AttributeError, TypeError):
                    continue
                if asset:
                    assets.append(asset)
            cursor = data.get("continue", {}).get("gaicontinue" if filename_only else "gsroffset")
            if filename_only:
                valid = isinstance(cursor, str) and 0 < len(cursor) <= 512 and cursor != offset
            else:
                valid = type(cursor) is int and offset < cursor <= 2**31 - 1
            if valid and local_filter and not filename_only:
                cursor = LocalFilterPage(cursor)
            return SearchResults(query.strip(), tuple(assets), len(pages), 0, utcnow().isoformat(),
                                 filename_only=filename_only, continuation=cursor if valid else None)
        except NetworkError as exc:
            raise DiscoveryError(f"Commons search failed. {exc}") from None
        except (KeyError, ValueError, AttributeError, TypeError, RecursionError):
            raise DiscoveryError("Commons returned incomplete or invalid search metadata. Try again later.") from None
