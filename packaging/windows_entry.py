"""Frozen GUI entry point plus an explicit offline bundle smoke check."""

import argparse
from io import BytesIO
import json
from pathlib import Path
import sys

from iconpress.clients.windows.app import main
from iconpress.policy.engine import DEFAULT_POLICY, Policy
from iconpress.version import MILESTONE, VERSION


def live_search_test(destination):
    """Explicit opt-in: exercise actual advisor widgets and live metadata only."""
    import time
    import tkinter as tk
    from datetime import datetime, timezone
    from iconpress.clients.windows.app import AdvisorApp

    root = tk.Tk()
    app = AdvisorApp(root)
    app.query.set("Red Panda at Singalila National Park")
    app.limit.set("10")
    app.filter.set("All results")
    app.credit.set(True)
    app.share.set(True)
    started = time.monotonic()
    result = {"version": VERSION, "milestone": MILESTONE, "frozen": bool(getattr(sys, "frozen", False)),
              "tested_at_utc": datetime.now(timezone.utc).isoformat(), "query": app.query.get(),
              "authentication": "anonymous", "passed": False}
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
    app.search()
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
        result["policy_path"] = str(DEFAULT_POLICY)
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
    except Exception as exc:
        result["error"] = type(exc).__name__ + ": " + str(exc)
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
