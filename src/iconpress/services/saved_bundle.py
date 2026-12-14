"""Read a prior IconPress export for local formatting only. Never grant upload rights."""

from pathlib import Path
import json

from iconpress.discovery.commons import unique_pairs
from iconpress.domain.assets import Asset
from iconpress.domain.editing import EditedAsset, GeneratedImage, ImageResult
from iconpress.domain.verification import Decision, Evidence, Preferences, fingerprint
from iconpress.services.export import digest
from iconpress.services.guard import validate_raster
from iconpress.services.raster import decode_image, MAX_IMAGE_BYTES


def read_bundle(folder):
    folder = Path(folder)

    def read(name, limit):
        # Only fixed application filenames, never paths supplied by a manifest.
        path = folder / name
        if path.is_symlink() or not path.is_file():
            raise ValueError
        with path.open("rb") as stream:
            data = stream.read(limit + 1)
        if len(data) > limit:
            raise ValueError
        return data

    manifest = json.loads(read("SHA256SUMS.json", 65536), object_pairs_hook=unique_pairs)

    def checked(name, limit=MAX_IMAGE_BYTES):
        data = read(name, limit)
        if digest(data) != manifest[name]:
            raise ValueError
        return data

    meta = json.loads(checked("provenance.json", 2_000_000), object_pairs_hook=unique_pairs)
    if meta["schema_version"] != 1 or meta["provider"] not in ("google", "openai", "local"):
        raise ValueError
    if meta.get("origin") == "text_to_image":
        if meta["provider"] not in ("google", "openai") or "asset" in meta or "source-evidence.json" in manifest:
            raise ValueError
        checked("policy.json")
        png = "generated.png" in manifest
        data = checked("generated.png" if png else "generated.jpg")
        if digest(data) != meta["provider_output_sha256"]:
            raise ValueError
        mime = "image/png" if png else "image/jpeg"
        with decode_image(data, mime):
            pass
        result = ImageResult(data, mime, meta["provider"], meta["requested_model"],
                             meta["reported_model"], meta["provider_request_id"])
        return GeneratedImage(Preferences(**meta["preferences"]), meta["policy_sha256"], result, digest(data),
                              meta["edit_prompt"], meta["edited_at_utc"])
    for name in ("policy.json", "ARTWORK_LICENSE.txt", "ATTRIBUTION.txt"):
        if manifest[name] != meta["files_sha256"][name]:
            raise ValueError
        checked(name, 32_000_000)
    if manifest["source-evidence.json"] != meta["files_sha256"]["source-evidence.json"]:
        raise ValueError
    evidence = Evidence(**json.loads(checked("source-evidence.json", 32_000_000),
                                     object_pairs_hook=unique_pairs)["at_edit"])
    asset = Asset(**meta["asset"])
    preferences = Preferences(**meta["preferences"])
    decision = Decision(**meta["decision_at_edit"])
    if (decision.status != "eligible" or decision.policy_sha256 != meta["policy_sha256"]
            or evidence.asset_fingerprint != fingerprint(asset)
            or decision.evidence_fingerprint != fingerprint(evidence)
            or decision.asset_fingerprint != fingerprint(asset)
            or decision.intent_fingerprint != fingerprint(preferences)
            or digest(evidence.snapshot.encode()) != evidence.snapshot_sha256):
        raise ValueError
    original = checked("original.png" if evidence.media_type == "image/png" else "original.jpg")
    validate_raster(original, evidence)
    if ("edited.png" in manifest) == ("edited.jpg" in manifest):
        raise ValueError
    png = "edited.png" in manifest
    edited = checked("edited.png" if png else "edited.jpg")
    if digest(original) != meta["source_sha256"] or digest(edited) != meta["provider_output_sha256"]:
        raise ValueError
    mime = "image/png" if png else "image/jpeg"
    with decode_image(edited, mime):
        pass
    result = ImageResult(edited, mime, meta["provider"], meta["requested_model"],
                         meta["reported_model"], meta["provider_request_id"])
    return EditedAsset(asset, evidence, preferences, decision, original, digest(original),
                       result, digest(edited), meta["edit_prompt"], meta["edited_at_utc"])
