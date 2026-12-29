"""Synthetic naming projects, no provider or public-source traffic."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from iconevolver.services import naming_projects as projects
from iconevolver.services.name_research import Candidate, Observation, Screening
from iconevolver.services.naming_shortlist import CandidateResearch, Suggestion
from iconevolver.services.naming_projects import Check, NamingProject, ProjectRow, load_project, save_project


def example_project():
    candidate = Candidate("BlueGate", "Synthetic study tool")
    stamp = "2026-12-22T13:45:00+00:00"
    observation = Observation("GitHub", "bluegate in:name", "Matches found", "Synthetic result",
                              projects.evidence_url("GitHub", "bluegate in:name", "Matches found"), stamp)
    good = Check(stamp, CandidateResearch(candidate, Screening("suggestive", "Example [1]"), (observation,)))
    partial = Check(stamp, replace(good.result, observations=(replace(observation, status="Unknown"),)))
    failed = Check(stamp, CandidateResearch(candidate, None, error="AI assessment unavailable."))
    return NamingProject(candidate.goods, "Study", "Short and fun", (
        ProjectRow(Suggestion(candidate.name, "Test compound"), True, (good, partial, failed)),
        ProjectRow(Suggestion("Free idea", "Entered by you", "Your name"), False),
    ))


def test_federal_multiline_shortlist_evidence_survives_reopen(tmp_path):
    project = example_project()
    row = project.rows[0]
    check = row.checks[0]
    source = "USPTO exact wording"
    status = "DEAD records only"
    item = Observation(source, row.suggestion.name, status,
                       "Synthetic date line\nDEAD · code 602 · serial 10000001",
                       projects.evidence_url(source, row.suggestion.name, status), check.checked_at)
    check = replace(check, result=replace(check.result, observations=(item,)))
    project = replace(project, rows=(replace(row, checks=(check,)),))
    path = tmp_path / "federal.json"
    save_project(path, project)
    restored = load_project(path).rows[0].checks[0].result
    assert restored.observations == (item,)
    assert restored.counts == (0, 0)


def test_local_project_roundtrip_and_failed_refresh(tmp_path):
    project = example_project()
    path = tmp_path / "private" / "study.json"
    save_project(path, project)
    saved = load_project(path)
    assert saved == project
    first, other = saved.rows
    assert [c.outcome for c in first.checks] == ["Complete", "Partial", "Failed"]
    assert first.displayed == first.checks[1]
    assert other.displayed is None
    assert first.displayed.result.counts == (0, 1)
    assert set(json.loads(path.read_text(encoding="utf8"))) == {"version", "description", "themes", "preferences", "rows"}


def test_bad_projects_and_interrupted_save_preserve_last_copy(tmp_path, monkeypatch):
    path = tmp_path / "names.json"
    project = example_project()
    save_project(path, project)
    for bad in (replace(project, rows=project.rows * 2), replace(project, themes="x" * 201)):
        with pytest.raises(ValueError):
            save_project(path, bad)
    def deny(*args):
        raise PermissionError
    monkeypatch.setattr(Path, "replace", deny)
    with pytest.raises(OSError):
        save_project(path, replace(project, description="edited"))
    assert list(tmp_path.iterdir()) == [path]
    assert load_project(path) == project


@pytest.mark.parametrize("field", ["url", "name", "time", "version", "favorite"])
def test_untrusted_file_rejected(tmp_path, field):
    path = tmp_path / "project.json"
    save_project(path, example_project())
    data = json.loads(path.read_text(encoding="utf8"))
    row = data["rows"][0]
    check = row["checks"][0]
    if field == "url":
        check["result"]["observations"][0]["url"] = "file:///local/example"
    elif field == "name":
        check["result"]["candidate"]["name"] = "OtherName"
    elif field == "time":
        check["checked_at"] = "yesterday"
    elif field == "version":
        data["version"] = 99
    else:
        row["favorite"] = "false"
    path.write_text(json.dumps(data), encoding="utf8")
    with pytest.raises(ValueError):
        load_project(path)
