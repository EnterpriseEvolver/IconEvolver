"""Bounded, single-frame PNG/JPEG decoding for untrusted provider images."""

from io import BytesIO
import warnings

from PIL import Image, ImageChops, ImageDraw, ImageOps, UnidentifiedImageError

MAX_IMAGE_BYTES = 10_000_000
MAX_PIXELS = 16_000_000


class RasterError(Exception):
    pass


def decode_image(data, mime_type=None):
    if not isinstance(data, bytes) or not 0 < len(data) <= MAX_IMAGE_BYTES:
        raise RasterError("Image is missing or exceeds the byte limit.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data), formats=("PNG", "JPEG")) as image:
                if (image.width * image.height > MAX_PIXELS or getattr(image, "n_frames", 1) != 1
                        or mime_type is not None and Image.MIME.get(image.format) != mime_type):
                    raise RasterError("Image dimensions, format or frame count rejected.")
                image.verify()
            with Image.open(BytesIO(data), formats=("PNG", "JPEG")) as image:
                image.load()
                return image.convert("RGBA")
    except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise RasterError("Invalid or unsafe PNG/JPEG image.") from None


def preview_png(data, mime_type=None):
    with decode_image(data, mime_type) as image:
        image.thumbnail((360, 300), Image.Resampling.LANCZOS)
        output = BytesIO()
        image.save(output, format="PNG")
        return output.getvalue()


def local_icon(data, style):
    """A center crop with optional antialiased corners. Preserve existing transparency."""
    with decode_image(data) as original:
        icon = ImageOps.fit(ImageOps.exif_transpose(original), (1024, 1024), method=Image.Resampling.LANCZOS)
    return shaped_png(icon, style)


def shaped_png(icon, style):
    """Apply a preset to a 1024px RGBA canvas owned by the caller."""
    if style != "Square crop":
        mask = Image.new("L", (2048, 2048))
        draw = ImageDraw.Draw(mask)
        if style == "Circle":
            draw.ellipse((0, 0, 2047, 2047), fill=255)
        elif style == "Rounded square":
            draw.rounded_rectangle((0, 0, 2047, 2047), radius=400, fill=255)
        else:
            raise ValueError("Unsupported style.")
        alpha = mask.resize(icon.size, Image.Resampling.LANCZOS)
        icon.putalpha(ImageChops.multiply(icon.getchannel("A"), alpha))
    output = BytesIO()
    icon.save(output, format="PNG")
    return output.getvalue()
