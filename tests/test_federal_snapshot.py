"""Synthetic federal records. No external connections."""
from contextlib import closing
from datetime import date, timedelta
import sqlite3

import pytest

from iconevolver.providers.federal_lookup import evidence
from iconevolver.services.federal_names import category
from iconevolver.services.federal_snapshot import search


def test_status_labels_follow_individual_records():
    day = date.today()
    txn = day.strftime("%Y%m%d")
    result = evidence("Synthetic", lambda _: {
        "through": day.isoformat(), "more": False,
        "records": [
            ["10000001", "602", txn, "Abandoned application"],
            ["10000002", "606", txn, "Abandoned application"],
            ["10000003", "710", txn, "Cancelled or expired"],
            ["10000004", "700", txn, "Registered"],
            ["10000005", "630", txn, "Pending application"],
            ["10000006", "602", txn, "Verify status"],
            ["10000007", "999", txn, "Registered"],
        ],
    })
    assert result.status == "LIVE wording match"
    assert "ignores spaces" in result.detail
    rows = result.detail.splitlines()[1:]
    assert [line.split(" · ")[0] for line in rows] == [
        "DEAD", "DEAD", "DEAD", "LIVE", "LIVE", "Verify status", "Verify status"]
    assert "code 602" in rows[0] and "late response" in rows[0]
    assert "code 606" in rows[1] and "statement of use" in rows[1]
    assert all(f"serial {10000001+i}" in row and day.isoformat() in row
               for i, row in enumerate(rows))


@pytest.mark.parametrize("additional,expected,counts", [
    ([], "DEAD records only", (0, 0)),
    ([("700", "Registered")], "LIVE wording match", (1, 0)),
    ([("630", "Pending application")], "LIVE wording match", (1, 0)),
    ([("641", "Verify status")], "Records need review", (0, 1)),
])
def test_review_checks_federal_without_marketplace(additional, expected, counts):
    from unittest.mock import Mock
    from iconevolver.services.name_research import Candidate, Screening
    from iconevolver.services.naming_shortlist import check_candidate

    day = date.today()
    records = [("602", "Abandoned application"), ("606", "Abandoned application")] + additional
    data = {"through": day.isoformat(), "more": False, "records": [
        [str(10000001+i), code, day.strftime("%Y%m%d"), state]
        for i, (code, state) in enumerate(records)]}
    federal = Mock(side_effect=lambda name: evidence(name, lambda _: data))
    market = Mock()
    result = check_candidate(Candidate("Example", "Synthetic software"), None,
                             lambda *_: Screening("review", "Review [1]."), market, federal)
    market.assert_not_called()
    federal.assert_called_once_with("Example")
    assert result.observations[0].status == expected
    assert result.counts == counts
    assert not result.screening.proceed
    data["through"] = (day - timedelta(days=7)).isoformat()
    for row in data["records"]:
        row[2] = data["through"].replace("-", "")
    if not additional:
        assert evidence("Example", lambda _: data).status == "Records need review"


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
    assert "12000003" in obs.detail and obs.status == "LIVE wording match"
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
