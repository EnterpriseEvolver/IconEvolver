"""Synthetic local photos, memory-only drafts and disposable process fault tests."""

from io import BytesIO
import sys
import time
from unittest.mock import Mock

from PIL import Image
import pytest

from iconevolver import thumbnail_process as desktop
from iconevolver.domain.verification import Preferences
from iconevolver.services import image_library
from iconevolver.services.internal_image import InternalEditor, InternalError, Options
from iconevolver.services.local_raster import MAX_LOCAL_REPLY, PIXELS, local_pixels
from iconevolver.services.raster import MAX_IMAGE_BYTES, MAX_PIXELS, RasterError
from iconevolver.services.thumbnails import PreviewError, PreviewTimeout
from test_internal_image import artwork


@pytest.mark.parametrize("fmt", ["JPEG", "PNG"])
def test_exact_file_and_pixel_limits_preserve_full_resolution(tmp_path, fmt):
    stream = BytesIO()
    with Image.new("RGBA" if fmt == "PNG" else "RGB", (4000, 4000), "navy") as photo:
        photo.save(stream, format=fmt)
    path = tmp_path / ("limit." + fmt.lower())
    # Pad after the end marker so the same synthetic file exercises both boundaries.
    path.write_bytes(stream.getvalue().ljust(MAX_IMAGE_BYTES, b"\0"))
    editor = InternalEditor(path, Preferences())
    assert editor.size == (4000, 4000)
    assert editor.apply("Studio", "", True, Options()).startswith(b"\x89PNG")
    with path.open("ab") as out:
        out.write(b"x")
    with pytest.raises(InternalError):
        InternalEditor(path, Preferences())


def test_over_byte_limit_rejected_locally_for_file_and_saved_draft(tmp_path, monkeypatch):
    path = tmp_path / "too-big.png"
    payload = bytes(MAX_IMAGE_BYTES + 1)
    path.write_bytes(payload)
    runner = Mock()
    monkeypatch.setattr(desktop, "run_preview", runner)
    settings = '{"owner":"Studio","reference":"","options":{}}'
    for item in (path, image_library.Draft(path.name, payload, settings)):
        with pytest.raises(InternalError):
            InternalEditor(item, Preferences())
    runner.assert_not_called()


def test_desktop_never_opens_original_and_keeps_oriented_pixels_for_edits(tmp_path, monkeypatch):
    photo = artwork(tmp_path / "synthetic.png")
    original = photo.read_bytes()
    run = Mock(wraps=desktop.run_preview)
    monkeypatch.setattr(desktop, "run_preview", run)
    # Decoder instrumentation in the parent cannot affect the separate worker.
    monkeypatch.setattr(Image, "open", Mock(side_effect=AssertionError("in-process decoder")))
    editor = InternalEditor(photo, Preferences())
    photo.write_bytes(b"changed")
    first = editor.apply("Studio", "", True, Options())
    editor.apply("Studio", "", True, Options(rotation=90))
    assert first == editor.apply("Studio", "", True, Options())
    run.assert_called_once()
    args, kwargs = run.call_args
    assert args[0].endswith(original) and str(photo).encode() not in args[0]
    assert args[1] == 5 and kwargs["max_reply"] == MAX_LOCAL_REPLY


def test_reopening_draft_and_collage_use_worker(tmp_path, monkeypatch):
    from iconevolver.services import collage

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "profile"))
    path = artwork(tmp_path / "draft.png")
    editor = InternalEditor(path, Preferences())
    key = editor.save_draft("Studio", "", Options())
    draft = image_library.load(key)
    collection = image_library.create_list("Print")
    image_library.add_to_list(collection, [key, key])
    with monkeypatch.context() as patch:
        patch.setattr(desktop, "run_preview", Mock(side_effect=PreviewTimeout("secret path")))
        with pytest.raises(InternalError, match="too long") as exc:
            InternalEditor(draft, Preferences())
        assert "secret" not in str(exc.value)
        with pytest.raises(collage.CollageError, match="too long"):
            collage.render(collection, "Frame", 1, "Custom dimensions", "3", "3", "2 – Stacked",
                           "0.1 inch", collage.FITTING[1], confirmed=True)
    assert InternalEditor(draft, Preferences()).size == editor.size


@pytest.mark.parametrize("packet", [
    b"", b"wrong", PIXELS.pack(1, 0, 0), PIXELS.pack(1, 1, 2) + b"rgba",
    PIXELS.pack(1, 1, 1) + b"rgba", PIXELS.pack(1, 1, 0) + b"extra",
    PIXELS.pack(1, 2, 0) + b"rgba", PIXELS.pack(MAX_PIXELS + 1, 1, 0) + b"rgba",
])
def test_local_reply_requires_exact_dimensions_length_and_container(monkeypatch, packet):
    monkeypatch.setattr(desktop, "run_preview", Mock(return_value=packet))
    with pytest.raises(PreviewError):
        local_pixels(b"synthetic", "image/png")


@pytest.mark.parametrize("script, message", [
    ("import sys; sys.exit(4)", "safely"),
    ("import sys,time; sys.stdin.buffer.read(); time.sleep(30)", "too long"),
])
def test_local_worker_failure_releases_editor_and_next_photo_loads(tmp_path, monkeypatch, script, message):
    path = artwork(tmp_path / "private_name.png")
    started = time.monotonic()
    with monkeypatch.context() as patch:
        patch.setattr(desktop, "_command", lambda: [sys._base_executable, "-I", "-S", "-c", script])
        with pytest.raises(InternalError, match=message) as caught:
            InternalEditor(path, Preferences())
    assert time.monotonic() - started < 9
    assert path.name not in str(caught.value)
    assert InternalEditor(path, Preferences()).size == (120, 60)


def test_rejects_mismatched_format_and_preserves_alpha(tmp_path):
    path = artwork(tmp_path / "a.png")
    with pytest.raises(PreviewError):
        local_pixels(path.read_bytes(), "image/jpeg")
    with pytest.raises(RasterError):
        local_pixels(path.read_bytes(), "application/octet-stream")
    image, container = local_pixels(path.read_bytes(), "image/png")
    with image:
        assert not image.info and container is None and image.format is None
        assert image.getpixel((0, 0)) == (20, 120, 210, 160)
