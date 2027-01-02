"""Opt-in local BUILD-01 standing decisions. Raw alerts and all unrelated holds survive."""

from hashlib import file_digest, sha256
import http.client
import json
import os
from pathlib import Path
import re
import subprocess

if __package__:
    from tools import solo_review as owner
else:
    import solo_review as owner

RULES = Path(__file__).resolve().parents[1] / "security/standing-controls.json"
VERSION = "BUILD-01/standing-controls/v1"
NAMESPACE = "iconevolver-build01-standing-v1"
SQL_HOLD = "desktop dependency review"
ELIGIBLE = {owner.HOLD: "pillow", SQL_HOLD: "sqlite"}
ENDPOINTS = {"pillow": ("pypi.org", "/pypi/pillow/json"),
             "sqlite": ("www.sqlite.org", "/download.html")}
MAX_RESPONSE = 12_000_000
ACT = "I accept the listed residual risk only while all named controls pass and no new stable release exists."
HOLD = "Standing control did not match. Review required."


def check(ok):
    if not ok:
        raise ValueError(HOLD)


def digest(path):
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def latest(component):
    """No redirects, credentials, package uploads, local settings or stale fallback."""
    host, url = ENDPOINTS[component]
    server = http.client.HTTPSConnection(host, timeout=12)
    try:
        server.request("GET", url, headers={"Cache-Control": "no-cache", "Accept-Encoding": "identity"})
        reply = server.getresponse()
        check(reply.status == 200 and not reply.getheader("Content-Encoding"))
        check(reply.getheader("Content-Type", "").partition(";")[0].strip().lower()
              == {"pillow": "application/json", "sqlite": "text/html"}[component])
        expected = reply.length
        data = reply.read(MAX_RESPONSE + 1)
        check(expected is None or len(data) == expected)
        check(0 < len(data) <= MAX_RESPONSE and (reply.length is None or reply.length == 0))
    except http.client.HTTPException as error:
        raise ValueError(HOLD) from error
    finally:
        server.close()
    return released(component, data)


def released(component, data):
    """Require the current non-yanked public release, excluding development snapshots."""
    if component == "pillow":
        from packaging.version import Version

        index = json.loads(data)
        info = index["info"]
        check(info["name"].lower() == "pillow" and info["yanked"] is False)
        versions = []
        check(isinstance(index["releases"], dict))
        for name, files in index["releases"].items():
            check(isinstance(files, list) and all(type(file["yanked"]) is bool for file in files))
            if files and any(file["yanked"] is False for file in files):
                version = Version(name)
                if not version.is_prerelease and not version.is_devrelease:
                    versions.append(version)
        check(versions and Version(info["version"]) == max(versions))
        return info["version"]
    check(component == "sqlite")
    # SQLite publishes PRODUCT CSV rows in its official download index.
    rows = re.findall(r"(?m)^PRODUCT,(\d+\.\d+\.\d+(?:\.\d+)?),([^,\r\n]+),", data.decode("utf8"))
    releases = {v for v, path in rows if re.fullmatch(r"(?:\d{4}/)?sqlite-amalgamation-\d+\.zip", path)}
    check(len(releases) == 1)
    return releases.pop()


def sqlite_findings(scan, pin):
    """Accept only the two reviewed version matches at the one desktop DLL location."""
    selected = {}
    for match in scan["matches"]:
        item, advisory = match["artifact"], match["vulnerability"]
        name = advisory["id"]
        if name not in pin["findings"]:
            check(advisory["severity"].lower() in {"low", "medium", "negligible"})
            continue
        check(name not in selected and advisory["severity"] == "High" and advisory["namespace"] == "nvd:cpe")
        check(item["name"] == pin["component"] and item["version"] == pin["version"])
        check([x["path"] for x in item["locations"]] == [pin["path"]])
        check(match["matchDetails"] and all(d["type"] == "cpe-match" for d in match["matchDetails"]))
        check(advisory["fix"] == {"versions": [], "state": ""} and "FTS5" in advisory["description"].upper())
        check(sha256(advisory["description"].encode()).hexdigest() == pin["findings"][name])
        selected[name] = pin["findings"][name]
    check(len(pin["findings"]) == 2 and selected == pin["findings"])


def pillow_finding(audit, pin):
    check(owner.only_pillow(audit))
    row = next(x for x in audit["dependencies"] if x["vulns"])
    check((pin["component"], pin["version"], pin["id"], pin["alias"]) ==
          (row["name"], row["version"], owner.FINDING, owner.ALIAS))
    check(owner.fingerprint(row) == pin["advisory_sha256"])


def desktop_controls(receipt, evidence, folder):
    """Report facts only after the manifest, frozen archive, isolated probe and smoke checks."""
    check(receipt["mode"] in ("desktop", "release"))
    check(receipt["commands"]["runtime"] == 0 and receipt["pillow_arithmetic_modules"] == "absent")
    check(re.fullmatch("[0-9a-f]{64}", evidence["manifest"]))
    check(evidence["single_sqlite"] is True and evidence["fts5"] == "absent")
    check(re.fullmatch("[0-9a-f]{64}", evidence["sqlite_sha256"]))
    check(receipt["desktop_controls"] == evidence)

    modules = evidence["modules"]
    check(isinstance(modules, list) and modules and all(isinstance(name, str) and name for name in modules))
    check({"fts5", "fts5vocab"}.isdisjoint(name.casefold() for name in modules))
    check(evidence["fts5_compile_option"] is False and evidence["fts5_creation"] == "no such module: fts5")
    if receipt["mode"] == "release":
        result = json.loads((folder / "smoke.json").read_bytes())
        check(result["sha256"] == receipt["zip"] and receipt["commands"]["smoke"] == 0)
        check(result["self-test"]["passed"] is True and result["self-test"]["frozen"] is True)
        check(result["self-test"]["checks"]["pillow_math_excluded"] is True)
        check(all(result["self-test"]["checks"][n] is True for n in ("verified_worker_preview", "internal_image")))


def reviewed_inputs(root, tag):
    # Keep the vulnerable dependency and the control implementation fixed across ordinary app changes.
    files = ["tools/standing_review.py", "tools/security_gate.py", "tools/native_runtime.py",
             "tools/build_portable.py", "tools/solo_review.py", "security/scanners.json"]
    if tag == "pillow":
        import tomllib

        lock = tomllib.loads((root / "uv.lock").read_text("utf8"))
        rows = [row for row in lock["package"] if row["name"] == "pillow"]
        check(len(rows) == 1 and rows[0]["version"] == owner.VERSION and rows[0]["wheels"])
        component = owner.fingerprint(rows[0])
        files += ["packaging/windows_entry.py",
                  "src/iconevolver/clients/windows/thumbnail_job.py",
                  "src/iconevolver/thumbnail_process.py",
                  "src/iconevolver/thumbnail_worker.py",
                  "src/iconevolver/services/thumbnails.py",
                  "src/iconevolver/services/raster.py",
                  "src/iconevolver/services/local_raster.py",
                  "tests/test_thumbnail_worker.py",
                  "tests/test_local_raster.py"]
        for folder in ("src", "tools", "packaging"):
            for p in (root / folder).rglob("*.py"):
                if p.relative_to(root).as_posix() not in files:
                    check(not re.search(rb"(?i)imagemath|_imagingmath", p.read_bytes()))
    else:
        check(tag == "sqlite")
        component = digest(root / "tools/native-sources.json")
    return owner.fingerprint({"dependency": component, "checks": {name: digest(root / name) for name in files}})


def scope_for(tag, policy, inputs):
    return {"policy": policy["policy"], "component": tag, "pin": policy[tag],
            "control_sha256": inputs, "owner": "release-maintainer", "decision": ACT,
            "trigger": "Stop on new stable release, fix, changed finding, scope change or failed control.",
            "basis": ("No ImageMath usage in app; full Python still contains affected code. "
                      "Require isolated decode tests and missing frozen arithmetic modules."
                      if tag == "pillow" else
                      "Desktop SQLite only. Both findings require the absent FTS5 module. "
                      "Require a single reviewed DLL and fresh native feature tests.")}


def signed_decision(folder, tag, expected):
    """Never sign automatically. Compare the signed bytes with the reconstructed scope."""
    path = folder / (tag + ".json")
    document = owner.canonical(expected)
    with path.open("rb") as raw:
        check(raw.read(8193) == document)
    trusted = os.environ["BUILD01_OWNER_PUBLIC_KEY"]
    with path.with_suffix(".json.sig").open("rb") as detached:
        public = owner.verify_owner(document, detached.read(2049), trusted, NAMESPACE)
    return {"owner_sha256": sha256(public).hexdigest(), "scope_sha256": sha256(document).hexdigest()}


def decoder_tests(xml):
    """Require actual passing safety tests, not merely a zero pytest exit."""
    from defusedxml.ElementTree import parse

    cases = parse(xml).findall(".//testcase")
    required = {
        "test_integer_tiff_rejected_at_image_boundaries",
        "test_local_worker_failure_releases_editor_and_next_photo_loads",
        "test_memory_budget_and_job_failure_are_closed",
        "test_over_byte_limit_rejected_locally_for_file_and_saved_draft",
        "test_rejects_excess_pixels_and_recovers",
        "test_timeout_covers_blocked_input_and_output_then_reaps_worker",
        "test_worker_failure_or_excess_output_then_next_image",
    }
    passed = set()
    for case in cases:
        module = case.get("classname", "").split(".")[-1]
        if module in {"test_local_raster", "test_thumbnail_worker"}:
            check(not any(case.find(tag) is not None for tag in ("skipped", "failure", "error")))
            passed.add(case.attrib["name"].split("[", 1)[0])
    check(required <= passed)


def sqlite_code(binary):
    """Bind every section except the linker's non-executable build ID in the pinned Windows x64 DLL."""
    import pefile

    hashes = {}
    with pefile.PE(str(binary), fast_load=True) as pe:
        check(pe.FILE_HEADER.Machine == 0x8664 and pe.is_dll())
        check(len(pe.sections) == pe.FILE_HEADER.NumberOfSections)
        check(sum(x.Name.rstrip(b"\x00") == b".buildid" for x in pe.sections) <= 1)
        for section in pe.sections:
            name = section.Name.rstrip(b"\0").decode("ascii")
            check(name not in hashes and name != "")
            if name == ".buildid":
                check(not section.Characteristics & 0xA0000020)
                continue
            blob = section.get_data()
            check(len(blob) == section.SizeOfRawData)
            hashes[name] = [section.VirtualAddress, section.Misc_VirtualSize,
                            section.Characteristics, sha256(blob).hexdigest()]
    check(".text" in hashes and ".rdata" in hashes)
    return owner.fingerprint(hashes)


def check_checkout(root, commit):
    check(not subprocess.check_output(["git", "status", "--porcelain"], cwd=root))
    check(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip() == commit)


def evaluate(gate, folder):
    """One failed control or additional hold rejects the entire decision."""
    r = gate.receipt
    r["checking"] = "eligibility"
    mode = r["mode"]
    check(mode in ("desktop", "source", "release"))
    check(gate.holds and len(gate.holds) == len(set(gate.holds)) and set(gate.holds) <= ELIGIBLE.keys())
    root = RULES.parents[1]
    check_checkout(root, r["commit"])
    policy = json.loads(RULES.read_bytes())
    check(r["tree"] == subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], cwd=root, text=True).strip())
    check(policy["policy"] == VERSION)
    check(all(type(code) is int for code in r["commands"].values()))
    check(set(gate.diagnostics) == ({"bandit", "shell"} if mode in ("source", "release") else set()))
    check(mode != "source" or gate.holds == [owner.HOLD])
    check(mode != "desktop" or gate.holds == [SQL_HOLD])
    check(not any(report["blocking"] for report in gate.diagnostics.values()))
    if mode in ("source", "release"):
        has_pillow = owner.HOLD in gate.holds
        owner.completed_checks(r, gate.diagnostics, audit_exit=int(has_pillow))
        if has_pillow:
            check(gate.solo_scope is not None)
            pillow_finding(gate.solo_scope[0], policy["pillow"])
            check(gate.solo_scope[1] == digest(root / "uv.lock"))
            r["checking"] = "Pillow isolation tests"
            decoder_tests(gate.out / "isolation.xml")
            r["isolation_tests"] = "passed"
    if mode in ("desktop", "release"):
        r["checking"] = "desktop payload"
        desktop_controls(r, gate.package_controls, gate.out)
        if mode == "desktop":
            check(set(r["commands"]) == {"runtime", "desktop-inventory", "desktop-advisories",
                                          "cyclonedx-advisories", "cargo-advisories"})
            check(all(code == 0 for code in r["commands"].values()))
        if SQL_HOLD in gate.holds:
            r["checking"] = "SQLite FTS5 scope"
            raw = (gate.out / "desktop.grype.json").read_bytes()
            check(sha256(raw).hexdigest() == gate.desktop_report)
            scan = json.loads(raw)
            sqlite_findings(scan, policy["sqlite"])
            check(gate.package_controls["sqlite_version"] == policy["sqlite"]["version"])
            check(gate.package_controls["code_sha256"] == policy["sqlite"]["code_sha256"])
    results = {}
    pending = {}
    for hold in gate.holds:
        tag = ELIGIBLE[hold]
        r["checking"] = tag + " controls"
        pending[tag] = scope_for(tag, policy, reviewed_inputs(root, tag))
        (gate.out / (tag + ".request.json")).write_bytes(owner.canonical(pending[tag]))
    for tag, expected in pending.items():
        r["checking"] = tag + " release index"
        pin = policy[tag]
        current = latest(tag)
        r.setdefault("release_checks", {})[tag] = current
        check(current == pin["version"])
        r["checking"] = tag + " owner signature"
        results[tag] = signed_decision(folder, tag, expected)
    check_checkout(root, r["commit"])
    r.pop("checking", None)
    return results
