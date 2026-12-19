"""Read a prior IconEvolver export for local formatting only. Never grant upload rights."""

from pathlib import Path
import json
import re

from iconevolver.discovery.commons import unique_pairs
from iconevolver.domain.assets import Asset
from iconevolver.domain.editing import EditedAsset, GeneratedImage, ImageResult
from iconevolver.domain.intent import bounded_text
from iconevolver.domain.verification import Decision, Evidence, Preferences, fingerprint
from iconevolver.services.export import TRADEMARK_DRAWING_LIMIT, digest, trademark_drawing_path
from iconevolver.services.guard import validate_raster
from iconevolver.services.raster import decode_image, MAX_IMAGE_BYTES


def read_bundle(folder, *, include_brand=False):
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
    brand = meta.get("brand_asset")
    if brand is not None:
        if (not isinstance(brand, dict) or set(brand) != {"owner", "mark", "tm"} or type(brand["tm"]) is not bool
                or bounded_text(brand["owner"], 120) != brand["owner"]
                or bounded_text(brand["mark"], 90) != brand["mark"]
                or manifest["TRADEMARKS.txt"] != meta["files_sha256"]["TRADEMARKS.txt"]):
            raise ValueError
        checked("TRADEMARKS.txt", 4096)
        drawing = trademark_drawing_path(brand["mark"])
        if drawing in meta["files_sha256"] or drawing in manifest:
            drawing_folder = (folder / drawing).parent
            if (drawing_folder.resolve(strict=True) != folder.resolve(strict=True) / drawing_folder.name
                    or manifest[drawing] != meta["files_sha256"][drawing]):
                raise ValueError
            checked(drawing, TRADEMARK_DRAWING_LIMIT)
    previous_hash = meta.get("previous_image_sha256")
    if previous_hash is not None and (not isinstance(previous_hash, str) or not re.fullmatch("[a-f0-9]{64}", previous_hash)):
        raise ValueError
    origin = meta.get("origin")
    if origin in ("text_to_image", "text_image_revision"):
        if ((origin == "text_image_revision") != (previous_hash is not None)
                or (origin == "text_to_image" and meta["provider"] == "local")
                or "asset" in meta or "source-evidence.json" in manifest):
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
        artifact = GeneratedImage(Preferences(**meta["preferences"]), meta["policy_sha256"], result, digest(data),
                                  meta["edit_prompt"], meta["edited_at_utc"], previous_hash)
        return (artifact, brand) if include_brand else artifact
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
    artifact = EditedAsset(asset, evidence, preferences, decision, original, digest(original),
                           result, digest(edited), meta["edit_prompt"], meta["edited_at_utc"], previous_hash)
    return (artifact, brand) if include_brand else artifact
