"""Only a test installation with a locally configured, trusted database runs this step."""
import os
import sqlite3

from iconevolver.services.federal_names import LIMITATION, lookup


def show_local_records(output, link, name):
    path = os.environ.get("ICONEVOLVER_USPTO_PILOT_DB")
    if not path:
        return
    output.insert("end", LIMITATION + "\n", "heading")
    try:
        evidence = lookup(path, name)
    except (sqlite3.Error, ValueError, OSError):
        output.insert("end", "Local index unavailable. Check official records manually.\n", "review")
        return
    for entry in evidence:
        if isinstance(entry, str):
            output.insert("end", entry + "\n", "review")
        else:
            label, url = entry
            link(label + " ↗", url)
