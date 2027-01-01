"""Compose an ordered selection of local images into a print-size raster."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from io import BytesIO
import json

from PIL import Image, ImageOps

from iconevolver.domain.verification import utcnow
from iconevolver.policy.engine import Policy
from iconevolver.services import image_library
from iconevolver.services.export import digest, json_bytes, write_new_bundle
from iconevolver.services.local_raster import local_pixels
from iconevolver.services.thumbnails import PreviewTimeout, PreviewError
from iconevolver.services.raster import RasterError


DPI = 300
MAX_OUTPUT_PIXELS = 32_000_000
PERMISSION = "I own or have permission to use and combine these images for this print project."
SCOPE = "Local print project. No public license or Community eligibility is asserted for the collage."

# Width and height in inches. Mug values are editable starting points for a flat print area.
TARGETS = {
    "Photo / frame 3 × 5": ("3", "5"),
    "Photo / frame 4 × 6": ("4", "6"),
    "Photo / frame 5 × 7": ("5", "7"),
    "Photo / frame 8 × 10": ("8", "10"),
    "Photo / frame 8 × 12": ("8", "12"),
    "Photo / frame 11 × 14": ("11", "14"),
    "Photo / frame 12 × 12": ("12", "12"),
    "Photo / frame 12 × 18": ("12", "18"),
    "Photo / frame 16 × 20": ("16", "20"),
    "Greeting card A2 front": ("5.5", "4.25"),
    "Greeting card A7 front": ("7", "5"),
    "Postcard 4 × 6 front": ("6", "4"),
    "Postcard 5 × 7 front": ("7", "5"),
    "8 oz coffee mug print area": ("6.5", "2.5"),
    "20 oz coffee mug print area": ("10", "4.6"),
    "Custom dimensions": ("6", "4"),
}


@dataclass(frozen=True)
class Pattern:
    columns: int
    rows: int
    # (column, row, column span, row span), in list order.
    cells: tuple[tuple[int, int, int, int], ...]


def _grid(columns, rows):
    return Pattern(columns, rows, tuple((column, row, 1, 1)
                                         for row in range(rows) for column in range(columns)))


PATTERNS = {
    "2 – Side by side": _grid(2, 1),
    "2 – Stacked": _grid(1, 2),
    "3 – Equal columns": _grid(3, 1),
    "3 – Equal rows": _grid(1, 3),
    "3 – Featured left": Pattern(2, 2, ((0, 0, 1, 2), (1, 0, 1, 1), (1, 1, 1, 1))),
    "3 – Featured top": Pattern(2, 2, ((0, 0, 2, 1), (0, 1, 1, 1), (1, 1, 1, 1))),
    "4 – 2 × 2 grid": _grid(2, 2),
    "4 – Featured left": Pattern(3, 3, ((0, 0, 2, 3), (2, 0, 1, 1), (2, 1, 1, 1), (2, 2, 1, 1))),
    "4 – Featured top": Pattern(3, 3, ((0, 0, 3, 2), (0, 2, 1, 1), (1, 2, 1, 1), (2, 2, 1, 1))),
    "5 – Featured center": Pattern(4, 2, ((1, 0, 2, 2), (0, 0, 1, 1), (0, 1, 1, 1), (3, 0, 1, 1), (3, 1, 1, 1))),
    "6 – 3 × 2 grid": _grid(3, 2),
    "6 – 2 × 3 grid": _grid(2, 3),
    "9 – 3 × 3 grid": _grid(3, 3),
}
SPACING = {"None": 0, "0.1 inch": 30, "0.25 inch": 75}
FITTING = ("Fill cells (crop)", "Fit whole images")


class CollageError(Exception):
    pass


def print_size(width, height):
    try:
        inches = tuple(Decimal(value) for value in (width, height))
        if any(not value.is_finite() or not Decimal("0.5") <= value <= 24 for value in inches):
            raise ValueError
        size = tuple(int((value * DPI).to_integral_value(rounding=ROUND_HALF_UP)) for value in inches)
        if size[0] * size[1] > MAX_OUTPUT_PIXELS:
            raise ValueError
        return size
    except (InvalidOperation, ValueError, TypeError, OverflowError):
        raise CollageError("Use dimensions from 0.5 to 24 inches, up to 32 megapixels at 300 DPI.") from None


def rectangles(size, pattern, spacing):
    def axis(length, units):
        available = length - (units + 1) * spacing
        if available < units:
            raise CollageError("The spacing is too large for this print size and pattern.")
        starts = [spacing + round(i * available / units) + i * spacing for i in range(units)]
        ends = [spacing + round((i + 1) * available / units) + i * spacing for i in range(units)]
        return starts, ends

    xs, xe = axis(size[0], pattern.columns)
    ys, ye = axis(size[1], pattern.rows)
    return tuple((xs[x], ys[y], xe[x + w - 1], ye[y + h - 1]) for x, y, w, h in pattern.cells)


@dataclass(frozen=True)
class RenderedCollage:
    png: bytes
    jpeg: bytes
    preview: bytes
    receipt: dict
    upscaled: int


def render(list_id, name, start, target, width, height, pattern_name, spacing_name, fit, *, confirmed,
           policy_loader=Policy.load):
    if confirmed is not True:
        raise CollageError("Confirm permission to use the images before creating a collage.")
    policy = policy_loader()
    if not policy.validated():
        raise CollageError("The installed license policy could not be validated.")
    if target not in TARGETS or pattern_name not in PATTERNS or spacing_name not in SPACING or fit not in FITTING:
        raise CollageError("Select a supported print target, pattern, spacing and image fit.")
    size = print_size(width, height)
    pattern = PATTERNS[pattern_name]
    boxes = rectangles(size, pattern, SPACING[spacing_name])
    rows = image_library.list_items(list_id)
    if type(start) is not int or start < 1 or start + len(boxes) - 1 > len(rows):
        raise CollageError("Choose a starting image and a pattern that fit the ordered list.")
    sources = []
    upscaled = 0
    with Image.new("RGB", size, "white") as canvas:
        for (_, key, _), box in zip(rows[start - 1:start - 1 + len(boxes)], boxes):
            draft, metadata = image_library.load_for_edit(key)
            image_hash = digest(draft.source)
            try:
                saved = json.loads(metadata) if metadata else None
                if metadata is not None and (not isinstance(saved, dict) or saved.get("sha256") != image_hash):
                    raise ValueError
                source, _ = local_pixels(draft.source)
                with source:
                    cell_size = (box[2] - box[0], box[3] - box[1])
                    scales = (cell_size[0] / source.width, cell_size[1] / source.height)
                    if fit == FITTING[0]:
                        fitted = ImageOps.fit(source, cell_size, method=Image.Resampling.LANCZOS)
                        upscaled += max(scales) > 1
                    else:
                        fitted = ImageOps.contain(source, cell_size, method=Image.Resampling.LANCZOS)
                        upscaled += min(scales) > 1
                    with fitted:
                        offset = (box[0] + (cell_size[0] - fitted.width) // 2,
                                  box[1] + (cell_size[1] - fitted.height) // 2)
                        canvas.paste(fitted, offset, fitted.getchannel("A"))
                    sources.append({"library_id": key, "name": draft.name, "sha256": image_hash,
                                    "source_pixels": list(source.size), "cell_pixels": list(box),
                                    "brand_asset": image_library.is_brand(image_hash),
                                    "saved_provenance": saved})
            except PreviewTimeout:
                raise CollageError("A photo took too long to open. Retry or choose a smaller copy.") from None
            except PreviewError:
                raise CollageError("A photo could not be opened safely. Check it in My images.") from None
            except (ValueError, TypeError, RasterError, RecursionError, OSError):
                raise CollageError("An image or its saved provenance is damaged. Reopen My images.") from None
        png, jpeg, preview = BytesIO(), BytesIO(), BytesIO()
        canvas.save(png, format="PNG", dpi=(DPI, DPI))
        canvas.save(jpeg, format="JPEG", dpi=(DPI, DPI), quality=95, subsampling=0)
        canvas.thumbnail((640, 340), Image.Resampling.LANCZOS)
        canvas.save(preview, format="PNG")
    receipt = {"schema_version": 1, "origin": "local_collage", "policy_sha256": policy.digest,
               "image_list": {"id": list_id, "name": name, "start": start},
               "target": target, "print_dimensions_inches": [side / DPI for side in size],
               "pixel_size": list(size), "dpi": DPI, "pattern": pattern_name, "spacing": spacing_name,
               "image_fit": fit, "sources": sources, "upscaled_images": upscaled,
               "scope": SCOPE, "permission_statement": PERMISSION, "created_at_utc": utcnow().isoformat()}
    return RenderedCollage(png.getvalue(), jpeg.getvalue(), preview.getvalue(), receipt, upscaled)


def export(result, destination, *, confirmed, context_valid=lambda: True, policy_loader=Policy.load):
    def authorize():
        policy = policy_loader()
        if (confirmed is not True or not context_valid() or not policy.validated()
                or policy.digest != result.receipt["policy_sha256"]):
            raise CollageError("The permission or policy changed. Preview your collage again.")

    authorize()
    notice = (f"IconEvolver print collage\n\n{SCOPE}\n{PERMISSION}\n"
              "Retain applicable source credits and permissions. Saved provenance is historical.\n"
              "Verify printer dimensions, bleed, safe areas and mug wrap requirements before printing.\n"
              "The PNG and JPEG contain the same composition at 300 DPI.\n")
    files = {"collage.png": result.png, "collage.jpg": result.jpeg, "PRINT_README.txt": notice.encode("utf-8")}
    files["provenance.json"] = json_bytes({**result.receipt, "exported_at_utc": utcnow().isoformat(),
                                          "files_sha256": {name: digest(data) for name, data in files.items()}})
    files["SHA256SUMS.json"] = json_bytes({name: digest(data) for name, data in files.items()})
    return write_new_bundle(destination, files, authorize)
