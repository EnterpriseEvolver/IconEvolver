"""Negative controls for BUILD-01. Never use a real secret or vulnerable app here."""
from hashlib import sha256
import importlib.util
from pathlib import Path
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("security_gate", ROOT / "tools/security_gate.py")
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


def test_codeql_kit_places_verified_archive_at_gate_path(tmp_path, monkeypatch):
    import io
    import tarfile

    installer_spec = importlib.util.spec_from_file_location("bootstrap", ROOT / "security/bootstrap.py")
    bootstrap = importlib.util.module_from_spec(installer_spec)
    installer_spec.loader.exec_module(bootstrap)
    monkeypatch.setattr(bootstrap, "TOOLS", tmp_path / "kit")
    executable = b"synthetic marker only"
    for name, member in (("valid", "codeql/codeql.exe"), ("invalid", "codeql/readme.txt")):
        fixture = tmp_path / (name + ".tar.gz")
        with tarfile.open(fixture, "w:gz") as archive:
            info = tarfile.TarInfo(member)
            info.size = len(executable)
            archive.addfile(info, io.BytesIO(executable))
        pin = {"folder": name, "sha256": sha256(fixture.read_bytes()).hexdigest()}
        if name == "valid":
            bootstrap.install(fixture.name, pin, tmp_path)
            assert (bootstrap.TOOLS / name / "codeql/codeql.exe").read_bytes() == executable
        else:
            with pytest.raises(ValueError, match="CodeQL executable"):
                bootstrap.install(fixture.name, pin, tmp_path)


def test_audit_must_cover_whole_locked_set():
    pins = gate.dependencies(ROOT / "uv.lock")
    rows = [{"name": k, "version": v, "vulns": []} for k, v in pins.items()]
    assert not gate.audit({"dependencies": rows}, pins)
    rows[0]["vulns"] = [{"id": "TEST-01"}]
    assert gate.audit({"dependencies": rows}, pins) == {"TEST-01"}
    with pytest.raises(ValueError):
        gate.audit({"dependencies": rows[1:]}, pins)
    rows[0]["skip_reason"] = "feed missing"
    with pytest.raises(ValueError):
        gate.audit({"dependencies": rows}, pins)


def test_serious_advisory_even_with_no_vendor_patch():
    data = {"source": {"type": "sbom"}, "descriptor": {"db": {"status": {"valid": True}}},
            "matches": [{"vulnerability": {"id": "TEST-02", "severity": "High"}}]}
    assert gate.check_grype(data) == {"TEST-02"}
    data["descriptor"]["db"]["status"]["valid"] = False
    with pytest.raises(ValueError):
        gate.check_grype(data)


def test_codeql_rejects_security_result_and_missing_rules():
    tool = {"driver": {"rules": [{"id": "synthetic-flow", "properties": {"tags": ["security"]}}]}}
    data = {"runs": [{"tool": tool, "results": [{"ruleId": "synthetic-flow"}]}]}
    assert gate.sarif(data) == ["synthetic-flow"]
    with pytest.raises(ValueError):
        gate.sarif({"runs": []})


def test_changed_payload_fails_even_with_valid_zip_crc(tmp_path):
    archive = tmp_path / "candidate.zip"
    with ZipFile(archive, "w") as package:
        package.writestr("app/a.exe", b"verified")
    gate.verify_archive(archive, {"a.exe": sha256(b"verified").hexdigest()}, "app/")
    for wrong in ({"a.exe": sha256(b"changed").hexdigest()}, {}, {"other": ""}):
        with pytest.raises(ValueError):
            gate.verify_archive(archive, wrong, "app/")


def test_missing_inventory_or_result_cannot_pass(tmp_path):
    with pytest.raises(FileNotFoundError):
        gate.read(tmp_path / "missing.json")
    with pytest.raises(ValueError):
        gate.audit({"dependencies": []}, {"example": "1"})


def test_policy_failure_leaves_hold(tmp_path):
    result = tmp_path / "evidence"
    check = gate.Gate(result)
    check.holds.append("synthetic secret")
    with pytest.raises(ValueError):
        check.finish()
    assert gate.read(result / "decision.json")["decision"] == "HOLD"


def test_store_payload_requires_exact_files_despite_valid_crc(tmp_path):
    package = tmp_path / "store.msix"
    with ZipFile(package, "w") as store:
        store.writestr("app.exe", b"original")
        store.writestr("AppxBlockMap.xml", b"framework")
        store.writestr("Assets/StoreLogo.png", b"frozen")
    catalog = {"app.exe": sha256(b"original").hexdigest(),
               "Assets/StoreLogo.png": sha256(b"frozen").hexdigest()}
    gate.verify_archive(package, catalog, store=True)
    catalog["Assets/StoreLogo.png"] = sha256(b"unreviewed").hexdigest()
    with pytest.raises(ValueError):
        gate.verify_archive(package, catalog, store=True)


def test_missing_and_malformed_scanner_reports_are_holds(tmp_path):
    import json

    with pytest.raises(KeyError):
        gate.check_grype({"source": 1})
    file = tmp_path / "incomplete.json"
    file.write_bytes(b"{")
    with pytest.raises(json.JSONDecodeError):
        gate.read(file)


def test_archive_does_not_accept_extra_path_or_case_alias(tmp_path):
    expected = {"x.txt": sha256(b"ok").hexdigest()}
    for version, name in enumerate(("X.txt", "../x.txt", "others.txt")):
        path = tmp_path / f"{version}.zip"
        with ZipFile(path, "w") as archive:
            archive.writestr("x.txt", b"ok")
            archive.writestr(name, b"ok")
        with pytest.raises(ValueError):
            gate.verify_archive(path, expected)


def test_stale_feed_and_azure_inventory_drift_are_rejected():
    from datetime import datetime, timezone

    now = datetime(2026, 12, 30, tzinfo=timezone.utc)
    gate.verify_feed("2026-12-29T23:00:00Z", now)
    for stamp in ("2026-12-24T12:00:00Z", "2026-12-31T12:00:00Z"):
        with pytest.raises(ValueError):
            gate.verify_feed(stamp, now)
    inventory = {"bomFormat": "CycloneDX", "metadata": {"timestamp": "2026-12-29T14:00:00Z"},
                 "components": [{"name": "sample", "version": "1", "purl": "pkg:deb/ubuntu/sample@1"},
                                {"name": "example", "version": "1", "purl": "pkg:pypi/example@1"}]}
    gate.verify_host(inventory, now)
    inventory["components"].pop()
    with pytest.raises(ValueError):
        gate.verify_host(inventory, now)
    inventory["metadata"]["timestamp"] = "2026-12-28T09:00:00Z"
    with pytest.raises(ValueError, match="Fresh"):
        gate.verify_host(inventory, now)


def test_frozen_modules_reject_both_imagemath_paths():
    runtime = importlib.util.spec_from_file_location("native_runtime", ROOT / "tools/native_runtime.py")
    native = importlib.util.module_from_spec(runtime)
    runtime.loader.exec_module(native)
    native.check_pillow_payload(["PIL.Image", "PIL.ImageOps", "PIL._imaging.cp312-win_amd64.pyd"])
    for entry in ("PIL.ImageMath", "PIL._imagingmath", "_internal/PIL/ImageMath.pyc",
                  r"PIL\_imagingmath.cp312-win_amd64.pyd", "PIL/IMAGEMATH.py"):
        with pytest.raises(ValueError, match="arithmetic module"):
            native.check_pillow_payload([entry])


@pytest.mark.parametrize("exit_code", [0, 1, 4])
def test_ci_separates_pytest_and_pending_policy_without_printing_logs(tmp_path, monkeypatch, capsys, exit_code):
    check = gate.Gate(tmp_path / "diagnostic")
    check.holds.extend(["Python advisory review", "unpublished finding"])
    test_file = tmp_path / "tests/test_example.py"
    test_file.parent.mkdir()
    test_file.write_text("# Synthetic module", "utf8")

    def fake_pytest(tag, command, **kwargs):
        assert tag == "tests"
        check.receipt["commands"][tag] = exit_code
        if exit_code:
            (check.out / "tests.log").write_text(
                "tests/test_example.py:17: in private_case\n"
                "tests/test_example.py:4secret: fabricated\n"
                "FAILED tests/test_example.py::test_one[private fixture]\nERROR tests/untracked.py::secret\n", "utf8")
            raise ValueError("Tool failed: tests")
        return 0

    monkeypatch.setattr(check, "run", fake_pytest)
    if exit_code:
        with pytest.raises(ValueError, match="Tool failed"):
            check.tests(tmp_path)
    else:
        check.tests(tmp_path)
    result = capsys.readouterr().out
    assert "Python advisory: HOLD" in result
    assert "unpublished" not in result and "fixture" not in result and "secret" not in result
    assert "test_example.py" not in result
    if exit_code:
        assert f"pytest HOLD | exit {exit_code}" in result
        assert "test location: " + sha256(b"tests/test_example.py").hexdigest()[:12] + ":17" in result
        assert "private_case" not in result
        assert sha256(b"tests/test_example.py").hexdigest()[:12] in result
    else:
        assert "pytest PASS" in result
    assert gate.read(check.out / "decision.json")["decision"] == "HOLD"


@pytest.mark.parametrize("names", [[], ["fts5"], ["rtree", "FTS5VOCAB"], ["rtree"]])
def test_sqlite_feature_probe_requires_positive_inventory_and_missing_module(names):
    import sqlite3
    from unittest.mock import Mock

    runtime = importlib.util.spec_from_file_location("native_runtime", ROOT / "tools/native_runtime.py")
    native = importlib.util.module_from_spec(runtime)
    runtime.loader.exec_module(native)
    db = Mock()
    db.execute.side_effect = [[(name,) for name in names], sqlite3.OperationalError("no such module: fts5")]
    if names == ["rtree"]:
        native.check_fts5_absent(db)
        db.execute.side_effect = [[("rtree",)], sqlite3.OperationalError("database is locked")]
        with pytest.raises(sqlite3.OperationalError):
            native.check_fts5_absent(db)
        db.execute.side_effect = [[("rtree",)], object()]
        with pytest.raises(ValueError):
            native.check_fts5_absent(db)
    else:
        with pytest.raises(ValueError):
            native.check_fts5_absent(db)


def test_makeappx_paths_are_derived_from_approved_inventory_only(tmp_path):
    names = {"tz/GMT+1": b"zone", "docs/short sample.txt": b"test"}
    payload = {name: sha256(data).hexdigest() for name, data in names.items()}
    store = tmp_path / "preview.msix"
    with ZipFile(store, "w") as pkg:
        pkg.writestr("tz/GMT%2B1", b"zone")
        pkg.writestr("docs/short%20sample.txt", b"test")
    gate.verify_archive(store, payload, store=True)
    with pytest.raises(ValueError):
        gate.verify_archive(store, payload)
    with pytest.raises(ValueError):
        gate.verify_archive(store, {"tz/GMT%2B1": payload["tz/GMT+1"], **payload}, store=True)
    with pytest.raises(ValueError):
        gate.verify_archive(store, {**payload, "other": payload["tz/GMT+1"]}, store=True)


@pytest.mark.parametrize("name", ["GMT+1", "GMT%2b1", "GMT%252B1", "%2E%2E%2FGMT%2B1", "GMT%5C1", "GMT%2F1"])
def test_unreviewed_store_spellings_block_even_with_correct_payload(tmp_path, name):
    dest = tmp_path / "review.msix"
    with ZipFile(dest, "w") as archive:
        archive.writestr(name, b"expected")
    with pytest.raises(ValueError):
        gate.verify_archive(dest, {"GMT+1": sha256(b"expected").hexdigest()}, store=True)


def test_escaped_msix_payload_still_requires_exact_bytes_and_uniqueness(tmp_path):
    payload = {"GMT+1": sha256(b"original").hexdigest()}
    target = tmp_path / "example.msix"
    with ZipFile(target, "w") as pkg:
        pkg.writestr("GMT%2B1", b"wrong")
    with pytest.raises(ValueError):
        gate.verify_archive(target, payload, store=True)
    with ZipFile(target, "w") as pkg:
        pkg.writestr("GMT%2B1", b"original")
        pkg.writestr("GMT+1", b"original")
    with pytest.raises(ValueError):
        gate.verify_archive(target, payload, store=True)


def test_desktop_publisher_is_pinned_separately_from_store_identity():
    # The reserved MSIX publisher is a GUID, not the Authenticode signer.
    from inspect import getsource

    assert len(bytes.fromhex(gate.DESKTOP_SUBJECT_SHA256)) == 32
    assert gate.DESKTOP_SUBJECT_SHA256 == "8b0c7912fc7324cd2df85e9bae8adfc0271dc0144b1c2d6131efe169740ffc0d"
    body = getsource(gate.Gate.candidate)
    assert "SignerCertificate.SubjectName.RawData" in body
    assert "TimeStamperCertificate" in body
    assert "BUILD01_SIGNER_ID=DESKTOP_SUBJECT_SHA256" in body
    assert "verify_archive(msix," in body
