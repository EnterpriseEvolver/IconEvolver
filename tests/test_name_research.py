import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from iconevolver.services.name_research import (
    Candidate, domain_search, github_search, research_usage, screen_candidate, sourceforge_search,
)


def reply(status, data):
    return lambda url: (status, data)


def test_candidate_variants():
    assert Candidate("Enterprise Evolver.ai", "Software").variants() == ("enterpriseevolver", "enterprise-evolver")
    assert Candidate("Évolution", "Software").variants() == ()
    with pytest.raises(ValueError):
        Candidate("Name", "")


@pytest.mark.parametrize("category,explanation,proceed", [
    ("suggestive", "Suggests an attribute [1].", True),
    ("generic", "Names the goods [1].", False),
    ("arbitrary", "Unsupported [9].", False),
    ("fanciful", "Missing citation.", False),
    ("descriptive", "Describes the goods [1].", False),
])
def test_guideline_gate(category, explanation, proceed):
    chat = Mock()
    chat.invoke.return_value = SimpleNamespace(content=json.dumps({"category": category, "explanation": explanation}))
    assert screen_candidate(Candidate("Example", "Image editing software"), chat).proceed is proceed
    chat.invoke.assert_called_once()


def test_github_distinguishes_empty_incomplete_and_failure():
    assert github_search("example", reply(200, {"total_count": 0, "items": [], "incomplete_results": False})).status == "No results in query"
    assert github_search("example", reply(200, {"total_count": 0, "items": [], "incomplete_results": True})).status == "Incomplete"
    assert github_search("example", reply(403, None)).status == "Unknown"


def test_exact_sourceforge_project():
    assert sourceforge_search("example", reply(200, {"shortname": "example"})).status == "Project found"
    assert sourceforge_search("example", reply(200, {"shortname": "example", "private": True})).status == "Unknown"
    assert sourceforge_search("example", reply(404, None)).status == "Unknown"


def test_registry_evidence_and_unknown():
    record = {"objectClassName": "domain", "ldhName": "EXAMPLE.COM"}
    assert domain_search("example.com", reply(200, record)).status == "Registered"
    assert domain_search("different.com", reply(200, record)).status == "Unknown"
    assert domain_search("example.ai", reply(404, {"errorCode": 404})).status == "Registry record not found"
    assert domain_search("example.ai", reply(404, None)).status == "Unknown"
    dns = {"Status": 0, "Answer": [{"name": "example.edu.", "type": 2}]}
    assert domain_search("example.edu", reply(200, dns)).status == "DNS delegation found"
    assert domain_search("example.edu", reply(200, {"Status": 3})).status == "Registration unverified"


def test_all_sources_for_both_variants():
    observations = research_usage(Candidate("Example Name", "Software"), reply(503, None))
    assert len(observations) == 14
    assert {r.source for r in observations} == {"GitHub", "SourceForge", *(f"Domain (.{suffix})" for suffix in ("com", "ai", "co", "gov", "edu"))}
    assert all(r.observed_at and r.url.startswith("https://") for r in observations)
