import pytest

from iconevolver.services.visual_treatments import visual_treatments


@pytest.mark.parametrize("name,brief,themes,expected", [
    ("LeapFrame", "Software for making icons", "", "jumping frog"),
    ("NightWatch", "security for software", "", "owl eyes"),
    ("Custom", "security for software", "shelter", "owl eyes"),
    ("Custom", "create images", "growth", "seedling"),
    ("Custom", "organize tasks", "", "hourglass"),
    ("Custom", "search hiking routes", "", "compass needle"),
    ("Unfamiliar", "", "", "arched bridge"),
])
def test_local_directions(name, brief, themes, expected):
    ideas = visual_treatments(name, brief, themes)
    assert len({idea.keywords for idea in ideas}) == 3
    assert ideas[0].keywords == expected
    assert all(idea.meaning and idea.title and 0 < len(idea.keywords) <= 200 for idea in ideas)


def test_confidential_input_is_never_concatenated_into_terms():
    ideas = visual_treatments("SecretProject", "Private123 tools for image editing", "undisclosed")
    assert all("private123" not in idea.keywords and "secretproject" not in idea.keywords
               and "undisclosed" not in idea.keywords for idea in ideas)
    with pytest.raises(ValueError):
        visual_treatments("Example", "x" * 501)
