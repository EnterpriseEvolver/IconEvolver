"""Private edits with separate per-request AI consent. No catalog decision or provider handle."""

from dataclasses import asdict, dataclass
from io import BytesIO
import json
from pathlib import Path
import unicodedata
import warnings

from PIL import Image, ImageEnhance, ImageOps

from iconevolver.domain.editing import ImageEditConfig, ImageResult, LOCAL_PRESETS
from iconevolver.domain.intent import bounded_text
from iconevolver.domain.verification import utcnow
from iconevolver.policy.engine import Policy
from iconevolver.services import image_library
from iconevolver.services.export import ICO_SIZES, digest, json_bytes, write_new_bundle
from iconevolver.services.raster import MAX_IMAGE_BYTES, MAX_PIXELS, RasterError, decode_image, shaped_png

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
    zoom: int = 100
    horizontal: int = 50
    vertical: int = 50
    brightness: int = 100
    contrast: int = 100

    def __post_init__(self):
        if (self.style not in STYLES or type(self.rotation) is not int
                or self.rotation not in (0, 90, 180, 270) or type(self.grayscale) is not bool):
            raise InternalError("Choose a supported style and rotation.")
        for value, low, high in ((self.zoom, 100, 300), (self.horizontal, 0, 100),
                                 (self.vertical, 0, 100), (self.brightness, 0, 200),
                                 (self.contrast, 0, 200)):
            if type(value) is not int or not low <= value <= high:
                raise InternalError("Invalid adjustment. Reset the image controls.")


@dataclass(frozen=True)
class AIRecord:
    provider: str
    requested_model: str
    reported_model: str | None
    input_sha256: str
    upload_sha256: str
    output_sha256: str
    approved_utc: str

    def __post_init__(self):
        ImageEditConfig(self.provider, self.requested_model)
        if self.provider == "local":
            raise ValueError
        if self.reported_model is not None:
            bounded_text(self.reported_model, 200)
        for value in (self.input_sha256, self.upload_sha256, self.output_sha256):
            if len(value) != 64 or len(bytes.fromhex(value)) != 32:
                raise ValueError
        bounded_text(self.approved_utc, 48)


def _frame(image, options):
    # Crop in source coordinates to avoid allocating a large intermediate image.
    width, height = image.size
    edge = max(image.size) if options.style == STYLES[0] else min(image.size)
    scale = 1024 * options.zoom / (100 * edge)
    w, h = min(width, 1024 / scale), min(height, 1024 / scale)
    left = (width - w) * options.horizontal / 100
    top = (height - h) * options.vertical / 100
    size = (max(1, round(w * scale)), max(1, round(h * scale)))
    fitted = image.resize(size, Image.Resampling.LANCZOS,
                          box=(left, top, min(width, left + w), min(height, top + h)))
    if options.brightness != 100:
        fitted = ImageEnhance.Brightness(fitted).enhance(options.brightness / 100)
    if options.contrast != 100:
        fitted = ImageEnhance.Contrast(fitted).enhance(options.contrast / 100)
    canvas = Image.new("RGBA", (1024, 1024))
    canvas.paste(fitted, ((1024 - fitted.width) // 2, (1024 - fitted.height) // 2))
    return canvas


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


def _decode_private_source(data, mime):
    """Accept the primary photo of a bounded local JPEG/MPO; other decoders stay strict."""
    try:
        return decode_image(data, mime), None
    except RasterError:
        if mime != "image/jpeg" or not 0 < len(data) <= MAX_IMAGE_BYTES:
            raise
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data), formats=("JPEG",)) as image:
                if (image.format != "MPO" or image.n_frames < 2
                        or image.width * image.height > MAX_PIXELS):
                    raise RasterError("Invalid or unsafe private JPEG/MPO image.")
                # Do not decode auxiliary depth or alternate photographs.
                image.load()
                return image.convert("RGBA"), "MPO"
    except (OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise RasterError("Invalid or unsafe private JPEG/MPO image.") from None


class InternalEditor:
    """One bounded snapshot per window. Editing and export never read the path again."""

    def __init__(self, path, preferences, policy_loader=Policy.load):
        self._policy_loader = policy_loader
        self._preferences = preferences
        self._policy_digest = self._policy().digest
        self._edit = None
        draft = path if isinstance(path, image_library.Draft) else None
        self.draft_key = draft.key if draft else None
        self.name = draft.name if draft else Path(path).name
        self.settings = ("", "", Options())
        self.ai = None
        mime = FORMATS.get(Path(self.name).suffix.lower())
        if not mime:
            raise InternalError("Choose a PNG or JPEG. For SVG, export a PNG in your design app first.")
        try:
            if draft:
                data = draft.source
                try:
                    saved = json.loads(draft.settings)
                    if saved.get("ai"):
                        self.ai = AIRecord(**saved["ai"])
                        if self.ai.output_sha256 != digest(data):
                            raise ValueError
                    self.settings = (_label(saved["owner"]), _label(saved["reference"]), Options(**saved["options"]))
                except (TypeError, KeyError, ValueError, RecursionError):
                    raise InternalError("Invalid draft settings. Import the original again.") from None
            else:
                path = Path(path)
                if not path.is_file():
                    raise InternalError("Select a regular PNG or JPEG file.")
                with path.open("rb") as stream:
                    data = stream.read(MAX_IMAGE_BYTES + 1)
            image, self.source_container = _decode_private_source(data, mime)
            with image:
                ImageOps.exif_transpose(image, in_place=True)
                self.size = image.size
                image.thumbnail((330, 270), Image.Resampling.LANCZOS)
                self.preview = _png(image)
        except (OSError, ValueError, RasterError, SyntaxError):
            raise InternalError("Choose a valid PNG, JPEG or primary MPO photo up to 10 MB and 16 megapixels.") from None
        self._data = data
        self._mime = mime
        self._source_hash = digest(data)

    def save_draft(self, owner, reference, options):
        self._check()
        settings = json.dumps({"owner": _label(owner), "reference": _label(reference),
                               "options": asdict(options), "ai": asdict(self.ai) if self.ai else None})
        with decode_image(self.preview) as image:
            image.thumbnail((88, 60), Image.Resampling.LANCZOS)
            thumb = _png(image)
        draft = image_library.Draft(self.name, self._data, settings, self.draft_key)
        self.draft_key = image_library.save(draft, thumb)
        return self.draft_key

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
        image, _ = _decode_private_source(self._data, self._mime)
        with image:
            ImageOps.exif_transpose(image, in_place=True)
            canvas = _frame(image, options)
        if options.rotation:
            canvas = canvas.rotate(-options.rotation)
        if options.grayscale:
            gray = ImageOps.grayscale(canvas)
            canvas = Image.merge("RGBA", (gray, gray, gray, canvas.getchannel("A")))
        canvas.info.clear()
        png = shaped_png(canvas, "Square crop" if options.style == STYLES[0] else options.style)
        self._edit = (owner, reference, options, png, utcnow().isoformat())
        return png

    def edit_with_ai(self, service, prompt, config, *, upload_confirmed, context_valid):
        edit = self._edit
        if not edit or upload_confirmed is not True or not context_valid():
            raise InternalError("Apply changes and approve this upload first.")
        self._check()
        owner, reference, _, png, _ = edit
        approved = utcnow().isoformat()
        try:
            config = ImageEditConfig(config.provider, config.model)
            prompt = bounded_text(prompt, 1000)
            if config.provider == "local":
                raise ValueError
            key = service.credentials.get(config.provider)
            if not key:
                raise InternalError("Add your provider key in AI settings before using AI edit.")
            if key in prompt or key in config.model:
                raise InternalError("Remove the API key from the prompt or model.")
            # Composite the displayed icon to clear hidden RGB under transparent pixels.
            with decode_image(png, "image/png") as image:
                upload = _png(Image.alpha_composite(Image.new("RGBA", image.size), image))
            adapter = service.provider_editor(config, key)
            from iconevolver.orchestration.editing import invoke_image_editor
            self._check()
            if self._edit is not edit or not context_valid():
                raise InternalError("Editing context changed. Upload cancelled.")
            result = invoke_image_editor(adapter, upload, prompt)
            if (not isinstance(result, ImageResult) or result.provider != config.provider
                    or result.requested_model != config.model or result.mime_type not in FORMATS.values()
                    or (result.reported_model is not None and key in bounded_text(result.reported_model, 200))):
                raise ValueError
            with decode_image(result.data, result.mime_type) as image:
                ImageOps.exif_transpose(image, in_place=True)
                output = _png(_frame(image, Options()))
            record = AIRecord(config.provider, config.model, result.reported_model,
                              self._source_hash, digest(upload), digest(output), approved)
            self._check()
            if self._edit is not edit or not context_valid():
                raise InternalError("Editing context changed. Result discarded.")
            settings = json.dumps({"owner": owner, "reference": reference,
                                   "options": asdict(Options()), "ai": asdict(record)})
            return InternalEditor(image_library.Draft("AI - " + Path(self.name).stem[:220] + ".png",
                                  output, settings), self._preferences, self._policy_loader)
        except InternalError:
            raise
        except Exception:
            raise InternalError("AI edit failed. Check the prompt, key, billing, model access and connection.") from None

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
            "IconEvolver internal-use record", "", SCOPE, "", STATEMENT,
            f"Owner or organization: {owner}", f"Permission reference: {reference or 'None supplied'}",
            f"Confirmed at edit (UTC): {timestamp}", f"Source SHA-256: {self._source_hash}",
            *(('Source container: MPO. Primary photo (frame 0) selected for editing.',) if self.source_container == "MPO" else ()),
            f"Style: {options.style}. Clockwise rotation: {options.rotation}. Grayscale: {options.grayscale}.",
            f"Zoom {options.zoom}%, focus {options.horizontal}% / {options.vertical}%, "
            f"brightness {options.brightness}%, contrast {options.contrast}%.",
            "Use icon.png or icon.ico internally. Retain any existing agreements and required notices.",
            (f"AI edit via {self.ai.provider}. Requested {self.ai.requested_model}. "
             f"Reported {self.ai.reported_model or 'not reported'}. Review provider terms."
             if self.ai else "No AI processing in this editor session."),
            "No third-party rights review was performed.", "",
        ))
        files = {"icon.png": png, "icon.ico": ico.getvalue(), "INTERNAL_USE.txt": notice.encode("utf-8")}
        files["provenance.json"] = json_bytes({
            "schema_version": 1, "origin": "internal_upload", "provider": self.ai.provider if self.ai else "local",
            "ai_edit": asdict(self.ai) if self.ai else None,
            "permission_record_version": 1, "permission_statement": STATEMENT, "scope": SCOPE,
            "owner": owner, "permission_reference": reference, "source_sha256": self._source_hash,
            "source_type": self._mime, "source_size": self.size, "modifications": asdict(options),
            **({"source_container": "MPO", "source_frame": 0} if self.source_container == "MPO" else {}),
            "edited_at_utc": timestamp, "exported_at_utc": utcnow().isoformat(),
            "files_sha256": {name: digest(data) for name, data in files.items()},
        })
        files["SHA256SUMS.json"] = json_bytes({name: digest(data) for name, data in files.items()})
        return write_new_bundle(destination, files, authorize)
