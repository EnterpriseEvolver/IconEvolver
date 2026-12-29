"""Synthetic federal records. No external connections."""
from contextlib import closing
from datetime import date, timedelta
import sqlite3

import pytest

from iconevolver.providers.federal_lookup import evidence
from iconevolver.services.federal_names import category
from iconevolver.services.federal_snapshot import search


def test_lookup(tmp_path):
    file = tmp_path / "snapshot.db"
    day = date.today().strftime("%Y%m%d")
    with closing(sqlite3.connect(file)) as db:
        db.executescript("""
            CREATE TABLE snapshot(day,archives);
            CREATE TABLE records(norm,serial,code,reg,txn,review,PRIMARY KEY(norm,serial)) WITHOUT ROWID;
        """)
        db.execute("INSERT INTO snapshot VALUES(?,1)", (day,))
        for i,(code,num,flag) in enumerate([("602","",0), ("641","",1), ("630","",0),
                                            ("700","1234567",0), ("710","1122334",0)]):
            db.execute("INSERT INTO records VALUES('example',?,?,?,?,?)",(str(12000000+i),code,num,day,flag))
        db.commit()
    result = search(file,"EX-Ample")
    assert [r[3] for r in result["records"]] == ["Registered","Pending application","Verify status",
                                                  "Abandoned application","Cancelled or expired"]
    obs = evidence("Ex-ample", lambda k: search(file,k))
    assert "12000003" in obs.detail and obs.status == "Matches found"
    assert evidence("Blank", lambda k: search(file,k)).status == "No exact wording found"
    assert evidence("Blank", lambda k: search(tmp_path/"missing",k)).status == "Check unavailable"
    result.update(through=(date.today()-timedelta(days=5)).isoformat(), records=[])
    assert evidence("Blank", lambda k: result).status == "Manual review"
    result["records"] = [["malformed","641",day,"Registered"]]
    assert evidence("Example",lambda k:result).status == "Check unavailable"


@pytest.mark.parametrize("code,reg", [("625","1234567"),("641","1234567"),("999",""),("622",""),("700","")])
def test_uncertain_requires_review(code,reg):
    assert category(code,reg) == "Verify status"


def test_approved_public_checks_include_one_federal_result(monkeypatch):
    from iconevolver.services import name_research as names, naming_projects
    from iconevolver.providers import federal_lookup

    calls = []

    def synthetic(key):
        calls.append(key)
        return {"through": date.today().isoformat(), "more": False, "records": []}

    monkeypatch.setattr(federal_lookup, "evidence", lambda name: evidence(name, synthetic))
    for adapter in ("github_search", "sourceforge_search", "domain_search"):
        monkeypatch.setattr(names, adapter, lambda *args: None)
    results = names.research_usage(names.Candidate("Free Bird", "Private description"))
    assert calls == ["freebird"]
    assert results[0].status in names.NO_HITS
    assert naming_projects.evidence_url(results[0].source, results[0].query, results[0].status) == results[0].url
