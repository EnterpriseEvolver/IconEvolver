"""Local photo protocol. Keep the original file and identity in the desktop client."""

from io import BytesIO
from struct import Struct
import warnings

from PIL import Image, ImageOps

from iconevolver import thumbnail_process
from iconevolver.services.raster import MAX_IMAGE_BYTES, MAX_PIXELS, RasterError, decode_image
from iconevolver.services.thumbnails import REQUEST, PreviewError, DECODE_SECONDS

# Disjoint from search previews. Collage sources keep their single-frame restriction.
LOCAL_FORMATS = {3: None, 4: "image/png", 5: "image/jpeg"}
PIXELS = Struct("!IIB")  # oriented width, height, primary MPO flag
MAX_LOCAL_REPLY = PIXELS.size + 4 * MAX_PIXELS


def local_pixels(data, mime=None):
    """Return only checked, oriented RGBA pixels and the primary-frame marker."""
    if not isinstance(data, bytes) or not 0 < len(data) <= MAX_IMAGE_BYTES or mime not in LOCAL_FORMATS.values():
        raise RasterError("Invalid local image size or type.")
    kind = next(code for code, media_type in LOCAL_FORMATS.items() if media_type == mime)
    packet = thumbnail_process.run_preview(REQUEST.pack(kind, 0, 0, len(data)) + data, DECODE_SECONDS,
                                           max_reply=MAX_LOCAL_REPLY)
    if not isinstance(packet, bytes) or not PIXELS.size < len(packet) <= MAX_LOCAL_REPLY:
        raise PreviewError("Invalid local image reply.")
    width, height, mpo = PIXELS.unpack_from(packet)
    if (min(width, height) < 1 or width * height > MAX_PIXELS
            or len(packet) != PIXELS.size + 4 * width * height
            or mpo not in (0, 1) or (mpo and mime != "image/jpeg")):
        raise PreviewError("Invalid local image pixels.")
    image = Image.frombuffer("RGBA", (width, height), memoryview(packet)[PIXELS.size:], "raw", "RGBA", 0, 1)
    return image, "MPO" if mpo else None


def write_local_pixels(data, mime, target):
    """Worker only. Keep metadata parsing and orientation in the disposable child."""
    image, container = _decode_private_source(data, mime)
    with image:
        ImageOps.exif_transpose(image, in_place=True)
        target.write(PIXELS.pack(*image.size, container == "MPO"))
        # Limit transient storage even for a 16 MP RGBA photo.
        rows = max(1, (1024 * 1024) // (4 * image.width))
        for y in range(0, image.height, rows):
            with image.crop((0, y, image.width, min(y + rows, image.height))) as strip:
                target.write(strip.tobytes())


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
