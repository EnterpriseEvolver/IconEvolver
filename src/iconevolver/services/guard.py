"""Recheck source/policy immediately before an injected editor sees any bytes."""

from hashlib import sha1, sha256
from io import BytesIO
from threading import Lock
import warnings

from PIL import Image, UnidentifiedImageError

from iconevolver.discovery.network import MAX_MEDIA, NetworkError, approved_url, fetch
from iconevolver.policy.engine import Policy, evaluate


class AuthorizationError(Exception):
    pass


class MediaPin:
    """Bind one search result to its first verified full raster for this session."""

    def __init__(self):
        self._lock = Lock()
        self._digest = None

    def check(self, data: bytes):
        digest = sha256(data).digest()
        with self._lock:
            if self._digest is None:
                self._digest = digest
            elif self._digest != digest:
                raise AuthorizationError("Source bytes changed. Search again to review the new image.")


def check_source_bytes(data: bytes, evidence):
    if not data or len(data) > MAX_MEDIA:
        raise AuthorizationError("Media byte limit exceeded or image missing.")
    # Legacy source metadata comparison only. Keep rejecting disagreement.
    # The independent session pin and exported content hashes use SHA-256.
    if sha1(data, usedforsecurity=False).hexdigest() != evidence.media_sha1:
        raise AuthorizationError("Source media hash mismatch.")


def validate_raster(data: bytes, evidence):
    check_source_bytes(data, evidence)
    expected = (evidence.width, evidence.height, evidence.media_type)
    load_checked_raster(data, expected).close()


def load_checked_raster(data: bytes, expected):
    """Verify and load once. Preview workers call this before returning pixels."""
    limit = 16_000_000 if expected is not None else 2_000_000
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data), formats=("PNG", "JPEG")) as image:
                if (image.width * image.height > limit or getattr(image, "n_frames", 1) != 1
                        or (expected is not None and
                            (image.width, image.height, Image.MIME.get(image.format)) != expected)):
                    raise AuthorizationError("Media dimensions, type or frame count rejected.")
                image.verify()
            image = Image.open(BytesIO(data), formats=("PNG", "JPEG"))
            try:
                image.load()
                return image
            except Exception:
                image.close()
                raise
    except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise AuthorizationError("Invalid or unsafe raster image.") from None


class GuardedEditor:
    def __init__(self, verifier, editor, policy_loader=Policy.load, media_fetch=fetch):
        self.verifier, self.editor = verifier, editor
        self.policy_loader, self.media_fetch = policy_loader, media_fetch

    def edit(self, asset, evidence, preferences, prompt: str):
        data, latest, final = self.prepare(asset, evidence, preferences)
        result = self.editor.edit(data, prompt)
        return result, sha256(data).hexdigest(), final

    def prepare(self, asset, evidence, preferences, *, context_valid=lambda: True, media_pin=None):
        """Return verified material for a core-controlled provider call."""
        # No caller-supplied Decision/approved boolean can authorize this operation.
        policy = self.policy_loader()
        decision = evaluate(asset, evidence, preferences, policy)
        if decision.status != "eligible":
            raise AuthorizationError(", ".join(decision.reason_codes))
        fresh = self.verifier.verify(asset)
        self._check_source(asset, evidence, fresh, preferences, policy)
        try:
            approved_url(fresh.media_url, media=True)
            data = self.media_fetch(fresh.media_url, media=True)
        except NetworkError:
            raise AuthorizationError("Approved source media unavailable.") from None
        validate_raster(data, fresh)
        # Detect source/license changes during download, before crossing provider boundary.
        latest = self.verifier.verify(asset)
        self._check_source(asset, fresh, latest, preferences, policy)
        current_policy = self.policy_loader()
        if current_policy.digest != policy.digest:
            raise AuthorizationError("Policy changed; re-evaluate the asset.")
        final = evaluate(asset, latest, preferences, current_policy)
        if final.status != "eligible":
            raise AuthorizationError(", ".join(final.reason_codes))
        if not context_valid():
            raise AuthorizationError("Editing context changed; reopen the editor.")
        if media_pin is not None:
            media_pin.check(data)
        return data, latest, final

    @staticmethod
    def _check_source(asset, old, fresh, preferences, policy):
        decision = evaluate(asset, fresh, preferences, policy)
        # Snapshot includes revision, license/attribution and exact media identity.
        if (decision.status != "eligible" or old.snapshot_sha256 != fresh.snapshot_sha256
                or old.revision != fresh.revision or old.media_sha1 != fresh.media_sha1):
            raise AuthorizationError("Source changed or is no longer eligible; re-evaluate.")
