"""Only the normalized word mark goes to the fixed IconEvolver endpoint."""
from datetime import date, timedelta
import json
import re

from iconevolver.discovery.network import PinnedHTTPS, public_address, USER_AGENT
from iconevolver.services.federal_names import normalize, status_label
from iconevolver.services.federal_snapshot import LIMIT, PRIORITY
from iconevolver.services.trademark_retrieval import HOST

EXACT = "/api/trademark/v1/exact"


def request(key):
    conn = PinnedHTTPS(HOST, public_address(HOST), 6)
    try:
        conn.request("POST", EXACT, body=json.dumps(key).encode("ascii"),
                     headers={"Content-Type": "application/json", "User-Agent": USER_AGENT,
                              "Accept-Encoding": "identity"})
        response = conn.getresponse()
        if response.status != 200 or response.getheader("Content-Type", "").split(";")[0] != "application/json":
            raise ValueError("Federal check unavailable")
        raw = response.read(8193)
        if len(raw) > 8192:
            raise ValueError("Oversized response")
        return json.loads(raw)
    finally:
        conn.close()


def evidence(name, transport=request):
    from iconevolver.services.name_research import _observation, OFFICIAL_SEARCH

    def result(status, detail):
        return _observation("USPTO exact wording", name, status, detail, OFFICIAL_SEARCH)

    key = normalize(name)
    if not key or len(key) > 512:
        return result("Manual review", "Search the original mark at USPTO.")
    try:
        data = transport(key)
        day = date.fromisoformat(data["through"])
        rows = data["records"]
        if (day > date.today() + timedelta(days=1) or type(data["more"]) is not bool
                or not isinstance(rows, list) or len(rows) > LIMIT or data["more"] and len(rows) != LIMIT):
            raise ValueError
        stale = (date.today() - day).days > 3
        lines = [f"USPTO files through {day.isoformat()} · Matching ignores spaces, punctuation and case. Check similar marks separately."]
        if stale:
            lines.append("Updates overdue. Recheck current USPTO records.")
        labels = set()
        for serial, code, txn, state in rows:
            if (not re.fullmatch("[0-9]{8}", serial) or not re.fullmatch("[0-9]{3}", code)
                    or not re.fullmatch("[0-9]{8}", txn) or date.fromisoformat(txn) > day or state not in PRIORITY):
                raise ValueError
            label = status_label(state, code)
            labels.add(label.partition(" · ")[0])
            lines.append(f"{label} · serial {serial} · transaction {date.fromisoformat(txn)}")
        if data["more"]:
            lines.append("More records exist. Search USPTO for all results.")
        if rows:
            if "LIVE" in labels:
                status = "LIVE wording match"
            elif labels == {"DEAD"} and not stale and not data["more"]:
                status = "DEAD records only"
                lines.append("Earlier use may still matter. Check current USPTO records.")
            else:
                status = "Records need review"
            return result(status, "\n".join(lines))
        return result("Manual review" if stale else "No exact wording found", "\n".join(lines))
    except Exception:
        return result("Check unavailable", "Check official USPTO records manually. No conclusion about availability.")
