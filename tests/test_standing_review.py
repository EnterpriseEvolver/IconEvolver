"""BUILD-01 v4. Synthetic scanner data and disposable OpenSSH identities only."""

from copy import deepcopy
from hashlib import sha256
import json
import subprocess

import pytest

from tools import security_gate as gate, solo_review as solo, standing_review as review


def test_release_rules_exclude_previews_and_stop_on_stable():
    v = solo.VERSION
    index = {"info": {"name": "pillow", "version": v, "yanked": False},
             "releases": {v: [{"yanked": False}], "99.0.0rc1": [{"yanked": False}],
                          "99.0.0": [{"yanked": True}]}}
    assert review.released("pillow", json.dumps(index)) == v
    index["releases"]["99.0.0"][0]["yanked"] = False
    with pytest.raises(ValueError):
        review.released("pillow", json.dumps(index))
    index["info"]["version"] = "99.0.0"
    assert review.released("pillow", json.dumps(index)) == "99.0.0"
    assert review.released("sqlite", b"PRODUCT,3.55.1,2027/sqlite-amalgamation-3550100.zip,844,abc\n") == "3.55.1"
    with pytest.raises(ValueError):
        review.released("sqlite", b"PRODUCT,3.55.0,sqlite-shell-x.zip,1,b\n")


def sql_data():
    pin = {"component": "SQLite", "version": "3.55.0", "path": "/_internal/sqlite3.dll", "findings": {}}
    matches = []
    for tag in ["test-one", "test-two"]:
        text = tag + " requires FTS5"
        pin["findings"][tag] = sha256(text.encode()).hexdigest()
        matches.append({"artifact": {"name": "SQLite", "version": pin["version"],
                                     "locations": [{"path": pin["path"]}]},
                        "matchDetails": [{"type": "cpe-match"}],
                        "vulnerability": {"id": tag, "description": text, "namespace": "nvd:cpe",
                                          "fix": {"versions": [], "state": ""}, "severity": "High"}})
    return {"matches": matches}, pin


@pytest.mark.parametrize("mutation", ["extra", "duplicate", "missing", "fix", "fix_status", "scope", "component",
                                      "version", "dll", "higher", "severity", "type", "namespace", "alias"])
def test_sqlite_cannot_absorb_other_results(mutation):
    scan, pin = sql_data()
    review.sqlite_findings(scan, pin)
    matches = scan["matches"]
    a, v = matches[0]["artifact"], matches[0]["vulnerability"]
    if mutation == "extra":
        matches.append(deepcopy(matches[0]))
        matches[-1]["vulnerability"]["id"] = "another"
    elif mutation == "duplicate":
        matches.append(matches[0])
    elif mutation == "missing":
        matches.pop()
    elif mutation == "fix_status":
        v["fix"]["state"] = "fixed"
    elif mutation == "fix":
        v["fix"]["versions"] = ["3.55.1"]
    elif mutation == "scope":
        v["description"] = "Now affects other modules including FTS5"
    elif mutation == "component":
        a["name"] = "other"
    elif mutation == "version":
        a["version"] = "1.0"
    elif mutation == "dll":
        a["locations"].append({"path": "/other/sqlite3.dll"})
    elif mutation == "higher":
        v["severity"] = "Critical"
    elif mutation == "severity":
        v["severity"] = "Unknown"
    elif mutation == "type":
        matches[0]["matchDetails"] = [{"type": "another-rule"}]
    elif mutation == "namespace":
        v["namespace"] = "host"
    else:
        v["id"] = "alternate"
    with pytest.raises(ValueError):
        review.sqlite_findings(scan, pin)


def desktop(tmp_path, monkeypatch):
    case = gate.Gate(tmp_path / "report")
    policy = json.loads(review.RULES.read_bytes())
    scan, pin = sql_data()
    pin["code_sha256"] = "e"*64
    policy["sqlite"] = pin
    path = tmp_path / "security/controls.json"
    path.parent.mkdir()
    gate.save(path, policy)
    monkeypatch.setattr(review, "RULES", path)
    monkeypatch.setattr(review.subprocess, "check_output", lambda cmd, **kw: "" if "status" in cmd else case.receipt["tree" if "HEAD^{tree}" in cmd else "commit"])
    monkeypatch.setattr(review, "reviewed_inputs", lambda root, tag: "a"*64)
    monkeypatch.setattr(review, "latest", lambda component: policy[component]["version"])
    case.standing = tmp_path / "local"
    case.standing.mkdir()
    case.holds.append(review.SQL_HOLD)
    case.package_controls = {"modules": ["rtree"], "single_sqlite": True, "manifest": "b"*64, "fts5": "absent", "fts5_compile_option": False,
                             "fts5_creation": "no such module: fts5", "sqlite_version": pin["version"],
                             "sqlite_sha256": "c"*64, "code_sha256": pin["code_sha256"]}
    gate.save(case.out / "desktop.grype.json", scan)
    case.desktop_report = gate.digest(case.out / "desktop.grype.json")
    commands = dict.fromkeys("cargo-advisories cyclonedx-advisories desktop-advisories desktop-inventory runtime".split(), 0)
    case.receipt.update(mode="desktop", commands=commands, desktop_controls=case.package_controls,
                        pillow_arithmetic_modules="absent")
    return case


@pytest.mark.parametrize("change", ["modules", "fts5", "fts5_compile_option", "fts5_creation", "single_sqlite",
                                    "code_sha256", "sqlite_version", "runtime", "extra", "new_release", "network",
                                    "missing", "no_signature", "host", "extra_tool", "duplicate"])
def test_unreviewed_or_invalid_desktop_evidence_stays_on_hold(change, tmp_path, monkeypatch):
    case = desktop(tmp_path, monkeypatch)
    if change in case.package_controls:
        case.package_controls[change] = ["rtree","fts5"] if change == "modules" else "changed"
    elif change == "runtime":
        case.receipt["commands"]["runtime"] = 1
    elif change == "extra":
        case.holds.append("CodeQL python")
    elif change == "extra_tool":
        case.receipt["commands"]["unexpected"] = 0
    elif change == "duplicate":
        case.holds += case.holds
    elif change == "host":
        case.receipt["mode"] = "host"
    elif change == "new_release":
        monkeypatch.setattr(review, "latest", lambda tag: "99.0.0")
    elif change == "network":
        monkeypatch.setattr(review, "latest", lambda tag: pytest.fail("blocked first"))
        case.holds.append("host dependency review")
    elif change == "missing":
        case.package_controls.clear()
    if change != "no_signature":
        monkeypatch.setattr(review, "signed_decision", lambda *args: pytest.fail("Reached signature despite changed evidence"))
    with pytest.raises(ValueError):
        case.finish()
    evidence = gate.read(case.out / "decision.json")
    assert evidence["decision"] == "HOLD" and review.SQL_HOLD in evidence["holds"]
    assert "standing_review" not in evidence


def keypair(folder, name):
    # Disposable test-only identity in pytest's private temporary directory.
    key = folder / name
    subprocess.run([str(solo.ssh_keygen()), "-q", "-t", "ed25519", "-N", "", "-C", "unit-test", "-f", str(key)],
                   check=True, stdin=subprocess.DEVNULL, capture_output=True, timeout=15)
    return key, key.with_suffix(".pub").read_text("ascii").strip()


def test_no_expiry_and_distinct_signature_domain(tmp_path, monkeypatch):
    case = desktop(tmp_path, monkeypatch)
    with pytest.raises(ValueError):
        case.finish()
    req = case.out / "sqlite.request.json"
    assert req.exists()
    doc = gate.read(req)
    assert "expires" not in doc and len(doc["pin"]["findings"]) == 2
    key, public = keypair(tmp_path, "test-temp")
    monkeypatch.setenv("BUILD01_OWNER_PUBLIC_KEY", public)
    file = case.standing / "sqlite.json"
    file.write_bytes(req.read_bytes())
    subprocess.run([str(solo.ssh_keygen()), "-Y", "sign", "-n", review.NAMESPACE,
                    "-f", str(key), str(file)], capture_output=True, check=True, timeout=15)
    case.finish()
    receipt = gate.read(case.out / "decision.json")
    assert receipt["decision"] == "PASS WITH EXCEPTION" and receipt["holds"] == [review.SQL_HOLD]
    with pytest.raises(ValueError):
        review.signed_decision(case.standing, "sqlite", doc | {"control_sha256": "7"*64})
    with pytest.raises(ValueError):
        solo.verify_owner(req.read_bytes(), file.with_suffix(".json.sig").read_bytes(), public, solo.NAMESPACE)


def test_only_pillow_exact_advisory_and_no_fix():
    pin = json.loads(review.RULES.read_bytes())["pillow"]
    row = {"name": "pillow", "version": solo.VERSION, "vulns": [
        {"aliases": [solo.ALIAS], "description": "Synthetic disclosure", "fix_versions": [], "id": solo.FINDING}]}
    pin["advisory_sha256"] = solo.fingerprint(row)
    review.pillow_finding({"dependencies": [row]}, pin)
    for change in ({"description": "revised"}, {"fix_versions": ["13.1.0"]}, {"id": "other"}):
        with pytest.raises(ValueError):
            review.pillow_finding({"dependencies": [row | {"vulns": [row["vulns"][0] | change]}]}, pin)
    with pytest.raises(ValueError):
        review.pillow_finding({"dependencies": [row, row]}, pin)


def test_only_approved_inputs_and_real_coverage(tmp_path):
    fixture = historical_checkout(tmp_path)
    import ast

    for component in ("sqlite", "pillow"):
        assert len(review.reviewed_inputs(fixture, component)) == 64
    import xml.etree.ElementTree as ET

    root = ET.Element("testsuites")
    xml = tmp_path / "probe.xml"
    for mod in ("test_local_raster", "test_thumbnail_worker"):
        src = review.RULES.parents[1] / "tests" / (mod + ".py")
        for fn in ast.parse(src.read_bytes()).body:
            if isinstance(fn, ast.FunctionDef) and fn.name.startswith("test_"):
                ET.SubElement(root, "testcase", name=fn.name, classname="tests." + mod)
    ET.ElementTree(root).write(xml)
    review.decoder_tests(xml)
    ET.SubElement(root[0], "skipped")
    ET.ElementTree(root).write(xml)
    with pytest.raises(ValueError):
        review.decoder_tests(xml)
    xml.write_text("<testsuites/>")
    with pytest.raises(ValueError):
        review.decoder_tests(xml)

@pytest.mark.parametrize("fault", ["none", "offline", "missing-xml", "changed-lock", "extra-hold",
                                   "missing-signature", "new-stable", "failed-smoke", "new-commit"])
def test_release_requires_both_complete_scopes(tmp_path, monkeypatch, fault):
    from pathlib import Path
    from test_solo_review import example, receipt

    case = desktop(tmp_path, monkeypatch)
    case.receipt.update(receipt("release"))
    case.diagnostics = {"bandit": {"blocking": False}, "shell": {"blocking": False}}
    report = example()
    case.holds.insert(0, solo.HOLD)
    root = review.RULES.parents[1]
    lock = root / "uv.lock"
    lock.write_bytes(b"sample lock")
    case.solo_scope = (report, gate.digest(lock), "d"*64)
    policy = gate.read(review.RULES)
    policy["pillow"]["advisory_sha256"] = solo.fingerprint(report["dependencies"][0])
    gate.save(review.RULES, policy)
    gate.save(case.out / "smoke.json", {"sha256": case.receipt["zip"], "self-test": {
        "passed": True, "frozen": True, "checks": {"pillow_math_excluded": True, "verified_worker_preview": True, "internal_image": True}}})
    xml = case.out / 'isolation.xml'
    import ast
    from xml.etree import ElementTree as ET

    suite = ET.Element("testsuite")
    for mod in ("test_local_raster", "test_thumbnail_worker"):
        path = Path(__file__).resolve().parent / (mod + ".py")
        for fn in ast.parse(path.read_bytes()).body:
            if isinstance(fn, ast.FunctionDef) and fn.name.startswith("test_"):
                ET.SubElement(suite, "testcase", name=fn.name, classname="tests." + mod)
    ET.ElementTree(suite).write(xml)

    verified = []

    def verify(folder, tag, expected):
        verified.append(tag)
        if fault == "missing-signature" and tag == "sqlite":
            raise FileNotFoundError
        return {"scope_sha256": solo.fingerprint(expected)}

    def upstream(tag):
        if fault == "offline":
            raise TimeoutError
        if fault == "new-stable" and tag == "pillow":
            return "99.0.0"
        return policy[tag]["version"]

    monkeypatch.setattr(review, "signed_decision", verify)
    monkeypatch.setattr(review, "latest", upstream)
    if fault == "missing-xml":
        xml.unlink()
    if fault == "changed-lock":
        lock.write_bytes(b"new dependencies")
    if fault == "extra-hold":
        case.holds.append("host dependency review")
    if fault == "failed-smoke":
        case.receipt["commands"]["smoke"] = 1
    if fault == "new-commit":
        monkeypatch.setattr(review, "check_checkout", lambda *args: review.check(False))
    if fault == "none":
        case.finish()
        assert verified == ["pillow", "sqlite"]
        assert case.receipt["decision"] == "PASS WITH EXCEPTION"
        assert case.receipt["holds"] == [solo.HOLD, review.SQL_HOLD]
    else:
        with pytest.raises(ValueError):
            case.finish()
        assert case.receipt["decision"] == "HOLD" and "standing_review" not in case.receipt
        assert verified == (["pillow", "sqlite"] if fault == "missing-signature" else [])


@pytest.mark.parametrize("modules", [[], ["FTS5"], ["FTS5vocab"], ["rtree"]])
def test_native_probe_rejects_active_fts5_or_ambiguous_errors(modules):
    import sqlite3
    from tools import native_runtime

    class Connection:
        def execute(self, sql):
            if "pragma_module_list" in sql:
                return [(name,) for name in modules]
            raise sqlite3.OperationalError("unexpected failure")

    with pytest.raises((ValueError, sqlite3.OperationalError)):
        native_runtime.check_fts5_absent(Connection())


def test_new_pillow_pin_rejects_previous_scope():
    import tomllib

    base = review.RULES.parents[1]
    lock = tomllib.loads((base / "uv.lock").read_text("utf8"))
    assert [row["version"] for row in lock["package"] if row["name"] == "pillow"] == ["13.1.0"]
    with pytest.raises(ValueError):
        review.reviewed_inputs(base, "pillow")


def historical_checkout(tmp_path):
    """Exercise every original signed file and line-ending rule under the old fixture pin."""
    import shutil

    root = review.RULES.parents[1]
    dest = tmp_path / "historical"
    for folder in ("tools", "packaging", "src", "tests", "security"):
        for path in (root / folder).rglob("*"):
            if path.is_file() and path.suffix in {".py", ".json"}:
                target = dest / path.relative_to(root)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
    shutil.copyfile(root / ".gitattributes", dest / ".gitattributes")
    (dest / "uv.lock").write_text(
        '[[package]]\nname = "pillow"\nversion = "13.0.0"\n'
        'wheels = [{ hash = "sha256:ff3fe9eb621fbb9db4c4be33ab946f6bac5f98ab50ca8d3260503653656c961b" }]\n',
        encoding="utf8",
    )
    return dest


def test_checkout_includes_all_signed_inputs(monkeypatch, tmp_path):
    """A fresh runner must materialize the same controls even with autocrlf disabled."""
    base = historical_checkout(tmp_path)
    inputs = set()
    digest = review.digest

    def record(path):
        inputs.add(path.relative_to(base).as_posix())
        return digest(path)

    monkeypatch.setattr(review, "digest", record)
    for tag in ("pillow", "sqlite"):
        review.reviewed_inputs(base, tag)
    lines = (base / ".gitattributes").read_text("utf8").splitlines()
    assert inputs
    for name in inputs:
        rules = [line for line in lines if line.startswith("/" + name + " ")]
        assert rules in ([f"/{name} text eol=lf"], [f"/{name} text eol=crlf"])
