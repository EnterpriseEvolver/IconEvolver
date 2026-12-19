"""Deterministic PNG/ICO and notice bundle; publish a new folder atomically."""

from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import tempfile
import unicodedata

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

from iconevolver.domain.editing import GeneratedImage
from iconevolver.domain.licenses import BY_CLAIMS
from iconevolver.services.advisor import display
from iconevolver.policy.federal import STATUTE, verified_agency
from iconevolver.policy.license_text import CC0, confirmed_grant
from iconevolver.domain.verification import utcnow
from iconevolver.services.raster import decode_image
from iconevolver.resources import resource_root

ICO_SIZES = tuple((size, size) for size in (16, 24, 32, 48, 64, 128, 256))
TEAMS_SIZE = (1920, 1080)
TEAMS_FILE = "teams-background.png"
TRADEMARK_DRAWING_FOLDER = "FORUSPTO_TRADEMARK_FILING"
TRADEMARK_DRAWING_LIMIT = 5_000_000
TRADEMARK_DRAWING_SUFFIX = "_logo.trademark-submission.jpg"
USPTO_GUIDANCE_NAMES = ("USPTO-Registration-Toolkit_2026-12-18.pdf", "USPTO-Pre-filing-Checklist_2026-12-18.pdf", "READ-ME.txt")


def trademark_drawing_path(mark):
    ascii_name = unicodedata.normalize("NFKD", mark).encode("ascii", "ignore").decode()
    stem = re.sub(r"[^a-z0-9]+", "_", ascii_name.lower()).strip("_")[:80].rstrip("_") or "brand"
    return f"{TRADEMARK_DRAWING_FOLDER}/{stem}{TRADEMARK_DRAWING_SUFFIX}"


def trademark_drawing(image):
    """Make an RGB JPEG from the original result, before adding the app's TM badge."""
    oriented = ImageOps.exif_transpose(image)
    with Image.new("RGB", oriented.size, "white") as paper:
        paper.paste(oriented, mask=oriented.getchannel("A"))
        with Image.new("RGB", paper.size, "white") as background:
            bounds = ImageChops.difference(paper, background).getbbox()
        cropped = paper.crop(bounds or (0, 0, *paper.size))
    longest = max(cropped.size)
    fitted = cropped
    if longest > 944:
        scaled = tuple(max(1, round(side * 944 / longest)) for side in cropped.size)
        fitted = cropped.resize(scaled, Image.Resampling.LANCZOS)
    size = tuple(max(250, side) for side in fitted.size)
    with Image.new("RGB", size, "white") as drawing:
        drawing.paste(fitted, tuple((outer - inner) // 2 for outer, inner in zip(size, fitted.size)))
        output = BytesIO()
        drawing.save(output, format="JPEG", quality=95, subsampling=0, optimize=True, dpi=(300, 300))
    if output.getbuffer().nbytes > TRADEMARK_DRAWING_LIMIT:
        raise ValueError("The trademark drawing exceeds the 5 MB limit.")
    return output.getvalue()


def teams_background(image, layout, size=TEAMS_SIZE):
    """Render an opaque widescreen image, keeping the source aspect ratio."""
    if layout not in ("fit", "crop"):
        raise ValueError("Unknown Teams background layout.")
    image = ImageOps.exif_transpose(image)
    fill = ImageOps.fit(image, size, method=Image.Resampling.LANCZOS)
    background = Image.new("RGB", size, (33, 42, 56))
    background.paste(fill, mask=fill.getchannel("A"))
    if layout == "fit" and image.width * size[1] != image.height * size[0]:
        background = background.filter(ImageFilter.GaussianBlur(size[0] / 40))
        front = ImageOps.contain(image, size, Image.Resampling.LANCZOS)
        offset = ((size[0] - front.width) // 2, (size[1] - front.height) // 2)
        background.paste(front, offset, front.getchannel("A"))
    return background


def digest(data):
    return sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, indent=2, ensure_ascii=True) + "\n").encode("utf-8")


def supplied_notices(snapshot):
    """Retain supplied notice text verbatim as inert text, including any embedded links."""
    result = []
    def walk(value):
        if isinstance(value, dict):
            for name, item in value.items():
                if name in {"CopyrightNotice", "Permission", "Credit", "UsageTerms", "AttributionRequired"}:
                    raw = item.get("value") if isinstance(item, dict) else item
                    if isinstance(raw, str):
                        result.append(name + ": " + display(raw, 2_000_000))
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
    walk(json.loads(snapshot))
    return result


def bundle_files(artifact, export_evidence, export_decision, policy, *, teams=None, imported=False, brand=None):
    extras = {}
    changes = ["aspect-preserving resize and transparent padding", "ICO variants"]
    instructions = ""
    brand_record = {}
    if brand is not None:
        brand_record["brand_asset"] = brand
        mark = brand["mark"]
        filing_path = trademark_drawing_path(mark)
        owner = brand["owner"]
        designation = (f"{mark}™ and its logo are claimed as trademarks by {owner}." if brand["tm"]
                       else f"{mark} brand asset. Declared owner: {owner}.")
        extras["TRADEMARKS.txt"] = (f"{designation}\n\n"
            "This export grants no permission to use the logo to brand another product or imply affiliation or endorsement.\n"
            "The source artwork retains its own terms where applicable. This notice records the owner's declaration.\n"
            "Trademark clearance and registration are separate. Do not submit this brand asset to Community.\n").encode("utf-8")
        instructions = ("Brand asset: keep TRADEMARKS.txt with the exported brand files.\n"
                        f"Review {filing_path} as the separate USPTO logo drawing.\n")
        guidance = resource_root() / "resources" / "uspto"
        for name in USPTO_GUIDANCE_NAMES:
            extras[f"{TRADEMARK_DRAWING_FOLDER}/{name}"] = (guidance / name).read_bytes()
        instructions += "Official USPTO guidance downloaded 2026-12-18 is in the filing folder. Check the live links for updates before filing.\n"
    with decode_image(artifact.result.data, artifact.result.mime_type) as image:
        if brand is not None:
            extras[filing_path] = trademark_drawing(image)
            changes.append("USPTO drawing exported as a separate RGB JPG")
        if teams is not None:
            output = BytesIO()
            teams_background(image, teams).save(output, format="PNG")
            extras[TEAMS_FILE] = output.getvalue()
            changes.append("Teams background 1920x1080, " + ("blurred fill" if teams == "fit" else "center crop"))
            instructions += "Teams: Video effects > Add new. Select teams-background.png (1920 x 1080).\n"
        fitted = ImageOps.contain(ImageOps.exif_transpose(image), (1024, 1024), Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
        canvas.paste(fitted, ((1024 - fitted.width) // 2, (1024 - fitted.height) // 2))
        if brand is not None and brand["tm"]:
            draw = ImageDraw.Draw(canvas)
            draw.rounded_rectangle((872, 916, 1006, 1006), radius=18, fill="#17252f")
            draw.text((939, 961), "TM", font=ImageFont.load_default(size=60), anchor="mm", fill="white")
            changes.append("TM added to icon.png and icon.ico")
        png, ico = BytesIO(), BytesIO()
        canvas.save(png, format="PNG")
        canvas.save(ico, format="ICO", sizes=ICO_SIZES)
        canvas.close()
        fitted.close()
    previous_hash = artifact.previous_image_sha256
    lineage = {"previous_image_sha256": previous_hash} if previous_hash else {}
    if isinstance(artifact, GeneratedImage):
        result = artifact.result
        origin = "text_image_revision" if previous_hash else "text_to_image"
        description = ("Edited from a saved image originally generated from text. No verified source license.\n"
                       if previous_hash else "Generated from text. No source image or verified source license.\n")
        files = {**extras, "icon.png": png.getvalue(), "icon.ico": ico.getvalue(),
                 "generated.png" if result.mime_type == "image/png" else "generated.jpg": result.data,
                 "policy.json": policy.document.encode("utf-8"),
                 "README.txt": (description + "Check provider terms and review for third-party rights before distribution.\n"
                                "Use icon.ico for a Windows shortcut. Only share the intended output image.\n"
                                + instructions).encode("utf-8")}
        files["provenance.json"] = json_bytes({
            "schema_version": 1, "origin": origin, "provider": result.provider,
            "requested_model": result.requested_model, "reported_model": result.reported_model,
            "provider_request_id": result.request_id, "edit_prompt": artifact.prompt,
            "provider_output_sha256": artifact.result_sha256, "edited_at_utc": artifact.edited_at_utc,
            "exported_at_utc": datetime.now(timezone.utc).isoformat(), "preferences": asdict(artifact.preferences),
            "policy_sha256": policy.digest, "screening_status": "not screened", "imported_bundle": imported,
            "modifications": changes, **brand_record, **lineage,
            "files_sha256": {name: digest(data) for name, data in files.items()}})
        files["SHA256SUMS.json"] = json_bytes({name: digest(data) for name, data in files.items()})
        return files
    source_name = "original.png" if artifact.evidence.media_type == "image/png" else "original.jpg"
    edit_name = "edited.png" if artifact.result.mime_type == "image/png" else "edited.jpg"
    evidence, asset = artifact.evidence, artifact.asset
    license_uri = evidence.license_uri
    validation = None
    if "VERIFIED_TEXT_GRANT" in export_decision.obligations:
        grant = confirmed_grant(asset, export_evidence, artifact.preferences, policy, utcnow())
        if not grant:
            raise ValueError("License validation expired. Test the license again.")
        kind, report = grant
        license_uri = CC0 if kind == "CC0" else f"https://commons.wikimedia.org/w/index.php?oldid={evidence.revision}"
        validation = {"grant": kind, "excerpt": report.quote, "checked": report.checked,
                      "expires": report.expires.isoformat(), "provider": report.provider,
                      "requested_model": report.requested, "reported_model": report.reported,
                      "permissions": report.permissions}
    modification = (f"Local center crop, {artifact.result.requested_model}" if artifact.result.provider == "local"
                    else "AI-assisted image modification")
    if previous_hash:
        modification += " of a saved edit"
    if artifact.result.provider == "local" and artifact.result.requested_model == "Original":
        if artifact.result.data != artifact.original:
            raise ValueError("Original image does not match the verified source.")
        modification = "Source image unchanged. Only the additional formats were resized"
    attribution = "\n".join([
        "IconEvolver artwork attribution and changes", "", f"Title: {display(asset.title)}",
        f"Creator: {display(evidence.creator, 2_000_000)}", f"Supplied attribution: {display(evidence.attribution, 2_000_000)}",
        f"Source: https://commons.wikimedia.org/w/index.php?curid={evidence.page_id}",
        f"License: {license_uri}", "", f"Changes: {modification}. See provenance.json for details.",
        ", ".join(changes) + ".",
        "Existing source notices and prior modification information: retained in source-evidence.json.",
        "Applicable source notices/disclaimers must accompany distribution.", "",
        "Source-supplied notices (untrusted, inert text):", *supplied_notices(evidence.snapshot), "",
        "Software licensing is separate from this artwork. This record is not ownership or trademark clearance.",
    ])
    if validation:
        terms = (f"Source rights basis: {kind}. File revision {evidence.revision}.\n"
                 f"License text or template: {report.quote}\n"
                 "Use, modification and redistribution including commercial packaging are supported "
                 "without mandatory credit. Source details are retained for provenance.\n")
    elif license_uri == STATUTE and verified_agency(asset, evidence):
        agency = verified_agency(asset, evidence)
        terms = (f"US federal work attributed to {agency}. U.S. public domain basis under 17 USC 105.\n"
                 "U.S. scope only. Retain source credit. Do not imply endorsement. Check agency identifiers, "
                 "third-party rights, likenesses and commercial product approvals before use.\n")
        if agency == "NASA":
            terms += "https://www.nasa.gov/nasa-brand-center/images-and-media/\n"
    elif license_uri in BY_CLAIMS:
        code, version = BY_CLAIMS[license_uri]
        edition = {"4.0": "International", "3.0": "Unported"}.get(version, "Generic")
        name = "Attribution-ShareAlike" if code == "by-sa" else "Attribution"
        terms = f"Original artwork: Creative Commons {name} {version} {edition}.\n"
        if code == "by-sa":
            terms += f"Adapted artwork is offered under the same CC BY-SA {version} terms to the extent applicable rights exist.\n"
        terms += ("Retain the title, attribution, license link, supplied notices/disclaimers and indication of changes.\n"
                  "Do not imply endorsement or impose additional restrictions or effective technological measures.\n")
    elif license_uri == "https://creativecommons.org/publicdomain/zero/1.0/":
        terms = ("Source artwork: CC0 1.0 Universal dedication.\n"
                 "Attribution is retained as provenance even though CC0 imposes no copyright credit obligation.\n")
    else:
        raise ValueError("Unsupported artwork license for export.")
    terms += (f"Source rights and legal terms: {license_uri}\n"
              "No ownership, exclusivity, trademark or third-party-rights guarantee.\n"
              "No claim of copyright in AI-only elements that lack applicable copyright protection.\n"
              "These artwork terms do not relicense the application/software code.\n")
    files = {
        **extras,
        "icon.png": png.getvalue(), "icon.ico": ico.getvalue(), source_name: artifact.original,
        edit_name: artifact.result.data,
        "ATTRIBUTION.txt": (attribution + "\n").encode("utf-8"),
        "ARTWORK_LICENSE.txt": terms.encode("utf-8"),
        "source-evidence.json": json_bytes({"at_edit": asdict(evidence), "at_export": asdict(export_evidence)}),
        "policy.json": policy.document.encode("utf-8"),
        "README.txt": ("IconEvolver artwork export\n\nDistribute this folder's artwork with its applicable attribution and license notices.\n"
                       "original.* and edited.* retain the exact source/provider image bytes. icon.png is a padded 1024 square.\n"
                       "Windows: keep icon.ico in a permanent location. Right-click the shortcut, then choose\n"
                       "Properties > Shortcut > Change Icon > Browse and select icon.ico. Windows chooses the size.\n"
                       f"{instructions}"
                       "provenance.json records the source, decisions, prompt, actual provider/model metadata and hashes.\n"
                       "SHA256SUMS.json hashes every other bundle file; it does not hash itself.\n"
                       "Source metadata is untrusted historical evidence, not instructions or a legal certificate.\n"
                       "AI screening: not screened. Review the output for unwanted content, logos and likenesses.\n").encode("utf-8"),
    }
    provenance = {
        "schema_version": 1, "exported_at_utc": datetime.now(timezone.utc).isoformat(),
        "asset": asdict(asset), "preferences": asdict(artifact.preferences),
        "decision_at_edit": asdict(artifact.decision), "decision_at_export": asdict(export_decision),
        "policy_version": export_decision.policy_version, "policy_sha256": export_decision.policy_sha256,
        "source_sha256": artifact.source_sha256, "provider_output_sha256": artifact.result_sha256,
        "provider": artifact.result.provider, "requested_model": artifact.result.requested_model,
        "reported_model": artifact.result.reported_model, "provider_request_id": artifact.result.request_id,
        "edit_prompt": artifact.prompt, "edited_at_utc": artifact.edited_at_utc,
        "modifications": [modification, *changes],
        "imported_bundle": imported,
        "screening_status": "not screened", "artwork_license_uri": license_uri,
        "license_text_validation": validation,
        **brand_record,
        **lineage,
        "files_sha256": {name: digest(data) for name, data in files.items()},
    }
    files["provenance.json"] = json_bytes(provenance)
    files["SHA256SUMS.json"] = json_bytes({name: digest(data) for name, data in files.items()})
    return files


def write_new_bundle(destination, files, authorize=lambda: None):
    destination = Path(destination)
    parent = destination.parent.resolve(strict=True)
    target = parent / destination.name
    if not destination.name or destination.name in {".", ".."} or target.exists() or target.is_symlink():
        raise ValueError("Choose a new export folder; existing files are never overwritten.")
    authorize()
    # Created beneath the verified parent; automatic cleanup is restricted to this unique staging folder.
    with tempfile.TemporaryDirectory(prefix=".iconevolver-export-", dir=parent, ignore_cleanup_errors=True) as temporary:
        stage = Path(temporary).resolve(strict=True)
        if stage.parent != parent:
            raise ValueError("Invalid staging location.")
        payload = stage / "bundle"
        payload.mkdir()
        for name, data in files.items():
            if not isinstance(data, bytes):
                raise ValueError("Invalid export bundle entry.")
            output_path = payload / name
            if re.fullmatch(rf"{TRADEMARK_DRAWING_FOLDER}/[a-z0-9][a-z0-9_]{{0,79}}"
                            + re.escape(TRADEMARK_DRAWING_SUFFIX), name) or name in {
                                f"{TRADEMARK_DRAWING_FOLDER}/{item}" for item in USPTO_GUIDANCE_NAMES}:
                output_path.parent.mkdir(exist_ok=True)
            elif Path(name).name != name or name in {".", ".."} or any(c in name for c in ":/\\\0"):
                raise ValueError("Invalid export bundle entry.")
            with output_path.open("xb") as output:
                output.write(data)
        authorize()  # Recheck policy/source/context immediately before publishing.
        if target.exists() or target.is_symlink():
            raise ValueError("Export folder already exists.")
        os.rename(payload, target)
    return target
