"""One request per process. No file paths, URLs or Python objects on the wire."""

from pathlib import Path
import sys


def main():
    # Windowed builds must exit quietly on malformed input, without a GUI traceback.
    try:
        return _decode()
    except Exception:
        return 1


def _decode():
    if __name__ == "__main__":
        # Source launch uses python -I and this absolute script path.
        sys.path[:0] = [str(Path(__file__).resolve().parents[1]), sys.argv[1]]
    from iconevolver.discovery.network import MAX_MEDIA, MAX_METADATA
    from iconevolver.services.guard import load_checked_raster
    from iconevolver.services.local_raster import LOCAL_FORMATS, MAX_IMAGE_BYTES, write_local_pixels
    from iconevolver.services.thumbnails import FORMATS, PREVIEW_SIZE, REPLY, REQUEST

    if sys.platform == "win32" and (sys.stdin is None or sys.stdout is None):
        # PyInstaller's windowed bootloader does not create Python stdio objects.
        from iconevolver.clients.windows.thumbnail_job import redirected_pipes
        source, target = redirected_pipes()
    else:
        source, target = sys.stdin.buffer, sys.stdout.buffer

    kind, width, height, size = REQUEST.unpack(source.read(REQUEST.size))
    if kind in LOCAL_FORMATS:
        if width or height or not 0 < size <= MAX_IMAGE_BYTES:
            return 1
    elif kind >= len(FORMATS) or not 0 < size <= (MAX_MEDIA if kind else MAX_METADATA):
        return 1
    data = source.read(size)
    if len(data) != size or source.read(1):
        return 1
    if kind in LOCAL_FORMATS:
        write_local_pixels(data, LOCAL_FORMATS[kind], target)
    else:
        expected = (width, height, FORMATS[kind]) if kind else None
        with load_checked_raster(data, expected) as image:
            image.thumbnail(PREVIEW_SIZE)
            target.write(REPLY.pack(*image.size) + image.convert("RGB").tobytes())
    target.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
