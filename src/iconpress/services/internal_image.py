"""Local-only, user-authorized edits. No catalog decision or provider handle."""

from dataclasses import asdict, dataclass
from io import BytesIO
from pathlib import Path
import unicodedata

from PIL import Image, ImageOps

from iconpress.domain.editing import LOCAL_PRESETS
from iconpress.domain.verification import utcnow
from iconpress.policy.engine import Policy
from iconpress.services.export import ICO_SIZES, digest, json_bytes, write_new_bundle
from iconpress.services.raster import MAX_IMAGE_BYTES, RasterError, decode_image, shaped_png

FORMATS = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}
STYLES = ("Fit whole image", *LOCAL_PRESETS)
STATEMENT = "I own this image or have permission to modify and use it for private or internal purposes."
SCOPE = "Private or internal use only. No public license granted. Ownership and permission are self-reported."


class InternalError(Exception):
    """Safe to show in the local editor."""


@dataclass(frozen=True)
class Options:
    style: str = STYLES[0]
    rotation: int = 0
    grayscale: bool = False

    def __post_init__(self):
        if (self.style not in STYLES or type(self.rotation) is not int
                or self.rotation not in (0, 90, 180, 270) or type(self.grayscale) is not bool):
            raise InternalError("Choose a supported style and rotation.")


def _label(value, required=False):
    if (not isinstance(value, str) or len(value) > 160 or (required and not value.strip())
            or any(unicodedata.category(c).startswith("C") for c in value)):
        raise InternalError("Enter an owner or organization. Use up to 160 characters per field on one line.")
    return value.strip()


def _png(image):
    output = BytesIO()
    image.info.clear()
    image.save(output, format="PNG")
    return output.getvalue()


class InternalEditor:
    """One bounded snapshot per window. Editing and export never read the path again."""

    def __init__(self, path, preferences, policy_loader=Policy.load):
        self._policy_loader = policy_loader
        self._preferences = preferences
        self._policy_digest = self._policy().digest
        self._edit = None
        path = Path(path)
        mime = FORMATS.get(path.suffix.lower())
        if not mime:
            raise InternalError("Choose a PNG or JPEG. For SVG, export a PNG in your design app first.")
        try:
            if not path.is_file():
                raise InternalError("Select a regular PNG or JPEG file.")
            with path.open("rb") as stream:
                data = stream.read(MAX_IMAGE_BYTES + 1)
            with decode_image(data, mime) as image:
                ImageOps.exif_transpose(image, in_place=True)
                self.size = image.size
                image.thumbnail((330, 270), Image.Resampling.LANCZOS)
                self.preview = _png(image)
        except (OSError, ValueError, RasterError, SyntaxError):
            raise InternalError("Choose a valid single-frame PNG or JPEG up to 10 MB and 16 megapixels.") from None
        self._data = data
        self._mime = mime
        self._source_hash = digest(data)

    def _policy(self):
        policy = self._policy_loader()
        if self._preferences.intended_use == "brand":
            raise InternalError("Brand identity requires separate review. Editing is disabled.")
        if not policy.validated():
            raise InternalError("The installed policy could not be validated.")
        return policy

    def _check(self):
        if self._policy().digest != self._policy_digest or digest(self._data) != self._source_hash:
            raise InternalError("The image or policy changed. Import the file again.")

    def apply(self, owner, reference, confirmed, options):
        self._edit = None
        self._check()
        if confirmed is not True or not isinstance(options, Options):
            raise InternalError("Confirm your permission before applying changes.")
        owner, reference = _label(owner, required=True), _label(reference)
        with decode_image(self._data, self._mime) as image:
            ImageOps.exif_transpose(image, in_place=True)
            if options.style == STYLES[0]:
                scale = 1024 / max(image.size)
                size = tuple(max(1, round(length * scale)) for length in image.size)
                fitted = image.resize(size, Image.Resampling.LANCZOS)
                canvas = Image.new("RGBA", (1024, 1024))
                canvas.paste(fitted, ((1024 - fitted.width) // 2, (1024 - fitted.height) // 2))
            else:
                canvas = ImageOps.fit(image, (1024, 1024), method=Image.Resampling.LANCZOS)
        if options.rotation:
            canvas = canvas.rotate(-options.rotation)
        if options.grayscale:
            gray = ImageOps.grayscale(canvas)
            canvas = Image.merge("RGBA", (gray, gray, gray, canvas.getchannel("A")))
        canvas.info.clear()
        png = shaped_png(canvas, "Square crop" if options.style == STYLES[0] else options.style)
        self._edit = (owner, reference, options, png, utcnow().isoformat())
        return png

    def export(self, destination, *, context_valid=lambda: True):
        edit = self._edit
        if edit is None:
            raise InternalError("Apply your changes before saving.")

        def authorize():
            self._check()
            if self._edit is not edit or not context_valid():
                raise InternalError("The edit is no longer current. Apply your changes again.")

        authorize()
        owner, reference, options, png, timestamp = edit
        ico = BytesIO()
        with decode_image(png, "image/png") as image:
            image.save(ico, format="ICO", sizes=ICO_SIZES)
        notice = "\n".join((
            "IconPress internal-use record", "", SCOPE, "", STATEMENT,
            f"Owner or organization: {owner}", f"Permission reference: {reference or 'None supplied'}",
            f"Confirmed at edit (UTC): {timestamp}", f"Source SHA-256: {self._source_hash}",
            f"Style: {options.style}. Clockwise rotation: {options.rotation}. Grayscale: {options.grayscale}.",
            "Use icon.png or icon.ico internally. Retain any existing agreements and required notices.",
            "No AI processing or third-party rights review was performed.", "",
        ))
        files = {"icon.png": png, "icon.ico": ico.getvalue(), "INTERNAL_USE.txt": notice.encode("utf-8")}
        files["provenance.json"] = json_bytes({
            "schema_version": 1, "origin": "internal_upload", "provider": "local",
            "permission_record_version": 1, "permission_statement": STATEMENT, "scope": SCOPE,
            "owner": owner, "permission_reference": reference, "source_sha256": self._source_hash,
            "source_type": self._mime, "source_size": self.size, "modifications": asdict(options),
            "edited_at_utc": timestamp, "exported_at_utc": utcnow().isoformat(),
            "files_sha256": {name: digest(data) for name, data in files.items()},
        })
        files["SHA256SUMS.json"] = json_bytes({name: digest(data) for name, data in files.items()})
        return write_new_bundle(destination, files, authorize)
