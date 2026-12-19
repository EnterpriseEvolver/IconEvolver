"""Open the real M4 advisor and record sanitized user-operated AI/search checks.

No model call is automatic. Enter keys only in the local AI settings dialog,
then explicitly Interpret with AI and Search & verify. Never paste keys in chat.
"""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import tkinter as tk

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from iconevolver.clients.windows.app import AdvisorApp


def fresh_matching_search(intent, found, accepted_at):
    """Do not certify pre-existing same-query results as a new AI/search check."""
    if found is None or accepted_at is None or found.query != intent.intent.search_terms:
        return False
    try:
        retrieved = datetime.fromisoformat(found.retrieved_at_utc)
        return retrieved.tzinfo is not None and accepted_at.tzinfo is not None and retrieved >= accepted_at
    except (ValueError, TypeError):
        return False


def main(output, setup_guide=False):
    root = tk.Tk()
    app = AdvisorApp(root)
    if setup_guide:
        root.title("IconEvolver M4 - Guided setup")
        root.after(100, app.open_ai_settings)
    previous = None
    def poll():
        nonlocal previous
        if app.closed:
            return
        result = app.intent_result
        if result is not None:
            found = app.session.results
            search_matches = fresh_matching_search(result, found, app.intent_accepted_at)
            displayed_rows = len(app.tree.get_children())
            counts = app.session.counts()
            state = (id(result), id(found), search_matches, displayed_rows, tuple(counts.items()))
            if state != previous:
                summary = {"tested_at_utc": datetime.now(timezone.utc).isoformat(),
                           "provider": result.provider, "requested_model": result.requested_model,
                           "reported_model": result.reported_model,
                           "intent_accepted_at_utc": app.intent_accepted_at.isoformat() if app.intent_accepted_at else None,
                           "ai_intent_validated": True, "matching_search_completed": search_matches,
                           "returned_count": found.returned_count if search_matches else None,
                           "displayed_rows": displayed_rows if search_matches else None,
                           "counts": counts if search_matches else None}
                output.write_text(json.dumps(summary, indent=2), encoding="utf-8")
                previous = state
        root.after(250, poll)
    root.after(250, poll)
    root.mainloop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs" / "m4-live-check.json")
    parser.add_argument("--setup-guide", action="store_true", help="open the provider onboarding guide at startup")
    args = parser.parse_args()
    main(args.output, args.setup_guide)
