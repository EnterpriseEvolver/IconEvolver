"""Offline, synthetic media and fault injection. Never use a real malicious file."""

from dataclasses import replace
from io import BytesIO
import sys
import time
from unittest.mock import Mock

from PIL import Image
import pytest

from iconevolver import thumbnail_process as desktop
from iconevolver.services.advisor import AdvisorService
from iconevolver.services.guard import AuthorizationError
from iconevolver.services.thumbnails import MAX_REPLY, REPLY, PreviewError, PreviewTimeout, thumbnail
from iconevolver.services.local_raster import local_pixels
from iconevolver.services.raster import RasterError, decode_image
from test_advisor import record


def raster(size=(640, 480), fmt="PNG"):
    data = BytesIO()
    Image.new("RGB", size, "teal").save(data, format=fmt)
    return data.getvalue()


@pytest.mark.parametrize("fmt", ["JPEG", "PNG"])
def test_real_worker_returns_only_small_rgb_and_no_metadata(fmt):
    image = thumbnail(raster(fmt=fmt), run=desktop.run_preview)
    assert image.size == (320, 240) and image.mode == "RGB"
    assert not image.info and image.format is None


def test_source_identity_checked_before_dispatch_and_metadata_in_worker(record):
    item, data = record
    worker = Mock()
    with pytest.raises(AuthorizationError):
        thumbnail(data + b"x", item.evidence, run=worker)
    worker.assert_not_called()
    for change in ({"width": 81}, {"media_type": "image/jpeg"}):
        with pytest.raises(PreviewError):
            thumbnail(data, replace(item.evidence, **change), run=desktop.run_preview)


@pytest.mark.parametrize("packet", [
    b"", b"bad", REPLY.pack(0, 1) + b"foo", REPLY.pack(321, 1) + b"a" * 963,
    REPLY.pack(1, 241) + b"a" * 723, REPLY.pack(1, 1) + b"ab",
    REPLY.pack(1, 1) + b"abcd", b"x" * (MAX_REPLY + 1),
])
def test_parent_rejects_invalid_worker_reply(packet):
    with pytest.raises(PreviewError):
        thumbnail(b"synthetic", run=lambda request, seconds: packet)


def test_parent_never_opens_remote_bytes(record, monkeypatch):
    item, data = record
    monkeypatch.setattr(Image, "open", Mock(side_effect=AssertionError("parent decoded media")))
    image = AdvisorService(thumbnail_fetch=lambda *_: data).viewing_preview(item)
    assert image.getpixel((0, 0)) == (0, 128, 128)


def test_rejects_excess_pixels_and_recovers():
    with pytest.raises(PreviewError):
        thumbnail(raster((2001, 1000)), run=desktop.run_preview)
    assert thumbnail(raster((2, 2)), run=desktop.run_preview).size == (2, 2)


def command(script):
    return [sys._base_executable, "-I", "-S", "-c", script]


@pytest.mark.parametrize("script", [
    "import sys; sys.exit(7)",
    "import sys; sys.stdin.buffer.read(); sys.stdout.buffer.write(bytes(500000))",
])
def test_worker_failure_or_excess_output_then_next_image(monkeypatch, script):
    with monkeypatch.context() as patch:
        patch.setattr(desktop, "_command", lambda: command(script))
        with pytest.raises(PreviewError):
            thumbnail(raster(), run=desktop.run_preview)
    assert thumbnail(raster(), run=desktop.run_preview).size == (320, 240)


@pytest.mark.parametrize("size", [1, 1_000_000])
def test_timeout_covers_blocked_input_and_output_then_reaps_worker(monkeypatch, size):
    started = time.monotonic()
    with monkeypatch.context() as patch:
        patch.setattr(desktop, "_command", lambda: command("import time; time.sleep(30)"))
        with pytest.raises(PreviewTimeout):
            desktop.run_preview(b"x" * size, 0.35)
    assert time.monotonic() - started < 4
    assert thumbnail(raster(), run=desktop.run_preview).size == (320, 240)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows Job Object")
def test_memory_budget_and_job_failure_are_closed(monkeypatch):
    from iconevolver.clients.windows import thumbnail_job

    # The harmless test process reports a small marker if Windows refuses the allocation.
    script = """import sys
sys.stdin.buffer.read()
try:
    buf = bytearray(40 * 1024 * 1024)
except MemoryError:
    sys.stdout.buffer.write(b'limited')
"""
    with monkeypatch.context() as patch:
        patch.setattr(desktop, "_command", lambda: command(script))
        limit = thumbnail_job.limit_worker
        patch.setattr(thumbnail_job, "limit_worker", lambda p: limit(p, memory_bytes=32 * 1024 * 1024))
        assert desktop.run_preview(b"test", 5) == b"limited"
        patch.setattr(thumbnail_job, "limit_worker", Mock(side_effect=OSError("assignment failed")))
        with pytest.raises(PreviewError):
            desktop.run_preview(b"test", 5)
    assert thumbnail(raster(), run=desktop.run_preview).size == (320, 240)


def test_no_inherited_api_settings(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "synthetic")
    monkeypatch.setenv("PYTHONPATH", "unexpected")
    assert not {"GOOGLE_API_KEY", "PYTHONPATH"}.intersection(desktop._environment())


def test_multiframe_and_truncated_media_are_skipped():
    buf = BytesIO()
    frames = [Image.new("RGB", (32, 18), color) for color in ("orange", "blue")]
    frames[0].save(buf, "PNG", save_all=True, append_images=frames[1:])
    for data in (buf.getvalue(), raster()[:45], b"not a raster"):
        with pytest.raises(PreviewError):
            thumbnail(data, run=desktop.run_preview)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows Job Object")
def test_user_cpu_limit_stops_worker_before_elapsed_budget(monkeypatch):
    from iconevolver.clients.windows import thumbnail_job

    with monkeypatch.context() as patch:
        limit = thumbnail_job.limit_worker
        patch.setattr(thumbnail_job, "limit_worker", lambda p: limit(p, cpu_seconds=1))
        # Consume a bounded amount of user CPU and signal a failure if the job did not stop us.
        script = """import sys, time
sys.stdin.buffer.read()
until = time.process_time() + 2
while time.process_time() < until:
    sum(range(1000))
sys.stdout.buffer.write(b'survived')
"""
        patch.setattr(desktop, "_command", lambda: command(script))
        with pytest.raises(PreviewError) as error:
            desktop.run_preview(b"test", 8)
        assert not isinstance(error.value, PreviewTimeout)
    assert thumbnail(raster(), run=desktop.run_preview).size == (320, 240)


def test_integer_tiff_rejected_at_image_boundaries():
    """Ordinary, benign signed pixels. No ImageMath arithmetic is needed."""
    stream = BytesIO()
    Image.new("I", (4, 3), 7).save(stream, format="TIFF")
    data = stream.getvalue()
    with pytest.raises(PreviewError):
        thumbnail(data, run=desktop.run_preview)
    for mime in (None, "image/jpeg", "image/png"):
        with pytest.raises(PreviewError):
            local_pixels(data, mime)
        with pytest.raises(RasterError):
            decode_image(data, mime)
