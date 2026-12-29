"""Display hosted evidence and optional local pilot records."""
import re
import os
import sqlite3

from iconevolver.services.federal_names import LIMITATION, lookup, record_url


def show_evidence(output, link, observation, *, at="end"):
    """Apply record-level colors without treating a dead record as a clear name."""
    from iconevolver.services.name_research import MATCHES, NO_HITS

    federal = observation.source == "USPTO exact wording"
    tag = "pass" if observation.status in NO_HITS else "review"
    if observation.status in MATCHES:
        tag = "match"
    if federal:
        output.tag_configure("dead", foreground="#4b5563")
        if observation.status == "DEAD records only":
            tag = "dead"
        elif observation.status == "Matches found":
            # Old saved results predate the live/dead distinction.
            tag = "review"
    output.insert(at, f"{observation.source} · {observation.query} — {observation.status}\n", tag)
    for line in observation.detail.splitlines():
        style = ""
        if federal:
            if line.startswith("LIVE · "):
                style = "match"
            elif line.startswith("DEAD · "):
                style = "dead"
            elif line.startswith("Verify status") or "overdue" in line:
                style = "review"
            serial = re.search(r" · serial ([0-9]{8})(?= · |$)", line)
            if serial:
                output.insert(at, line[:serial.start(1)], style)
                link(serial[1] + " ↗", record_url(serial[1]), at=at, suffix="")
                line = line[serial.end(1):]
        output.insert(at, line + "\n", style)
    output.insert(at, f"Checked {observation.observed_at}\n")
    if federal:
        link("Search other spellings at USPTO ↗", observation.url, at=at)
    else:
        link("Open source evidence ↗", observation.url)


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
