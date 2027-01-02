"""BUILD-01 v3. Accountable-owner review for one exact Python advisory.

This tool writes unsigned requests. Only the maintainer signs, outside the gate.
"""

import argparse
import base64
from datetime import datetime, timedelta, timezone
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

POLICY = "BUILD-01/solo-pillow/v3"
NAMESPACE = "iconevolver-build01-solo-v3"
FINDING = "CVE-2026-137940"
ALIAS = "GHSA-rr9w-vmjp-9cg9"
VERSION = "13.0.0"
LIFETIME = timedelta(days=60)
HOLD = "Python advisory review"
ACCEPT = "I accept the residual Pillow denial-of-service risk for this exact scope until expiry."
CONTROL = "Full Python installations contain ImageMath. Isolate builds, avoid affected operations, upgrade on fix."
PACKAGED = "Require both ImageMath modules absent in the final payload. Preview isolation is partial."
ROLES = ("author_model", "reviewer_model")
EVIDENCE = ("assessment", "model_review", "owner_resolution")


def ensure(condition):
    if not condition:
        raise ValueError("Incomplete or out-of-scope solo review")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def fingerprint(value):
    return sha256(canonical(value)).hexdigest()


def only_pillow(report):
    """The full, strict audit must already have succeeded. Never filter by ID alone."""
    findings = [(row, v) for row in report["dependencies"] for v in row["vulns"]]
    if len(findings) != 1:
        return False
    row, advisory = findings[0]
    return (row["name"] == "pillow" and row["version"] == VERSION and advisory["id"] == FINDING
            and advisory.get("aliases") == [ALIAS] and advisory.get("fix_versions") == []
            and isinstance(advisory.get("description"), str) and bool(advisory["description"].strip()))


def diagnostic_summary(tag, exit_code, report, inputs):
    """Classify scanner output against the existing thresholds, including exit consistency."""
    ensure(tag in ("bandit", "shell") and type(exit_code) is int and exit_code in (0, 1))
    if tag == "bandit":
        ensure(isinstance(report, dict) and report["errors"] == [] and isinstance(report["metrics"], dict))
        metrics = report["metrics"]
        ensure("_totals" in metrics and isinstance(metrics["_totals"], dict))
        covered = {Path(name).resolve() for name in metrics if name != "_totals"}
        ensure(covered == {path.resolve() for path in inputs})
        rows = report["results"]
        severity, location, line, rule = "issue_severity", "filename", "line_number", "test_id"
        allowed = {"LOW", "MEDIUM", "HIGH"}
        blocking = {"MEDIUM", "HIGH"}
    else:
        rows = report
        severity, location, line, rule = "level", "file", "line", "code"
        allowed = {"style", "info", "warning", "error"}
        blocking = {"error"}

    ensure(isinstance(rows, list) and exit_code == int(bool(rows)))
    # Bind findings to project paths, never to checkout-specific absolute paths or snippets.
    findings = []
    for row in rows:
        ensure(isinstance(row, dict) and row[severity] in allowed)
        ensure(type(row[line]) is int and row[line] > 0)
        if tag == "bandit":
            ensure(isinstance(row[rule], str) and re.fullmatch(r"B[0-9]{3}", row[rule]))
        else:
            ensure(type(row[rule]) is int and row[rule] > 0)
        path = Path(row[location]).resolve()
        ensure(path in inputs)
        findings.append((inputs[path], row[line], row[rule], row[severity]))
    counts = {level: sum(item[3] == level for item in findings) for level in sorted(allowed)}
    if tag == "bandit" and inputs:
        totals = metrics["_totals"]
        ensure(totals.get("SEVERITY.UNDEFINED") == 0)
        ensure(all(totals.get("SEVERITY." + k) == v for k, v in counts.items()))
    return {"levels": counts, "findings_sha256": fingerprint(sorted(findings)),
            "blocking": any(counts[level] for level in blocking)}


def completed_checks(receipt, diagnostics, *, audit_exit=1):
    """Both Pillow paths require all ordinary source/release stages."""
    mode = receipt["mode"]
    ensure(mode in ("source", "release"))
    commands = receipt["commands"]
    stages = {"lock", "secrets", "bandit", "tests", "shell", "powershell", "source-inventory",
              "source-advisories", "python-extract", "python-analyze", "javascript-extract", "javascript-analyze"}
    if mode == "release":
        stages.update({"authenticode", "smoke", "runtime", "desktop-inventory",
                       "desktop-advisories", "cyclonedx-advisories", "cargo-advisories"})
    ensure(set(commands) == stages | {"pip-audit"} and audit_exit in (0, 1) and commands["pip-audit"] == audit_exit)
    # Gate supplies summaries of the actual, validated scanner reports in memory.
    # Approval documents and build environment variables cannot supply them.
    diagnostics = {} if diagnostics is None else diagnostics
    ensure(all(type(value) is int for value in commands.values()))
    notices = {}
    for name in stages:
        code = commands[name]
        if code == 0:
            continue
        ensure(name in ("bandit", "shell") and code == 1)
        summary = diagnostics.get(name)
        ensure(isinstance(summary, dict) and summary.get("blocking") is False)
        levels = summary["levels"]
        expected_levels = {"LOW", "MEDIUM", "HIGH"} if name == "bandit" else {"style", "info", "warning", "error"}
        ensure(set(levels) == expected_levels and all(type(n) is int and n >= 0 for n in levels.values()))
        ensure(sum(levels.values()) > 0 and not any(levels.get(k) for k in ("MEDIUM", "HIGH", "error")))
        ensure(re.fullmatch("[a-f0-9]{64}", summary["findings_sha256"]))
        notices[name] = summary
    return notices


def scope(receipt, advisory, lock_hash, inventory_hash, *, diagnostics=None):
    """Called only after normal source tests and, in release mode, final candidate verification."""
    mode = receipt["mode"]
    ensure(mode in ("source", "release") and only_pillow(advisory))
    notices = completed_checks(receipt, diagnostics)
    result = {
        "policy": POLICY, "mode": mode, "commit": receipt["commit"], "tree": receipt["tree"],
        "lock_sha256": lock_hash, "python_inventory_sha256": inventory_hash,
        "scanner_policy_sha256": fingerprint(receipt["tools"]),
        "advisory_sha256": fingerprint(next(row for row in advisory["dependencies"] if row["vulns"])),
        "rule": "pip-audit", "component": "pillow", "version": VERSION, "finding": FINDING, "alias": ALIAS,
        "control": CONTROL, "upgrade_trigger": "First patched release or changed evidence, whichever comes first.",
    }
    ensure(receipt["tools"] and isinstance(receipt["tools"], dict))
    feeds = ("source",) if mode == "source" else ("source", "desktop", "cyclonedx", "cargo")
    result["feeds"] = {tag: receipt[tag + "_feed"] for tag in feeds}
    ensure(all(isinstance(stamp, str) and stamp.strip() for stamp in result["feeds"].values()))
    for field in ("commit", "tree"):
        ensure(re.fullmatch("[0-9a-f]{40}", result[field]))
    if mode == "release":
        ensure(receipt["pillow_arithmetic_modules"] == "absent")
        result["package_control"] = PACKAGED
        result["payload"] = {k: receipt[k] for k in ("exe", "zip", "sbom")}
        if "msix" in receipt:
            result["payload"]["msix"] = receipt["msix"]
        for value in result["payload"].values():
            ensure(re.fullmatch("[0-9a-f]{64}", value))
    for k in ("lock_sha256", "python_inventory_sha256"):
        ensure(re.fullmatch("[0-9a-f]{64}", result[k]))
    if notices:
        result["nonblocking_findings"] = notices
    return result


def utc(value):
    ensure(isinstance(value, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", value))
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def validate(record, expected, now):
    ensure(isinstance(record, dict) and set(record) == {"scope", "evidence", *ROLES, "reviewed", "accepted", "expires",
                           "decision", "challenge", "open_questions", "owner"})
    ensure(canonical(record["scope"]) == canonical(expected) and record["decision"] == ACCEPT)
    ensure(record["owner"] == "release-maintainer" and record["challenge"] == "completed")
    ensure(record["open_questions"] == [])
    models = [record[k] for k in ROLES]
    ensure(all(isinstance(m, str) and re.fullmatch(r"[a-z0-9][a-z0-9._/-]{2,78}", m) for m in models))
    ensure(models[0] != models[1] and not {"none", "unknown", "placeholder", "pending", "same"} & set(models))
    evidence = record["evidence"]
    ensure(isinstance(evidence, dict) and set(evidence) == set(EVIDENCE) and len(set(evidence.values())) == len(EVIDENCE))
    ensure(all(re.fullmatch("[a-f0-9]{64}", h) and h != sha256(b"").hexdigest() for h in evidence.values()))
    reviewed, accepted, expires = (utc(record[k]) for k in ("reviewed", "accepted", "expires"))
    ensure(reviewed <= accepted <= now < expires <= reviewed + LIFETIME)


def ssh_keygen():
    if os.name == "nt":
        return Path(os.environ["SystemRoot"]) / "System32/OpenSSH/ssh-keygen.exe"
    return Path("/usr/bin/ssh-keygen")


def verify_owner(document, signature, trusted_key, namespace):
    """Verify a detached signature with a caller-selected, policy-specific SSH namespace."""
    ensure(0 < len(document) <= 8192 and 0 < len(signature) <= 2048)
    ensure(isinstance(trusted_key, str) and len(trusted_key) <= 1024)
    ensure(len(trusted_key.strip().splitlines()) == 1)
    parts = trusted_key.strip().split()
    ensure(len(parts) >= 2 and parts[0] == "ssh-ed25519" and len(parts[1]) == 68)
    # Parse the pinned public credential as a key, then serialize only its public form.
    # Neither key comments nor caller-supplied allowed_signers options are trusted.
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    key = serialization.load_ssh_public_key(("ssh-ed25519 " + parts[1]).encode("ascii"))
    ensure(isinstance(key, Ed25519PublicKey))
    line = key.public_bytes(serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH)
    ensure(line == ("ssh-ed25519 " + parts[1]).encode("ascii"))
    public = base64.b64decode(line.split()[1], validate=True)
    with tempfile.TemporaryDirectory() as tmp:
        signers, detached = Path(tmp) / "signers", Path(tmp) / "owner.sig"
        signers.write_bytes(b"release-maintainer " + line + b"\n")
        detached.write_bytes(signature)
        verified = subprocess.run([str(ssh_keygen()), "-Y", "verify", "-n", namespace, "-I", "release-maintainer",
                                   "-f", str(signers), "-s", str(detached)], input=document,
                                  capture_output=True, timeout=10, check=False)
        ensure(verified.returncode == 0)
    return public


def verify(expected, document, signature, trusted_key, now):
    """Trust the configured public key only. This code never loads a private key."""
    ensure(0 < len(document) <= 8192 and 0 < len(signature) <= 2048)
    record = json.loads(document)
    validate(record, expected, now)
    ensure(document == canonical(record))
    public = verify_owner(document, signature, trusted_key, NAMESPACE)
    return {"policy": POLICY, "finding": FINDING, "owner_key_sha256": sha256(public).hexdigest(),
            "decision_sha256": sha256(document).hexdigest(), "expires": record["expires"],
            "reviewer_model": record["reviewer_model"], "evidence": record["evidence"]}


def approval(expected, folder, now):
    """Read a private external packet, or the same public proof from the protected CI configuration."""
    trusted_key = os.environ["BUILD01_OWNER_PUBLIC_KEY"]
    if folder:
        with (folder / "decision.json").open("rb") as stream:
            document = stream.read(8193)
        with (folder / "decision.json.sig").open("rb") as stream:
            signature = stream.read(2049)
    else:
        document = os.environ["BUILD01_SOLO_DECISION"].encode("ascii")
        signature = os.environ["BUILD01_SOLO_SIGNATURE"].encode("ascii")
    proof = verify(expected, document, signature, trusted_key, now)
    if folder:
        for name, expected_hash in proof["evidence"].items():
            with (folder / (name + ".md")).open("rb") as file:
                ensure(file_digest(file, "sha256").hexdigest() == expected_hash)
    return proof


def prepare(args):
    """Assemble an unsigned record after the human has checked the restricted evidence."""
    ensure(args.confirm_closed)
    with args.context.open("rb") as stream:
        scope_record = json.load(stream)
    ensure(scope_record["policy"] == POLICY and scope_record["mode"] in ("source", "release"))
    now = datetime.now(timezone.utc).replace(microsecond=0)
    packet = {"scope": scope_record, "reviewed": args.reviewed, "owner": "release-maintainer",
              "accepted": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "expires": args.expires,
              "decision": ACCEPT, "author_model": args.author_model, "reviewer_model": args.reviewer_model,
              "open_questions": [], "challenge": "completed", "evidence": {}}
    for field in EVIDENCE:
        path = args.evidence / (field + ".md")
        data = path.read_bytes()
        ensure(len(data.strip()) >= 100)
        packet["evidence"][field] = sha256(data).hexdigest()
    validate(packet, scope_record, now)
    with (args.evidence / "decision.json").open("xb") as file:
        file.write(canonical(packet))
    print("UNSIGNED. Inspect the exact decision and evidence before signing.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("context", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--author-model", required=True)
    parser.add_argument("--reviewer-model", required=True)
    parser.add_argument("--reviewed", required=True)
    parser.add_argument("--expires", required=True)
    parser.add_argument("--confirm-closed", action="store_true", required=True)
    prepare(parser.parse_args())
