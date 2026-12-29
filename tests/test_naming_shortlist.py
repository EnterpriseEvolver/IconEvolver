import json
import pytest
from types import SimpleNamespace
from unittest.mock import Mock

from iconevolver.services.name_research import Candidate, Observation, Screening
from iconevolver.services.naming_shortlist import CandidateResearch, check_candidate, refine_names, suggest_names


def test_real_wordnet_is_available_and_generates_distinct_batches():
    first = suggest_names("Software for threat modeling and protecting applications", "vigilance, foresight, shelter")
    assert len(first) == 18
    assert any(item.name == "Vigilance" for item in first)
    assert any("synonym" in item.basis or "related concept" in item.basis for item in first)
    second = suggest_names("Software for threat modeling and protecting applications", "vigilance, foresight, shelter", [item.name for item in first])
    assert second and not {item.name.casefold() for item in first} & {item.name.casefold() for item in second}
    assert suggest_names("a tool for our users", "") == []


def test_refinement_removes_repeated_and_cliched_names():
    chat = Mock()
    chat.invoke.return_value = SimpleNamespace(content=json.dumps([
        {"name": "OldName", "basis": "duplicate"}, {"name": "ShieldNexus", "basis": "cliché"},
        {"name": "Watchpost", "basis": "Vigilance"}, {"name": "Watchpost", "basis": "duplicate"},
    ]))
    results = refine_names("Threat modeling tools", "guard", ["OldName"], "Short names", chat)
    assert [item.name for item in results] == ["Watchpost"]
    assert results[0].origin == "AI refinement"
    chat.invoke.assert_called_once()


def test_naming_json_wrappers_and_truncated_responses():
    chat = Mock()
    entry = {"name": "MeritPlay", "basis": "Play earned through effort"}
    chat.invoke.return_value = SimpleNamespace(content="\ufeff" + json.dumps({"suggestions": [entry]}))
    assert [item.name for item in refine_names("Earn screen time", "", [], "", chat)] == ["MeritPlay"]
    for invalid in ('[{"name":"MeritPlay","basis":"Earned', '{"suggestions":[],"extra":true}',
                    json.dumps([entry] * 13), json.dumps([dict(entry, extra="unexpected")])):
        chat.invoke.return_value = SimpleNamespace(content=invalid)
        with pytest.raises(ValueError):
            refine_names("Earn screen time", "", [], "", chat)
    assert chat.invoke.call_count == 5


def test_batch_reuses_screening_gate_and_ranks_evidence():
    candidate = Candidate("Watchpost", "Threat modeling tools")
    screen = Mock(return_value=Screening("generic", "Generic [1]"))
    lookup = Mock()
    blocked = check_candidate(candidate, Mock(), screen, lookup)
    lookup.assert_not_called()
    assert blocked.rank_key[0] == 1
    screen.return_value = Screening("suggestive", "Suggestive [1]")
    match = Observation("GitHub", "watchpost", "Matches found", "A match", "https://github.com/", "2026-12-22")
    unknown = Observation("SourceForge", "watchpost", "Unknown", "Failed", "https://sourceforge.net/", "2026-12-22")
    no_hit = Observation("Domain (.com)", "watchpost.com", "Registry record not found", "404", "https://lookup.icann.org/", "2026-12-22")
    lookup.return_value = [match, unknown, no_hit]
    checked = check_candidate(candidate, Mock(), screen, lookup)
    assert checked.counts == (1, 1)
    better = CandidateResearch(candidate, screen.return_value, (no_hit, unknown))
    assert better.rank_key < checked.rank_key < blocked.rank_key
    lookup.side_effect = RuntimeError
    failed = check_candidate(candidate, Mock(), screen, lookup)
    assert failed.error and failed.rank_key[0] == 1
