"""Offline search fixture shared by the Windows smoke test and M5 demo."""

from dataclasses import replace
from hashlib import sha1, sha256
import json

from iconevolver.discovery.normalize import normalize
from iconevolver.discovery.openverse import DiscoveryError
from iconevolver.domain.assets import SearchResults
from iconevolver.domain.verification import Evidence, fingerprint, utcnow
from iconevolver.services.advisor import AdvisorService


def synthetic_record():
    return {"id": "00000000-0000-4000-8000-000000000001", "title": "SYNTHETIC TEST: blue rectangle",
        "creator": "IconEvolver synthetic test fixture", "provider": "wikimedia", "source": "wikimedia",
        "foreign_landing_url": "https://commons.wikimedia.org/wiki/File:IconEvolver_Synthetic_Test.png",
        "url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/IconEvolver_Synthetic_Test.png",
        "license": "by-sa", "license_version": "4.0", "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
        "width": 320, "height": 180}


def synthetic_service(original, *, blocked=False):
    asset = normalize(synthetic_record())
    snapshot = json.dumps({"synthetic_fixture": True, "notice": "No actual Commons file or third-party artwork is used."})
    evidence = Evidence(fingerprint(asset), asset.canonical_source_id, "wikimedia_commons", 12345, 1,
        "2026-01-01T00:00:00+00:00", asset.media_url, sha1(original, usedforsecurity=False).hexdigest(), "image/png", 320, 180,
        asset.declared_license_uri, asset.creator, asset.creator, (), utcnow().isoformat(), snapshot,
        sha256(snapshot.encode()).hexdigest(), ())
    class Discovery:
        def search(self, query, limit=10, *, source=None, licenses=()):
            return SearchResults(query, (asset,), 1, 0, utcnow().isoformat())
    class Blocked:
        def search(self, *args, **kwargs):
            raise DiscoveryError("Openverse HTTP 403")
    class Verifier:
        def verify(self, item):
            assert item == asset
            return replace(evidence, retrieved_at_utc=utcnow().isoformat())
    def fetch(url, **kwargs):
        assert url == asset.media_url and kwargs == {"media": True}
        return original
    return AdvisorService(Blocked() if blocked else Discovery(), Verifier(), commons_search=Discovery(),
                          media_fetch=fetch, thumbnail_fetch=lambda *_: original)
