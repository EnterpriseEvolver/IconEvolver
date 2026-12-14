"""Bounded, single-frame PNG/JPEG decoding for untrusted provider images."""

from io import BytesIO
import warnings

from PIL import Image, UnidentifiedImageError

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
