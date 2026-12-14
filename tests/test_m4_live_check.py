"""Acceptance recorder must distinguish new searches from retained cached UI data."""

from datetime import datetime, timezone
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location("m4_live_check", Path(__file__).resolve().parents[1] / "tools" / "m4_live_check.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


@pytest.mark.parametrize("query,retrieved,expected", [
    ("red panda", "2026-12-13T10:00:00+00:00", False),
    ("red panda", "2026-12-13T12:01:00+00:00", True),
    ("cat", "2026-12-13T12:01:00+00:00", False),
    ("red panda", "2026-12-13T12:01:00", False),
])
def test_only_fresh_matching_query_completes_live_check(query, retrieved, expected):
    intent = SimpleNamespace(intent=SimpleNamespace(search_terms="red panda"))
    found = SimpleNamespace(query=query, retrieved_at_utc=retrieved)
    accepted = datetime(2026, 12, 13, 12, tzinfo=timezone.utc)
    assert module.fresh_matching_search(intent, found, accepted) is expected
    assert module.fresh_matching_search(intent, found, None) is False
    assert module.fresh_matching_search(intent, None, accepted) is False
