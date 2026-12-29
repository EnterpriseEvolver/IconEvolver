"""Read-only, explicitly partial exact-name evidence. Never used to clear a name."""
from contextlib import closing
import re
import sqlite3
import unicodedata
from pathlib import Path

# USPTO Trademark Applications Daily XML v2.0, Table 1 and the section 71 addendum.
# https://www.uspto.gov/sites/default/files/products/tmdailyapp-documentation.pdf
REGISTERED = frozenset("624 700 701 702 703 704 705 706 707 708 800".split())
ABANDONED = frozenset("600 601 602 603 604 605 606 607 608 609 614 618".split())
PENDING = frozenset("""
616 630 631 638 640 641 644 645 646 647 648 649 650 651 652 653 654 655 656 657
658 659 660 661 663 665 666 667 668 672 673 680 681 682 686 688 718 719 720
721 722 724 725 730 731 732 733 734 744 745 746 748 752 753 756 757 760 774
803 804 806 807 808 809 810 811 812 813 814 815 816 817 818 819 820 821 822 823 824 825
""".split())
LIMITATION = "Partial USPTO sample · exact wording only. Check current records and similar names at USPTO."


def normalize(word):
    return "".join(c for c in unicodedata.normalize("NFKC", word).casefold() if c.isalnum())


INACTIVE = frozenset("710 711 712 713 714 709 900 626".split())


def category(code, number):
    if code in REGISTERED and re.fullmatch(r"[0-9]{7,8}", number) and number.strip("0"):
        return "Registered"
    if code in ABANDONED and not number.strip("0"):
        return "Abandoned application"
    if code in PENDING and not number.strip("0"):
        return "Pending application"
    if code in INACTIVE:
        return "Cancelled or expired"
    return "Verify status"


def status_label(state, code):
    """Derive the display label only when both the code and reviewed state agree."""
    if ((state == "Abandoned application" and code in ABANDONED)
            or (state == "Cancelled or expired" and code in INACTIVE)):
        label = "DEAD"
    elif ((state == "Registered" and code in REGISTERED)
          or (state == "Pending application" and code in PENDING)):
        label = "LIVE"
    else:
        return f"Verify status · code {code}"
    # USPTO daily XML Table 1. These are status reasons, not transaction dates.
    reason = {
        "602": "No response or late response",
        "606": "No statement of use filed",
    }.get(code)
    detail = f"{state} — {reason}" if reason else state
    return f"{label} · code {code} · {detail}"


def record_url(serial):
    if not re.fullmatch("[0-9]{8}", serial):
        raise ValueError("Invalid USPTO serial")
    return f"https://tsdr.uspto.gov/#caseNumber={serial}&caseSearchType=US_APPLICATION&caseType=DEFAULT&searchType=statusSearch"


def lookup(path, name):
    """No name leaves this machine. Return links only for well-formed federal serials."""
    key = normalize(name)
    if not key or len(key) > 512:
        return ["No searchable text. Review the official records manually."]
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        rows = db.execute("""
            SELECT serial, status, registration, txn FROM marks
            WHERE norm=? AND norm<>'' ORDER BY txn DESC, serial LIMIT 21
        """, (key,)).fetchall()
    lines = []
    for serial, status, number, txn in rows[:20]:
        if not all(isinstance(s, str) for s in (serial, status, number, txn)) or not (
                re.fullmatch("[0-9]{8}", serial) and re.fullmatch("[0-9]{8}", txn)):
            raise ValueError("invalid mark evidence")
        code = status if re.fullmatch("[0-9]{3}", status) else "unknown"
        lines.append((f"{status_label(category(status, number), code)} · serial {serial} · "
                      f"transaction {txn[:4]}-{txn[4:6]}-{txn[6:]}",
                      record_url(serial)))
    if len(rows) > 20:
        lines.append("Additional results omitted. Review USPTO.")
    return lines or ["No exact match in this sample. Federal coverage is incomplete."]
