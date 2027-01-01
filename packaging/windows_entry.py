"""Frozen GUI entry point plus an explicit offline bundle smoke check."""

import argparse
from io import BytesIO
import json
from pathlib import Path
import sys

if __name__ == "__main__" and sys.argv[1:] == ["--thumbnail-worker"]:
    from iconevolver.thumbnail_worker import main as run_thumbnail
    sys.exit(run_thumbnail())

from iconevolver.clients.windows.app import main
from iconevolver.policy.engine import DEFAULT_POLICY, Policy
from iconevolver.version import MILESTONE, VERSION


def live_search_test(destination):
    """Explicit opt-in: exercise actual advisor widgets and live metadata only."""
    import time
    import tkinter as tk
    from datetime import datetime, timezone
    from iconevolver.clients.windows.app import AdvisorApp

    root = tk.Tk()
    app = AdvisorApp(root)
    app.query.set("red panda")
    app.limit.set("10")
    app.filter.set("all")
    app.terms_box.current(3)
    started = time.monotonic()
    result = {"version": VERSION, "milestone": MILESTONE, "frozen": bool(getattr(sys, "frozen", False)),
              "tested_at_utc": datetime.now(timezone.utc).isoformat(), "query": app.query.get(),
              "source": app.source.get(), "authentication": "anonymous", "passed": False}
    def finish():
        if app.busy and time.monotonic() - started < 180:
            root.after(100, finish)
            return
        found = app.session.results
        result.update(returned_count=found.returned_count if found else 0,
                      displayed_rows=len(app.tree.get_children()), counts=app.session.counts(),
                      status=app.status.get(), timed_out=app.busy)
        result["passed"] = found is not None and result["displayed_rows"] > 0 and not app.busy
        Path(destination).write_text(json.dumps(result, indent=2), encoding="utf-8")
        app.close()
    app.search_button.invoke()
    root.after(100, finish)
    root.mainloop()
    return 0 if result["passed"] else 1


def self_test(destination):
    import tkinter as tk
    from tkinter import ttk
    from PIL import Image, ImageTk

    result = {"version": VERSION, "milestone": MILESTONE,
              "frozen": bool(getattr(sys, "frozen", False)), "checks": {}}
    root = None
    try:
        result["checks"]["bundled_policy"] = Policy.load().validated() is not None
        from iconevolver.privacy import privacy_text
        result["checks"]["privacy_notice"] = bool(privacy_text())
        from iconevolver.services.naming_shortlist import suggest_names
        result["checks"]["local_wordnet"] = bool(suggest_names("Protect software from threats", "vigilance"))
        result["policy_file"] = DEFAULT_POLICY.name
        # Verify real import resolution inside the frozen process as well as the archive inventory.
        if result["frozen"]:
            from importlib.util import find_spec
            result["checks"]["pillow_math_excluded"] = all(
                find_spec(name) is None for name in ("PIL.ImageMath", "PIL._imagingmath")
            )
        root = tk.Tk()
        root.withdraw()
        ttk.Label(root, text="Offline bundle check").pack()
        buffer = BytesIO()
        Image.new("RGB", (8, 8), "teal").save(buffer, format="PNG")
        with Image.open(BytesIO(buffer.getvalue())) as image:
            photo = ImageTk.PhotoImage(image, master=root)
            result["checks"]["pillow_imagetk"] = photo.width() == 8
        root.update()
        result["checks"]["tk_ttk"] = True
        result["tk_version"] = str(root.tk.call("info", "patchlevel"))
        from google import genai
        from langchain_openai import ChatOpenAI
        from langchain_anthropic import ChatAnthropic
        from langchain_google_genai import ChatGoogleGenerativeAI
        from langchain_core.prompts import ChatPromptTemplate
        from keyring.backends.Windows import WinVaultKeyring
        result["checks"]["provider_imports"] = all(callable(cls) for cls in
            (genai.Client, ChatOpenAI, ChatAnthropic, ChatGoogleGenerativeAI, ChatPromptTemplate, WinVaultKeyring))
        from synthetic_advisor import synthetic_record, synthetic_service
        from iconevolver.clients.windows.app import AdvisorApp
        from iconevolver.credentials.store import CredentialStore
        from iconevolver.services.intent import IntentService
        from tempfile import TemporaryDirectory
        from uuid import uuid4
        import time

        def wait_until(done):
            deadline = time.monotonic() + 30
            while not done():
                if time.monotonic() > deadline:
                    raise TimeoutError("Timed out waiting for advisor")
                root.update()
                time.sleep(0.02)

        buffer = BytesIO()
        Image.new("RGB", (320, 180), "teal").save(buffer, format="PNG")
        store = CredentialStore(backend=object(), environ={})
        app = AdvisorApp(root, synthetic_service(buffer.getvalue(), blocked=True), IntentService(store))
        from iconevolver.journeys import HELP_JOURNEYS, journey_pdf
        result["checks"]["journey_pdfs"] = all(journey_pdf(filename).is_file() for _, filename in HELP_JOURNEYS)
        result["checks"]["brand_icon"] = {image.width() for image in app.window_icons} == {16, 24, 32, 48, 64, 128, 256}
        result["checks"]["default_use"] = (
            app.use.get() == "Commercial / public software" and app.session.preferences.intended_use == "commercial"
        )
        app.reasoning_config = None
        app.image_model = ""
        dialog = app.open_ai_settings()
        panel = dialog.winfo_children()[0]
        entry = next(w for w in panel.winfo_children() if isinstance(w, ttk.Entry) and w.cget("show") == "*")
        sample = uuid4().hex
        entry.insert(0, sample)
        next(w for w in panel.winfo_children() if isinstance(w, ttk.Button) and w["text"] == "Apply settings").invoke()
        result["checks"]["masked_session_entry"] = store.get("google") == sample
        store.clear()
        from iconevolver.clients.windows.internal_window import InternalWindow
        with TemporaryDirectory() as temp:
            path = Path(temp) / "synthetic.png"
            path.write_bytes(buffer.getvalue())
            from iconevolver.services.internal_image import InternalEditor, InternalError
            bad = Path(temp) / "invalid.png"
            bad.write_bytes(b"synthetic invalid photo")
            try:
                InternalEditor(bad, app.session.preferences, app.service.policy_loader)
            except InternalError:
                result["checks"]["local_reject_before_retry"] = True
            else:
                result["checks"]["local_reject_before_retry"] = False
            local = InternalWindow(app, path)
            wait_until(lambda: not local.busy)
            locked = local.apply_button.instate(["disabled"])
            local.owner.set("Example Studio")
            local.consent.invoke()
            local.style.set("Circle")
            local.apply_button.invoke()
            wait_until(lambda: not local.busy)
            folder = local.editor.export(Path(temp) / "internal")
            result["checks"]["internal_image"] = (
                locked and local.save_button.instate(["!disabled"])
                and (folder / "icon.ico").is_file() and (folder / "INTERNAL_USE.txt").is_file()
                and not (folder / "original.png").exists())
            local.close()
        app.query.set("synthetic test")
        result["checks"]["broad_defaults"] = (
            app.source.get() == "All sources" and app.terms.get() == "All licenses" and app.filter.get() == "all")
        app.search_button.invoke()
        wait_until(lambda: not app.busy)
        result["checks"]["synthetic_search"] = len(app.tree.get_children()) == 1
        # Simulate a pasted browser response without accessing the system clipboard.
        def copied_page():
            return ("Django REST framework\nImage List\nGET /v1/images/?page=1&page_size=20&q=synthetic+test\n"
                    "HTTP 200 OK\nContent-Type: application/json\n\n"
                    + json.dumps({"results": [synthetic_record()]}) + "\nBack to top")
        root.clipboard_get = copied_page
        app.import_button.invoke()
        wait_until(lambda: not app.busy)
        result["checks"]["browser_import"] = (
            not app.recovery_url and app.session.results.imported_count == 1
            and app.session.results.duplicates_removed == 1
            and len(app.tree.get_children()) == 1)
        wait_until(lambda: bool(app.viewing_photos))
        result["checks"]["blocked_preview"] = (
            bool(app.preview["image"]) and app.preview_photo is None
            and str(app.edit_button["state"]) == "disabled" and str(app.original_button["state"]) == "disabled"
        )
        app.accept_button.invoke()
        result["checks"]["image_acceptance"] = (
            app.session.counts()["eligible"] == 1 and not app.session.preferences.accepts_credit
        )
        from dataclasses import replace
        from datetime import timedelta
        from iconevolver.domain.verification import utcnow
        before = app.session.results.records[0]
        expiry = (utcnow() - timedelta(minutes=16)).isoformat()
        stale = replace(before, evidence=replace(before.evidence, retrieved_at_utc=expiry))
        app.session.results = replace(app.session.results, records=(stale,))
        app._refresh_decisions()
        paused = bool(app.refresh_queue) and str(app.edit_button["state"]) == "disabled"
        wait_until(lambda: not app.refresh_queue)
        result["checks"]["auto_refresh"] = (
            paused and app.selected() == 0 and bool(app.preview["image"])
            and str(app.edit_button["state"]) == "normal" and not app.refresh_errors
        )
        # Exercise the full-size verified route separately from the viewing-only thumbnail.
        app.preview_button.invoke()
        wait_until(lambda: not app.preview_busy)
        result["checks"]["verified_worker_preview"] = app.preview_photo is not None
        editor = app.open_editor()
        if editor is None or editor.provider.get() != "Local":
            raise RuntimeError("Expected eligible local editor")
        editor.generate_button.invoke()
        wait_until(lambda: not editor.busy)
        with TemporaryDirectory() as temp:
            folder = Path(temp) / "offline"
            editor.export_to(folder, teams="fit")
            wait_until(lambda: not editor.busy)
            with Image.open(folder / "icon.ico") as icon, Image.open(folder / "teams-background.png") as teams:
                result["checks"]["windows_teams_export"] = (256, 256) in icon.ico.sizes() and teams.size == (1920, 1080)
            result["checks"]["notices"] = (folder / "ATTRIBUTION.txt").is_file()
        app.close()
        root = None
    except Exception as exc:
        result["error"] = type(exc).__name__
        if isinstance(exc, ImportError):
            result["missing_module"] = exc.name
    finally:
        if root is not None:
            root.destroy()
    result["passed"] = bool(result["checks"]) and all(result["checks"].values()) and "error" not in result
    Path(destination).write_text(json.dumps(result, indent=2), encoding="utf-8")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", metavar="OUTPUT_JSON", help="offline bundle check; no network or models")
    parser.add_argument("--live-search-test", metavar="OUTPUT_JSON", help="opt-in actual advisor search using free Openverse/Commons metadata")
    args = parser.parse_args()
    if args.self_test:
        sys.exit(self_test(args.self_test))
    if args.live_search_test:
        sys.exit(live_search_test(args.live_search_test))
    main()
