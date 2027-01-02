"""BUILD-01 solo controls. Only disposable, per-test identities and fictional scopes."""

from argparse import Namespace
from datetime import datetime, timedelta, timezone
import json
import subprocess
from unittest.mock import Mock

import pytest

from tools import security_gate as gate
from tools import solo_review as solo


def example():
    return {"dependencies": [
        {"name": "pillow", "version": solo.VERSION, "vulns": [
            {"id": solo.FINDING, "aliases": [solo.ALIAS], "fix_versions": [], "description": "Synthetic advisory"}]},
        {"name": "pyinstaller", "version": "6.0", "vulns": []},
    ]}


def receipt(mode="source"):
    commands = dict.fromkeys(("lock secrets bandit shell powershell tests source-inventory source-advisories "
                              "python-extract python-analyze javascript-extract javascript-analyze").split(), 0)
    commands["pip-audit"] = 1
    record = dict(commit="a"*40, tree="b"*40, mode=mode, tools={"kit": 1}, commands=commands)
    if mode == "release":
        record.update(zip="0"*64, exe="1"*64, msix="2"*64, sbom="3"*64, pillow_arithmetic_modules='absent')
        commands.update(dict.fromkeys(("authenticode smoke runtime desktop-inventory desktop-advisories "
                                      "cyclonedx-advisories cargo-advisories").split(), 0))
    for feed in (("source",) if mode == "source" else ("source", "desktop", "cyclonedx", "cargo")):
        record[feed + "_feed"] = "2026-11-01T00:00:00Z"
    return record


def binding(mode="source", report=None):
    return solo.scope(receipt(mode), report or example(), "5"*64, "6"*64)


def synthetic_decision(scope):
    return {"scope": scope, "reviewed": "2026-11-01T00:00:00Z", "accepted": "2026-11-01T12:00:00Z",
            "expires": "2026-11-15T00:00:00Z", "owner": "release-maintainer", "challenge": "completed",
            "open_questions": [], "author_model": "test-alpha", "reviewer_model": "test-beta",
            "evidence": {name: solo.fingerprint(name) for name in solo.EVIDENCE}, "decision": solo.ACCEPT}


def test_exception_never_conflates_versions_aliases_or_an_additional_advisory():
    data = example()
    assert solo.only_pillow(data)
    original = data["dependencies"][0]
    for update in ({"name": "other"}, {"version": "2.0"}, {"vulns": []},
                   {"vulns": original["vulns"] * 2}):
        assert not solo.only_pillow({"dependencies": [original | update]})
    advisory = original["vulns"][0]
    for update in ({"aliases": []}, {"id": "different"}, {"aliases": [solo.ALIAS, "new"]},
                   {"description": ""}, {"fix_versions": ["99.0"]}, {"fix_versions": None}):
        assert not solo.only_pillow({"dependencies": [original | {"vulns": [advisory | update]}]})
    data["dependencies"][1]["vulns"] = [advisory]
    assert not solo.only_pillow(data)


@pytest.mark.parametrize("mode", ["desktop", "host", "other"])
def test_disallows_other_modes(mode):
    with pytest.raises(ValueError):
        binding(mode)


@pytest.mark.parametrize("tag", ["lock", "tests", "secrets", "python-analyze", "javascript-extract",
                                "source-inventory", "runtime", "smoke", "authenticode", "cargo-advisories"])
def test_missing_or_failed_step_is_not_eligible(tag):
    evidence = receipt("release")
    for value in (1, None):
        evidence["commands"][tag] = value
        with pytest.raises(ValueError):
            solo.scope(evidence, example(), "5"*64, "6"*64)


@pytest.mark.parametrize("change", [
    {"reviewer_model": "test-alpha"}, {"reviewer_model": "pending"}, {"owner": "model"},
    {"accepted": "2026-11-01T09:40:00"}, {"reviewed": "2026-11-04T00:00:00Z"},
    {"accepted": "2026-11-10T00:00:00Z"}, {"expires": "2026-12-31T00:00:01Z"},
    {"expires": "2026-11-02T00:00:00Z"}, {"open_questions": ["unsure"]}, {"challenge": "inconclusive"},
    {"decision": "model approves"}, {"evidence": {}}, {"evidence": dict.fromkeys(solo.EVIDENCE, "a"*64)},
    {"additional": "unsupported"},
])
def test_schema_time_and_challenge(change):
    expected = binding()
    with pytest.raises(ValueError):
        solo.validate(synthetic_decision(expected) | change, expected, solo.utc("2026-11-02T00:00:00Z"))


@pytest.mark.parametrize("mode", ["source", "release"])
def test_sixty_days_from_review_even_when_owner_signs_later(mode):
    expected = binding(mode)
    record = synthetic_decision(expected)
    record["accepted"] = "2026-11-11T00:00:00Z"
    record["expires"] = "2026-12-31T00:00:00Z"
    deadline = solo.utc(record["expires"])
    solo.validate(record, expected, deadline - timedelta(seconds=1))
    with pytest.raises(ValueError):
        solo.validate(record, expected, deadline)
    with pytest.raises(ValueError):
        solo.validate(record | {"expires": "2026-12-31T00:00:01Z"}, expected, deadline)


def test_prior_policy_decisions_do_not_carry_forward():
    expected = binding()
    assert expected["policy"] == "BUILD-01/solo-pillow/v3"
    assert solo.NAMESPACE == "iconevolver-build01-solo-v3"
    previous = expected | {"policy": "BUILD-01/solo-pillow/v2"}
    with pytest.raises(ValueError):
        solo.validate(synthetic_decision(previous), expected, solo.utc("2026-11-02T00:00:00Z"))


def test_source_and_final_release_are_never_interchangeable():
    signed = synthetic_decision(binding("release"))
    now = solo.utc("2026-11-02T00:00:00Z")
    solo.validate(signed, binding("release"), now)
    with pytest.raises(ValueError):
        solo.validate(signed, binding(), now)
    with pytest.raises(ValueError):
        solo.validate(synthetic_decision(binding()), binding("release"), now)
    for name in ("exe", "sbom", "zip", "msix"):
        candidate = receipt("release")
        candidate[name] = "4"*64
        with pytest.raises(ValueError):
            solo.validate(signed, solo.scope(candidate, example(), "5"*64, "6"*64), now)
    candidate = receipt("release")
    del candidate["msix"]
    with pytest.raises(ValueError):
        solo.validate(signed, solo.scope(candidate, example(), "5"*64, "6"*64), now)
    candidate["pillow_arithmetic_modules"] = "present"
    with pytest.raises(ValueError):
        solo.scope(candidate, example(), "5"*64, "6"*64)


def test_every_scope_change_reopens_review():
    expected = binding()
    signed = synthetic_decision(expected)
    for key in expected:
        changed = expected | {key: "different"}
        with pytest.raises(ValueError):
            solo.validate(signed, changed, solo.utc("2026-11-02T00:00:00Z"))
    report = example()
    report["dependencies"][0]["vulns"][0]["description"] = "revision"
    assert binding(report=report) != expected


def check_instance(tmp_path):
    check = gate.Gate(tmp_path)
    check.holds.append(solo.HOLD)
    check.receipt.update(receipt())
    check.solo_scope = example(), "5"*64, "6"*64
    return check


def test_only_completed_python_hold_may_request_a_signature(tmp_path, monkeypatch):
    verifier = Mock()
    monkeypatch.setattr(solo, "approval", verifier)
    other = check_instance(tmp_path / "two")
    other.holds.append("Bandit")
    with pytest.raises(ValueError):
        other.finish()
    verifier.assert_not_called()
    assert gate.read(other.out / "decision.json")["decision"] == "HOLD"
    del other.receipt["commands"]["tests"]
    with pytest.raises(ValueError):
        other.finish()
    verifier.assert_not_called()


def test_hold_on_missing_or_malformed_approval(tmp_path, monkeypatch):
    monkeypatch.delenv("BUILD01_OWNER_PUBLIC_KEY", raising=False)
    check = check_instance(tmp_path / "missing")
    with pytest.raises(ValueError):
        check.finish()
    assert gate.read(check.out / "decision.json")["decision"] == "HOLD"
    assert gate.read(check.out / "solo-context.json") == binding()
    monkeypatch.setenv("BUILD01_OWNER_PUBLIC_KEY", "invalid")
    monkeypatch.setenv("BUILD01_SOLO_DECISION", "{")
    monkeypatch.setenv("BUILD01_SOLO_SIGNATURE", "no")
    with pytest.raises(ValueError):
        check_instance(tmp_path / "bad").finish()


def keypair(folder, name):
    # Disposable test-only identity in pytest's private temporary directory.
    key = folder / name
    subprocess.run([str(solo.ssh_keygen()), "-q", "-t", "ed25519", "-N", "", "-C", "unit-test", "-f", str(key)],
                   check=True, stdin=subprocess.DEVNULL, capture_output=True, timeout=15)
    return key, key.with_suffix(".pub").read_text("ascii").strip()


def test_real_openssh_trust_expiry_tampering_ci_and_local(tmp_path, monkeypatch):
    now = datetime.now(timezone.utc).replace(microsecond=0)
    start = (now-timedelta(minutes=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    end = (now+timedelta(hours=8)).strftime("%Y-%m-%dT%H:%M:%SZ")
    evidence = tmp_path / "synthetic"
    evidence.mkdir()
    for name in solo.EVIDENCE:
        (evidence / (name + ".md")).write_text(name + " Synthetic test evidence."*8, encoding="utf8")
    ctx = tmp_path / "request"
    gate.save(ctx, binding())
    args = Namespace(context=ctx, evidence=evidence, author_model="test-alpha", reviewer_model="test-beta",
                     confirm_closed=True, reviewed=start, expires=end)
    solo.prepare(args)
    decision = evidence / "decision.json"
    assert not (evidence / "decision.json.sig").exists()
    key, public = keypair(tmp_path, "synthetic-only")
    _, different = keypair(tmp_path, "other")
    subprocess.run([str(solo.ssh_keygen()), "-Y", "sign", "-n", solo.NAMESPACE, "-f", str(key), str(decision)],
                   stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=15)
    document = decision.read_bytes()
    signature = (evidence / "decision.json.sig").read_bytes()
    monkeypatch.setenv("BUILD01_OWNER_PUBLIC_KEY", public)
    proof = solo.approval(binding(), evidence, datetime.now(timezone.utc))
    assert proof["decision_sha256"] == solo.sha256(document).hexdigest()
    other = json.loads(document)
    other["reviewer_model"] = "test-gamma"
    for packet, sig, trusted in ((document, signature, different), (solo.canonical(other), signature, public),
                                 (document, b"damaged", public), (document, signature, "bad"),
                                 (document, signature, public + "\n" + different),
                                 (document+b" ", signature, public)):
        with pytest.raises(ValueError):
            solo.verify(binding(), packet, sig, trusted, datetime.now(timezone.utc))
    with pytest.raises(ValueError):
        solo.verify(binding(), document, signature, public, solo.utc(end))
    for name, folder in (("local", evidence), ("ci", None)):
        monkeypatch.setenv("BUILD01_SOLO_DECISION", document.decode("ascii"))
        monkeypatch.setenv("BUILD01_SOLO_SIGNATURE", signature.decode("ascii"))
        instance = check_instance(tmp_path / name)
        instance.finish(folder)
        result = gate.read(instance.out / "decision.json")
        assert result["decision"] == "PASS WITH EXCEPTION"
        assert result["holds"] == [solo.HOLD] and result["solo_review"] == proof
        assert "loader" not in result
    with (evidence / "model_review.md").open("ab") as f:
        f.write(b"New blocking issue")
    with pytest.raises(ValueError):
        solo.approval(binding(), evidence, datetime.now(timezone.utc))
    with pytest.raises(FileExistsError):
        solo.prepare(args)


def test_real_gate_audit_dispatch_on_synthetic_rows(tmp_path, monkeypatch):
    """Exercise the advisory path with a synthetic historical lock and offline scanners."""
    source = tmp_path / "tree"
    source.mkdir()
    # The signed historical case needs a vulnerable pin even when the shipping lock advances.
    (source / "uv.lock").write_text(
        '[[package]]\nname = "pillow"\nversion = "13.0.0"\n'
        'source = { registry = "https://pypi.org/simple" }\n'
        'wheels = [{ hash = "sha256:ff3fe9eb621fbb9db4c4be33ab946f6bac5f98ab50ca8d3260503653656c961b" }]\n'
        '[[package]]\nname = "pyinstaller"\nversion = "6.22.3"\n'
        'source = { registry = "https://pypi.org/simple" }\n'
        'wheels = [{ hash = "sha256:' + 'a' * 64 + '" }]\n', encoding="utf8",
    )
    pins = gate.dependencies(source / "uv.lock")
    assert pins["pillow"] == solo.VERSION
    audit = {"dependencies": [example()["dependencies"][0] if package == "pillow" else
                              {"name": package, "version": version, "vulns": []}
                              for package, version in pins.items()]}
    other = next(row for row in audit["dependencies"] if row["name"] != "pillow")
    for i, additional in enumerate(([], [{"id": "unrelated"}])):
        other["vulns"] = additional
        instance = gate.Gate(tmp_path / str(i))
        instance.receipt["mode"] = "source"
        instance.receipt["source_feed"] = receipt()["source_feed"]
        instance.receipt["commands"].update(receipt()["commands"])

        def fake(tag, command, **kwargs):
            if tag == "secrets":
                gate.save(instance.out / "secrets.json", [])
            elif tag == "bandit":
                gate.save(instance.out / "bandit.json", {"errors": [], "metrics": {"_totals": {}}, "results": []})
            elif tag == "pip-audit":
                gate.save(instance.out / "pypi.json", audit)
                return 1
            else:
                pytest.fail("unplanned command")
            return 0

        monkeypatch.setattr(instance, "run", fake)
        monkeypatch.setattr(instance, "inventory", lambda *args: [{"name": p} for p in pins])
        monkeypatch.setattr(instance, "scripts", Mock())
        monkeypatch.setattr(instance, "codeql", Mock())
        monkeypatch.delenv("BUILD01_OWNER_PUBLIC_KEY", raising=False)
        instance.source(source)
        assert instance.holds == [solo.HOLD]
        assert (instance.solo_scope is None) == bool(additional)
        with pytest.raises(ValueError):
            instance.finish()
        assert (instance.out / "solo-context.json").exists() == (not additional)
        assert gate.read(instance.out / "decision.json")["decision"] == "HOLD"


@pytest.mark.parametrize("cause", ["feed", "users", "policy", "missing-scope"])
def test_refresh_or_revocation_holds(cause, tmp_path, monkeypatch):
    original = binding()
    trial = check_instance(tmp_path / "gate")
    if cause == "feed":
        trial.receipt["source_feed"] = "2030-11-01T00:00:00Z"
    elif cause == "users":
        trial.solo_scope = example(), "5"*64, "e"*64
    elif cause == "policy":
        trial.receipt["tools"] = {"kit": 2}
    else:
        trial.solo_scope = None

    def stale(current, folder, now):
        assert current != original
        raise ValueError("changed advice")

    monkeypatch.setattr(solo, "approval", stale)
    with pytest.raises(ValueError):
        trial.finish()
    assert gate.read(trial.out / "decision.json")["decision"] == "HOLD"


def test_ordinary_clean_gate_stays_clean_without_an_approval(tmp_path, monkeypatch):
    check = gate.Gate(tmp_path / "ordinary")
    monkeypatch.setattr(solo, "approval", Mock(side_effect=AssertionError("unexpected owner path")))
    check.finish()
    assert gate.read(check.out / "decision.json")["decision"] == "PASS"
    assert not (check.out / "solo-context.json").exists()

def scanner_input(name, file, level):
    if name == "shell":
        return [{"file": str(file), "code": 2034, "level": level, "line": 5}]
    totals = {"SEVERITY." + label: int(label == level) for label in ("LOW", "MEDIUM", "HIGH", "UNDEFINED")}
    return {"metrics": {"_totals": totals, str(file): totals}, "errors": [],
            "results": [{"issue_severity": level, "filename": str(file), "test_id": "B101", "line_number": 2}]}


def test_reported_low_and_warning_exits_allow_unsigned_pillow_review_only(tmp_path, monkeypatch):
    def request(directory, level):
        check = check_instance(directory)
        for name, filename, severity in [("bandit", "main.py", "LOW"), ("shell", "run.sh", level)]:
            file = directory / filename
            report = directory / (name + ".json")
            gate.save(report, scanner_input(name, file, severity))
            check.receipt["commands"][name] = 1
            check.record_scan(name, 1, report, directory, [file])
        with pytest.raises(ValueError):
            check.finish()
        saved = gate.read(directory / "decision.json")
        assert saved["decision"] == "HOLD" and saved["holds"] == [solo.HOLD]
        assert saved["commands"]["shell"] == saved["commands"]["bandit"] == 1
        return gate.read(directory / "solo-context.json")

    monkeypatch.delenv("BUILD01_OWNER_PUBLIC_KEY", raising=False)
    first = request(tmp_path / "first", "warning")
    assert first == request(tmp_path / "moved", "warning")
    assert first != request(tmp_path / "changed", "style")
    assert first["nonblocking_findings"]["bandit"]["levels"]["LOW"] == 1
    assert first["nonblocking_findings"]["shell"]["levels"]["warning"] == 1


@pytest.mark.parametrize("name,level", [("bandit", "HIGH"), ("bandit", "MEDIUM"), ("shell", "error")])
def test_blocking_report_never_opens_owner_path(tmp_path, monkeypatch, name, level):
    trial = check_instance(tmp_path / "run")
    file = tmp_path / "sample"
    data = tmp_path / "scan.json"
    gate.save(data, scanner_input(name, file, level))
    trial.receipt["commands"][name] = 1
    trial.record_scan(name, 1, data, tmp_path, [file])
    verify = Mock()
    monkeypatch.setattr(solo, "approval", verify)
    with pytest.raises(ValueError):
        trial.finish()
    assert len(trial.holds) == 2
    assert not (trial.out / "solo-context.json").exists()
    verify.assert_not_called()


@pytest.mark.parametrize("name,level", [("bandit", "LOW"), ("shell", "info")])
def test_diagnostics_fail_closed(tmp_path, name, level):
    file = tmp_path / "sample"
    inputs = {file.resolve(): file.name}
    report = scanner_input(name, file, level)
    for bad in (-1, 0, 2, True, None):
        with pytest.raises(ValueError):
            solo.diagnostic_summary(name, bad, report, inputs)
    candidate = receipt()
    candidate["commands"][name] = 1
    for bad in (None, {}, {name: {"blocking": False, "levels": {}}}):
        with pytest.raises((ValueError, KeyError)):
            solo.scope(candidate, example(), "5"*64, "6"*64, diagnostics=bad)
    row = report["results"][0] if name == "bandit" else report[0]
    field = "issue_severity" if name == "bandit" else "level"
    path = "filename" if name == "bandit" else "file"
    for key, value in ((field, "unknown"), (path, str(tmp_path / "foreign"))):
        before = row[key]
        row[key] = value
        with pytest.raises(ValueError):
            solo.diagnostic_summary(name, 1, report, inputs)
        row[key] = before
    if name == "bandit":
        for change in ({"errors": ["incomplete"]}, {"metrics": {"_totals": {}}}, {"results": []}):
            with pytest.raises(ValueError):
                solo.diagnostic_summary(name, 1, report | change, inputs)
        report["metrics"]["_totals"]["SEVERITY.MEDIUM"] = 1
        with pytest.raises(ValueError):
            solo.diagnostic_summary(name, 1, report, inputs)
    else:
        for bad in ([], {}, [None]):
            with pytest.raises(ValueError):
                solo.diagnostic_summary(name, 1, bad, inputs)


def test_warning_scope_never_authorizes_another_step_or_another_release(tmp_path):
    sample = tmp_path / "sample.sh"
    summary = solo.diagnostic_summary("shell", 1, scanner_input("shell", sample, "info"), {sample: sample.name})
    r = receipt("release")
    r["commands"]["shell"] = 1
    with_warnings = solo.scope(r, example(), "5"*64, "6"*64, diagnostics={"shell": summary})
    assert with_warnings != binding("release")
    assert with_warnings["nonblocking_findings"]["shell"]["levels"]["info"] == 1
    for stage in ("tests", "secrets", "powershell", "runtime", "smoke", "authenticode", "desktop-advisories"):
        with pytest.raises(ValueError):
            other = r | {"commands": r["commands"] | {stage: 1}}
            solo.scope(other, example(), "5"*64, "6"*64, diagnostics={"shell": summary, stage: summary})
