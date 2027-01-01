"""Synthetic company artwork only. No live services."""
from hashlib import sha256
from io import BytesIO
import gc
import json
import os
from unittest.mock import MagicMock

from PIL import Image
import pytest

from iconevolver.domain.verification import Preferences
from iconevolver.policy.engine import Policy
from iconevolver.services.editing import EditingError, EditingService
from iconevolver.services.internal_image import InternalEditor, InternalError, Options
from iconevolver.services import image_library
from iconevolver.services.raster import RasterError, decode_image


def artwork(path):
    image = Image.new("RGBA", (120, 60), (20, 120, 210, 160))
    if path.suffix.lower() != ".png":
        image = image.convert("RGB")
    exif = Image.Exif()
    exif[270] = "private metadata"
    image.save(path, exif=exif)
    return path


@pytest.mark.parametrize("ext", [".png", ".jpg", ".JPEG"])
def test_local_export_is_private_and_reopenable(ext, tmp_path):
    path = artwork(tmp_path / ("private name" + ext))
    original = path.read_bytes()
    editor = InternalEditor(path, Preferences())
    result = editor.apply("Example Co", "Ticket 42", True, Options(rotation=90, grayscale=True))
    dest = editor.export(tmp_path / "bundle")
    assert path.read_bytes() == original
    assert (dest / "icon.png").read_bytes() == result
    with Image.open(dest / "icon.png") as image:
        assert image.size == (1024, 1024) and not image.getexif()
        assert image.getpixel((0, 512))[3] == 0
        r, g, b, alpha = image.getpixel((512, 512))
        assert r == g == b and alpha == (160 if ext == ".png" else 255)
    with Image.open(dest / "icon.ico") as ico:
        assert {(16, 16), (32, 32), (256, 256)} <= ico.ico.sizes()
    files = json.loads((dest / "SHA256SUMS.json").read_text())
    assert set(files) == {"icon.ico", "icon.png", "INTERNAL_USE.txt", "provenance.json"}
    for name, checksum in files.items():
        data = (dest / name).read_bytes()
        assert sha256(data).hexdigest() == checksum
        assert b"private name" not in data and b"private metadata" not in data
    meta = json.loads((dest / "provenance.json").read_text())
    assert meta["source_sha256"] == sha256(original).hexdigest()
    assert meta["origin"] == "internal_upload" and meta["owner"] == "Example Co"
    assert meta["permission_reference"] == "Ticket 42" and meta["modifications"]["rotation"] == 90
    assert "No public license" in (dest / "INTERNAL_USE.txt").read_text()
    with pytest.raises(ValueError):
        editor.export(dest)
    factory = MagicMock()
    with pytest.raises(EditingError):
        EditingService(MagicMock(), MagicMock(), editor_factory=factory).export_saved(
            dest, Preferences(), tmp_path / "other")
    factory.assert_not_called()


@pytest.mark.parametrize("style", ["Square crop", "Circle", "Rounded square"])
def test_local_crop(tmp_path, style):
    editor = InternalEditor(artwork(tmp_path / "a.png"), Preferences())
    png = editor.apply("Studio", "", True, Options(style))
    with Image.open(BytesIO(png)) as image:
        assert image.getpixel((512, 512))[3] == 160
        assert image.getpixel((0, 0))[3] == (160 if style == "Square crop" else 0)


def test_authorization_and_context(tmp_path):
    path = artwork(tmp_path / "a.png")
    with pytest.raises(InternalError, match="Brand"):
        InternalEditor(path, Preferences("brand"))
    with pytest.raises(InternalError, match="policy"):
        InternalEditor(path, Preferences(), lambda: Policy(""))
    editor = InternalEditor(path, Preferences())
    dest = tmp_path / "result"
    for name, ref, consent in [("", "", True), ("X", "a\nb", True), ("X", "", False), ("X", "", 1)]:
        with pytest.raises(InternalError):
            editor.apply(name, ref, consent, Options())
        with pytest.raises(InternalError):
            editor.export(dest)
    editor.apply("Studio", "", True, Options())
    with pytest.raises(InternalError):
        editor.export(dest, context_valid=MagicMock(side_effect=[True, True, False]))
    assert not dest.exists()
    editor._data = b"replaced"
    with pytest.raises(InternalError):
        editor.export(dest)
    assert not dest.exists()


def test_bad_files(tmp_path):
    path = tmp_path / "sample.svg"
    path.write_bytes(b"<svg/>")
    with pytest.raises(InternalError, match="SVG"):
        InternalEditor(path, Preferences())
    jpg = tmp_path / "sample.jpg"
    for data in (path.read_bytes(), b"", b"x" * 10_000_001, artwork(tmp_path / "a.png").read_bytes()):
        jpg.write_bytes(data)
        with pytest.raises(InternalError):
            InternalEditor(jpg, Preferences())
    png = tmp_path / "animated.png"
    Image.new("RGB", (10, 10)).save(png, save_all=True, append_images=[Image.new("RGB", (10, 10), "red")])
    with pytest.raises(InternalError):
        InternalEditor(png, Preferences())


@pytest.fixture(scope="module")
def desktop():
    # One Tcl interpreter for both dialog lifecycles, like the real desktop session.
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
    yield root
    root.destroy()
    gc.collect()


@pytest.mark.skipif(os.environ.get("ICONEVOLVER_TEST_TK") != "1", reason="Desktop Tk")
def test_import_dialog(tmp_path, monkeypatch, desktop):
    import tkinter as tk
    from test_advisor_ui import finish
    from iconevolver.clients.windows import internal_window as ui
    from iconevolver.clients.windows.app import AdvisorApp
    root = tk.Toplevel(desktop)
    root.report_callback_exception = MagicMock()
    app = AdvisorApp(root)
    try:
        path = artwork(tmp_path / "source.png")
        monkeypatch.setattr(ui.filedialog, "askopenfilename", lambda **kw: str(path))
        dest = tmp_path / "icons"
        monkeypatch.setattr(ui, "choose_destination", lambda parent: dest)
        saved = MagicMock()
        monkeypatch.setattr(ui, "show_saved", saved)
        app.edit_service = MagicMock()
        window = app.import_image()
        finish(app, lambda: not window.busy)
        assert window.editor and window.apply_button.instate(["disabled"])
        window.owner.set("Team")
        window.consent.invoke()
        window.style.set("Circle")
        window.apply_button.invoke()
        finish(app, lambda: not window.busy)
        assert window.save_button.instate(["!disabled"])
        window.reference.set("Approval 123")
        assert window.save_button.instate(["disabled"])
        window.apply_button.invoke()
        finish(app, lambda: not window.busy)
        window.save_button.invoke()
        finish(app, lambda: window.closed)
        saved.assert_called_once_with(root, dest)
        assert (dest / "INTERNAL_USE.txt").is_file()
        assert not app.edit_service.mock_calls
        root.report_callback_exception.assert_not_called()
        app.use.set("Brand identity")
        assert app.import_image() is None
    finally:
        app.close()


@pytest.mark.skipif(os.environ.get("ICONEVOLVER_TEST_TK") != "1", reason="Desktop Tk")
def test_failed_import_shows_dialog(tmp_path, monkeypatch, desktop):
    import tkinter as tk
    from test_advisor_ui import finish
    from iconevolver.clients.windows import internal_window as ui
    from iconevolver.clients.windows.app import AdvisorApp

    root = tk.Toplevel(desktop)
    app = AdvisorApp(root)
    try:
        invalid = tmp_path / "invalid.jpeg"
        invalid.write_bytes(b"invalid")
        error = MagicMock()
        monkeypatch.setattr(ui.messagebox, "showerror", error)
        window = ui.InternalWindow(app, invalid)
        finish(app, lambda: not window.busy)
        assert window.editor is None
        assert window.apply_button.instate(["disabled"])
        error.assert_called_once()
        assert "Image import failed" == error.call_args.args[0]
        window.close()
        # The same session must accept the next valid photo without restarting.
        retry = ui.InternalWindow(app, artwork(tmp_path / "next.png"))
        finish(app, lambda: not retry.busy)
        assert retry.editor.size == (120, 60)
        assert retry.apply_button.instate(["disabled"])
        error.assert_called_once()
        retry.close()
    finally:
        app.close()


def test_oriented_jpeg_and_oversize(tmp_path):
    photo = tmp_path / "photo.jpeg"
    exif = Image.Exif()
    exif[274] = 6
    Image.new("RGB", (120, 60), "blue").save(photo, exif=exif)
    editor = InternalEditor(photo, Preferences())
    assert editor.size == (60, 120)
    with Image.open(BytesIO(editor.apply("Studio", "", True, Options()))) as image:
        assert image.getpixel((0, 512))[3] == 0 and image.getpixel((512, 0))[3] == 255
    Image.new("1", (4001, 4000)).save(tmp_path / "large.png")
    with pytest.raises(InternalError):
        InternalEditor(tmp_path / "large.png", Preferences())


def test_private_mpo_import_uses_only_primary_photo(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "profile"))
    path = tmp_path / "multi_picture.jpeg"
    orientation = Image.Exif()
    orientation[274] = 6
    Image.new("RGB", (120, 60), "red").save(
        path, format="MPO", save_all=True, exif=orientation,
        append_images=[Image.new("RGB", (40, 40), "blue")])
    original = path.read_bytes()
    with Image.open(path) as image:
        assert image.format == "MPO" and image.n_frames == 2
    with pytest.raises(RasterError):
        decode_image(original, "image/jpeg")
    editor = InternalEditor(path, Preferences())
    assert editor.source_container == "MPO" and editor.size == (60, 120)
    with Image.open(BytesIO(editor.apply("Studio", "", True, Options()))) as image:
        r, g, b, a = image.getpixel((512, 512))
        assert r > 240 and g < 20 and b < 20 and a == 255
    folder = editor.export(tmp_path / "result")
    meta = json.loads((folder / "provenance.json").read_text())
    assert meta["source_container"] == "MPO" and meta["source_frame"] == 0
    assert meta["source_sha256"] == sha256(original).hexdigest()
    key = editor.save_draft("Studio", "", Options())
    draft, provenance = image_library.load_for_edit(key)
    assert provenance is None and draft.source == original
    assert InternalEditor(draft, Preferences()).source_container == "MPO"
    assert path.read_bytes() == original
