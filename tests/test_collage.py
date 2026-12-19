"""Ordered local lists and print composition with synthetic artwork."""

from io import BytesIO
import json
import os

from PIL import Image
import pytest

from iconevolver.services import collage, image_library as library
from iconevolver.services.export import digest


@pytest.fixture
def images(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    keys = []
    for name, color in (("Red", "red"), ("Green", "green"), ("Blue", "blue"), ("Yellow", "yellow")):
        with Image.new("RGB", (80, 40), color) as image:
            data = BytesIO()
            image.save(data, format="PNG")
        raw = data.getvalue()
        provenance = json.dumps({"sha256": digest(raw), "source": {"kind": "text-only"}}) if name == "Blue" else None
        keys.append(library.save(library.Draft(name + ".png", raw, "{}"), raw, provenance=provenance))
    return keys


def test_list_order_and_cascades(images):
    first, second, third, _ = images
    key = library.create_list("Holiday prints")
    with pytest.raises(library.LibraryError, match="already exists"):
        library.create_list("holiday prints")
    library.add_to_list(key, [first, second, third, first])
    rows = library.list_items(key)
    assert [row[1] for row in rows] == [first, second, third, first]
    library.move_list_item(key, rows[-1][0], -1)
    library.move_list_item(key, rows[0][0], -1)
    assert [row[1] for row in library.list_items(key)] == [first, second, first, third]
    library.rename_list(key, "Cards")
    assert library.image_lists() == [(key, "Cards")]
    with pytest.raises(library.LibraryError):
        library.add_to_list(key, [second, 100000])
    assert [row[1] for row in library.list_items(key)] == [first, second, first, third]
    library.remove_from_list(key, rows[0][0])
    assert library.load(first).key == first
    other = library.create_list("Frame")
    library.add_to_list(other, [first, third])
    library.remove(first)
    assert [row[1] for row in library.list_items(key)] == [second, third]
    assert [row[1] for row in library.list_items(other)] == [third]
    library.remove_list(other)
    assert library.load_for_edit(third)[0].key == third
    assert library.image_lists() == [(key, "Cards")]


def test_layouts_and_print_sizes():
    assert collage.print_size("3", "5") == (900, 1500)
    assert collage.print_size("16", "20") == (4800, 6000)
    for width, height in (("NaN", "5"), ("0", "5"), ("20", "24"), ("1e99999", "5")):
        with pytest.raises(collage.CollageError):
            collage.print_size(width, height)
    for pattern in collage.PATTERNS.values():
        boxes = collage.rectangles((1801, 1201), pattern, 0)
        area = 0
        for index, (x0, y0, x1, y1) in enumerate(boxes):
            assert 0 <= x0 < x1 <= 1801 and 0 <= y0 < y1 <= 1201
            area += (x1 - x0) * (y1 - y0)
            for a, b, c, d in boxes[index + 1:]:
                assert x1 <= a or c <= x0 or y1 <= b or d <= y0
        assert area == 1801 * 1201


def test_collage_export_uses_list_order_and_keeps_provenance(images, tmp_path):
    key = library.create_list("Cards")
    library.add_to_list(key, images)
    blue, _ = library.load_for_edit(images[2])
    with library.brand_export(digest(blue.source)):
        pass
    args = (key, "Cards", 2, "Photo / frame 3 × 5", "5", "3", "2 – Side by side", "None", collage.FITTING[0])
    with pytest.raises(collage.CollageError, match="permission"):
        collage.render(*args, confirmed=False)
    result = collage.render(*args, confirmed=True)
    with Image.open(BytesIO(result.png)) as png:
        assert png.size == (1500, 900)
        assert png.getpixel((200, 200)) == (0, 128, 0)
        assert png.getpixel((1100, 200)) == (0, 0, 255)
        assert png.info["dpi"] == pytest.approx((300, 300), abs=0.01)
    with Image.open(BytesIO(result.jpeg)) as jpg:
        assert jpg.size == (1500, 900) and jpg.info["dpi"] == (300, 300)
    assert result.upscaled == 2
    assert [entry["library_id"] for entry in result.receipt["sources"]] == images[1:3]
    assert result.receipt["sources"][1]["saved_provenance"]["source"] == {"kind": "text-only"}
    assert result.receipt["sources"][1]["brand_asset"]
    folder = tmp_path / "print"
    with pytest.raises(collage.CollageError):
        collage.export(result, folder, confirmed=False)
    assert not folder.exists()
    collage.export(result, folder, confirmed=True)
    sums = json.loads((folder / "SHA256SUMS.json").read_text())
    assert all(digest((folder / name).read_bytes()) == expected for name, expected in sums.items())
    assert (folder / "collage.png").read_bytes() == result.png
    with pytest.raises(ValueError, match="new export folder"):
        collage.export(result, folder, confirmed=True)


def test_fit_preserves_full_image_and_missing_sequence_fails(images):
    key = library.create_list("Frame")
    library.add_to_list(key, images[:2])
    result = collage.render(key, "Frame", 1, "Custom dimensions", "3", "3", "2 – Stacked", "0.1 inch",
                            collage.FITTING[1], confirmed=True)
    with Image.open(BytesIO(result.png)) as png:
        assert png.getpixel((0, 0)) == (255, 255, 255)
        assert png.getpixel((450, 225)) == (255, 0, 0)
        assert png.getpixel((450, 675)) == (0, 128, 0)
    library.remove(images[1])
    with pytest.raises(collage.CollageError, match="starting image"):
        collage.render(key, "Frame", 1, "Custom dimensions", "3", "3", "2 – Stacked", "None",
                       collage.FITTING[0], confirmed=True)


@pytest.mark.skipif(os.environ.get("ICONEVOLVER_TEST_TK") != "1", reason="Desktop Tk")
def test_collage_from_my_images(images, monkeypatch, tmp_path):
    import tkinter as tk
    from test_advisor_ui import finish
    from iconevolver.clients.windows.app import AdvisorApp
    from iconevolver.clients.windows import collage_window, image_lists

    root = tk.Tk()
    app = AdvisorApp(root)
    try:
        browser = app.open_library()
        monkeypatch.setattr(image_lists.simpledialog, "askstring", lambda *args, **kwargs: "Cards")
        browser.lists.new_button.invoke()
        browser.tree.selection_set(str(images[0]), str(images[1]), str(images[2]))
        root.update()
        assert browser.edit_button.instate(["disabled"])
        browser.lists.add_button.invoke()
        assert len(browser.lists.rows) == 3
        browser.lists.up_button.invoke()
        assert [row[1] for row in browser.lists.rows] == [images[2], images[0], images[1]]
        window = browser.lists.collage()
        assert window.preview_button.instate(["disabled"])
        window.target.set("Postcard 4 × 6 front")
        window.pattern.set("3 – Featured left")
        window.confirmed.set(True)
        window.preview_button.invoke()
        finish(app, lambda: not window.busy)
        assert window.result is not None, window.message.get()
        assert window.result.receipt["pixel_size"] == [1800, 1200]
        destination = tmp_path / "collage"
        monkeypatch.setattr(collage_window, "choose_destination", lambda _: destination)
        window.export_button.invoke()
        finish(app, lambda: not window.busy)
        assert (destination / "collage.jpg").exists(), window.message.get()
        window.swap()
        assert window.export_button.instate(["disabled"])
        window.close()
        browser.close()
    finally:
        app.close()
