"""Genuine M5 UI/export acceptance with explicitly synthetic assets/providers.

No network or AI request is possible through the injected demo services. This
is test evidence, not a claim that a Google image was generated. No real keys.
"""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
import time
import tkinter as tk
from tkinter import ttk
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from synthetic_advisor import synthetic_service
from PIL import Image, ImageDraw
from iconevolver.clients.windows.app import AdvisorApp
from iconevolver.credentials.store import CredentialStore
from iconevolver.domain.editing import ImageResult
from iconevolver.domain.verification import utcnow
from iconevolver.services.editing import EditingService
from iconevolver.services.intent import IntentError, IntentService


def main(output, close=False):
    original_buffer, result_buffer = BytesIO(), BytesIO()
    Image.new("RGBA", (320, 180), (30, 110, 170, 255)).save(original_buffer, format="PNG")
    edited = Image.new("RGBA", (320, 180), (30, 110, 170, 255))
    ImageDraw.Draw(edited).ellipse((110, 40, 210, 140), fill=(255, 180, 30, 255))
    edited.save(result_buffer, format="PNG")
    original, result_bytes = original_buffer.getvalue(), result_buffer.getvalue()
    app_service = synthetic_service(original)
    calls = []
    class SyntheticEditor:
        def edit(self, data, prompt):
            assert data == original
            calls.append(1)
            return ImageResult(result_bytes, "image/png", "google", "synthetic-offline-image",
                               "OFFLINE-SYNTHETIC-NO-MODEL", "synthetic-only")
    credentials = CredentialStore(environ={})
    credentials.set("google", "synthetic-offline-key-not-valid")
    intent = IntentService(credentials)
    def no_ai(*args):
        raise IntentError("This is an offline synthetic demo; real AI interpretation is unavailable.")
    intent.parse = no_ai
    editing = EditingService(app_service.verifier, app_service.media_fetch, credentials, editor_factory=lambda *args: SyntheticEditor())
    root = tk.Tk()
    app = AdvisorApp(root, app_service, intent, editing)
    root.title("IconEvolver M5 - OFFLINE SYNTHETIC TEST (no AI calls)")
    app.image_model = "synthetic-offline-image"
    app.query.set("SYNTHETIC OFFLINE FIXTURE")
    app.filter.set("all")
    app.terms_box.current(3)
    target = ROOT / "exports" / ("M5-offline-synthetic-" + uuid4().hex[:10])
    target.parent.mkdir(exist_ok=True)
    started, stage = time.monotonic(), ["search"]
    app.search()
    def poll():
        if app.closed:
            return
        if time.monotonic() - started > 30:
            raise RuntimeError("Offline synthetic UI acceptance timed out")
        if stage[0] == "search" and not app.busy:
            editor = app.open_editor()
            editor.window.title("IconEvolver M5 - OFFLINE SYNTHETIC EDIT/EXPORT")
            ttk.Label(editor.window, text="OFFLINE SYNTHETIC TEST - no model or network request", font=("Segoe UI", 11, "bold")).pack()
            editor.provider.set("Google")
            editor.prompt.set("SYNTHETIC TEST: add the prebuilt orange circle; no actual AI request")
            editor.generate()
            stage[0] = "edit"
        elif stage[0] == "edit" and not app.editor_window.busy:
            assert app.editor_window.result is not None
            app.editor_window.export_to(target)
            stage[0] = "export"
        elif stage[0] == "export" and not app.editor_window.busy:
            assert target.is_dir()
            hashes = json.loads((target / "SHA256SUMS.json").read_text())
            assert all(sha256((target / name).read_bytes()).hexdigest() == digest for name, digest in hashes.items())
            with Image.open(target / "icon.png") as image:
                assert image.size == (1024, 1024)
            with Image.open(target / "icon.ico") as image:
                sizes = sorted([list(size) for size in image.ico.sizes()])
            report = {"tested_at_utc": utcnow().isoformat(), "synthetic_fixture_only": True,
                "live_ai_requests": 0, "network_requests": 0, "mock_editor_calls": len(calls),
                "exact_original_bytes_verified": True, "side_by_side_images_displayed": len(app.editor_window.photos) == 2,
                "export_complete": True, "export_folder": str(target.relative_to(ROOT)).replace("\\", "/"),
                "png_dimensions": [1024, 1024], "ico_sizes": sizes,
                "verified_bundle_hashes": len(hashes), "passed": True}
            output.write_text(json.dumps(report, indent=2), encoding="utf-8")
            app.editor_window.message.set("OFFLINE SYNTHETIC acceptance passed. Export: " + str(target))
            if close:
                app.close()
            return
        root.after(80, poll)
    root.after(80, poll)
    root.mainloop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs" / "m5-offline-acceptance.json")
    parser.add_argument("--close", action="store_true")
    args = parser.parse_args()
    main(args.output, args.close)
