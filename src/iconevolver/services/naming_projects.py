"""Versioned, local-only naming projects. Opening a project runs no research."""

from dataclasses import asdict, dataclass
from datetime import datetime
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode

from iconevolver.compatibility import profile_root
from iconevolver.domain.intent import bounded_text
from iconevolver.services.name_research import (
    CATEGORIES, DOMAIN_LOOKUPS, OFFICIAL_SEARCH, RDAP, Candidate, Observation, Screening,
)
from iconevolver.services.naming_shortlist import MAX_SHORTLIST, CandidateResearch, Suggestion


MAX_BYTES = 8 * 1024 * 1024


def project_folder():
    return profile_root() / "naming-projects"


@dataclass(frozen=True)
class Check:
    checked_at: str
    result: CandidateResearch

    @property
    def outcome(self):
        if not self.result.screening:
            return "Failed"
        if self.result.error or self.result.counts[1]:
            return "Partial"
        return "Complete"

    @property
    def date(self):
        return datetime.fromisoformat(self.checked_at).astimezone().strftime("%Y-%m-%d")


@dataclass(frozen=True)
class ProjectRow:
    suggestion: Suggestion
    favorite: bool
    checks: tuple[Check, ...] = ()

    @property
    def displayed(self):
        # A failed refresh cannot replace evidence from a prior assessment.
        return next((check for check in reversed(self.checks) if check.result.screening),
                    self.checks[-1] if self.checks else None)


@dataclass(frozen=True)
class NamingProject:
    description: str
    themes: str
    preferences: str
    rows: tuple[ProjectRow, ...]


def evidence_url(source, query, status):
    """Rebuild only the destinations used by the research adapters."""
    if source == "GitHub":
        return "https://github.com/search?" + urlencode({"q": query, "type": "repositories"})
    if source == "SourceForge":
        if status == "Project found" and query.isascii() and query.replace("-", "").isalnum():
            return f"https://sourceforge.net/projects/{query}/"
        return "https://sourceforge.net/directory/?" + urlencode({"q": query})
    if source in {"Marketplace and domains", "USPTO exact wording"}:
        return OFFICIAL_SEARCH
    suffix = query.rsplit(".", 1)[-1]
    if source != f"Domain (.{suffix})" or suffix not in DOMAIN_LOOKUPS:
        raise ValueError("Unknown research source.")
    if status == "Registered" and suffix in RDAP:
        if not query.isascii() or not query.replace("-", "").replace(".", "").isalnum():
            raise ValueError("Invalid domain.")
        return RDAP[suffix] + query
    return DOMAIN_LOOKUPS[suffix]


def _timestamp(value):
    stamp = bounded_text(value, 40)
    parsed = datetime.fromisoformat(stamp)
    if parsed.tzinfo is None:
        raise ValueError("Missing time zone.")
    parsed.astimezone()
    return stamp


def _read_check(data, name):
    item = data["result"]
    candidate = Candidate(item["candidate"]["name"], item["candidate"]["goods"])
    if candidate.name != name or not isinstance(item["observations"], list) or len(item["observations"]) > 15:
        raise ValueError("Invalid candidate evidence.")
    screening = None
    if item["screening"] is not None:
        assessment = item["screening"]
        if assessment["category"] not in CATEGORIES:
            raise ValueError("Unknown assessment.")
        screening = Screening(assessment["category"], bounded_text(assessment["explanation"], 1200))
    observations = []
    for row in item["observations"]:
        source = bounded_text(row["source"], 80)
        query = bounded_text(row["query"], 160)
        status = bounded_text(row["status"], 100)
        url = evidence_url(source, query, status)
        if row["url"] != url:
            raise ValueError("Unexpected evidence destination.")
        detail = row["detail"]
        if source == "USPTO exact wording" and isinstance(detail, str) and len(detail) <= 4096:
            # Federal evidence has one line per serial. Permit only LF between validated lines.
            detail = "\n".join(bounded_text(line, 4096) for line in detail.split("\n"))
        else:
            detail = bounded_text(detail, 4096)
        observations.append(Observation(source, query, status, detail,
                                        url, _timestamp(row["observed_at"])))
    error = bounded_text(item["error"], 300, empty=True)
    if not screening and not error:
        raise ValueError("Missing assessment.")
    return Check(_timestamp(data["checked_at"]), CandidateResearch(candidate, screening, tuple(observations), error))


def _parse(raw):
    try:
        data = json.loads(raw)
        if data["version"] != 1 or not isinstance(data["rows"], list) or len(data["rows"]) > MAX_SHORTLIST:
            raise ValueError
        names = set()
        rows = []
        for row in data["rows"]:
            idea = row["suggestion"]
            name = bounded_text(idea["name"], 120)
            if name.casefold() in names or type(row["favorite"]) is not bool or not isinstance(row["checks"], list):
                raise ValueError
            names.add(name.casefold())
            suggestion = Suggestion(name, bounded_text(idea["basis"], 500), bounded_text(idea["origin"], 100))
            rows.append(ProjectRow(suggestion, row["favorite"], tuple(_read_check(c, name) for c in row["checks"])))
        return NamingProject(bounded_text(data["description"], 500, empty=True),
                             bounded_text(data["themes"], 200, empty=True),
                             bounded_text(data["preferences"], 300, empty=True), tuple(rows))
    except (KeyError, TypeError, ValueError, RecursionError, OSError, OverflowError) as exc:
        raise ValueError("Invalid or unsupported naming project.") from exc


def load_project(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Project exceeds the size limit.")
    return _parse(raw.decode("utf-8"))


def save_project(path, project):
    path = Path(path)
    raw = json.dumps({"version": 1, **asdict(project)}, ensure_ascii=False, indent=2).encode("utf-8")
    if len(raw) > MAX_BYTES:
        raise ValueError("Project exceeds the size limit.")
    _parse(raw)  # Never replace a readable file with a project we cannot reopen.
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temp = Path(stream.name)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        temp.replace(path)
    finally:
        if temp:
            temp.unlink(missing_ok=True)
