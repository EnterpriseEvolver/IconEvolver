"""Search preview contract. Only bounded RGB pixels cross back to the client."""

from collections.abc import Callable
from struct import Struct

from PIL import Image

from iconevolver.discovery.network import MAX_MEDIA, MAX_METADATA
from iconevolver.services.guard import AuthorizationError, check_source_bytes

DECODE_SECONDS = 5.0
PREVIEW_SIZE = (320, 240)
# Source format (0 = view only), expected dimensions, input byte count.
REQUEST = Struct("!BIII")
FORMATS = ("", "image/png", "image/jpeg")
REPLY = Struct("!HH")
MAX_REPLY = REPLY.size + 3 * PREVIEW_SIZE[0] * PREVIEW_SIZE[1]


class PreviewError(OSError):
    """The decoder failed, rejected input or exceeded its budget."""


class PreviewTimeout(PreviewError):
    """The client can offer a retry without exposing decoder output."""


# Desktop transport takes a bounded request and a wall-clock budget in seconds.
# A native client can implement the thumbnail operation without this wire format.
def thumbnail(data: bytes, evidence=None, *, run: Callable[[bytes, float], bytes]) -> Image.Image:
    if not isinstance(data, bytes) or not 0 < len(data) <= (MAX_METADATA if evidence is None else MAX_MEDIA):
        raise PreviewError("Invalid preview size.")
    kind = width = height = 0
    if evidence is not None:
        check_source_bytes(data, evidence)
        width, height = evidence.width, evidence.height
        if (type(width) is not int or type(height) is not int or min(width, height) <= 0
                or width * height > 16_000_000 or evidence.media_type not in FORMATS[1:]):
            raise AuthorizationError("Invalid source image metadata.")
        kind = FORMATS.index(evidence.media_type)
    packet = run(REQUEST.pack(kind, width, height, len(data)) + data, DECODE_SECONDS)
    if not isinstance(packet, bytes) or not REPLY.size < len(packet) <= MAX_REPLY:
        raise PreviewError("Invalid preview output.")
    w, h = REPLY.unpack_from(packet)
    if not (0 < w <= PREVIEW_SIZE[0] and 0 < h <= PREVIEW_SIZE[1] and len(packet) == REPLY.size + 3 * w * h):
        raise PreviewError("Invalid preview pixels.")
    return Image.frombytes("RGB", (w, h), packet[REPLY.size:])
