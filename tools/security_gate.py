"""BUILD-01. Keep all diagnostics in an ignored, access-controlled workspace."""
import argparse
from datetime import datetime, timezone
from hashlib import file_digest, sha256
import json
from importlib import metadata
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib
from zipfile import ZipFile

if __name__ == "__main__":
    import solo_review
    import standing_review
else:
    from tools import solo_review, standing_review

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "security"
KIT = ROOT / "build/build01-tools"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    with path.open("rb") as stream:
        return json.load(stream)


def save(path, record):
    path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", "utf8")


def digest(path):
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode().strip()


def dependencies(lock):
    pins = {}
    for item in tomllib.loads(lock.read_text("utf8"))["package"]:
        if item.get("source", {}).get("virtual") == "." and item["name"] == "iconevolver":
            continue
        require(item["source"] == {"registry": "https://pypi.org/simple"}, "Unreviewed dependency source")
        require(item["name"] not in pins and item.get("wheels"), "Ambiguous or incomplete pin")
        for artifact in [*item["wheels"], *([item["sdist"]] if item.get("sdist") else [])]:
            require(artifact["hash"].startswith("sha256:") and len(artifact["hash"]) == 71,
                    "Missing SHA-256 in lock")
        pins[item["name"]] = item["version"]
    require(pins and "pillow" in pins and "pyinstaller" in pins, "Lock coverage")
    return pins


def audit(result, pins):
    rows = result["dependencies"]
    require(len(rows) == len(pins) and {r["name"]: r["version"] for r in rows} == pins,
            "Missing Python audit coverage")
    require(all("skip_reason" not in r and isinstance(r["vulns"], list) for r in rows),
            "Python advisory lookup skipped")
    return {v["id"] for r in rows for v in r["vulns"]}


def sarif(report):
    run, = report["runs"]
    require(not run.get("invocations") or all(r["executionSuccessful"] for r in run["invocations"]),
            "CodeQL invocation failed")
    rules = {r["id"]: r["properties"] for part in [run["tool"]["driver"], *run["tool"].get("extensions", [])]
             for r in part.get("rules", [])}
    require(rules and any("security" in r.get("tags", []) for r in rules.values()), "Missing security suite")
    alerts = []
    for result in run["results"]:
        rule = rules[result["ruleId"]]
        if "security" in rule.get("tags", []) or result.get("level") == "error":
            alerts.append(result["ruleId"])
    return alerts


def verify_feed(built, now):
    """A valid database can still predate a recently disclosed vulnerability."""
    published = datetime.fromisoformat(built.replace("Z", "+00:00"))
    age = (now - published).total_seconds()
    require(-300 <= age <= 120 * 3600, "Stale or future scanner feed")


def verify_host(document, now):
    require(document["bomFormat"] == "CycloneDX", "Use a CycloneDX host export")
    observed = datetime.fromisoformat(document["metadata"]["timestamp"].replace("Z", "+00:00"))
    require(0 <= (now - observed).total_seconds() <= 86400, "Fresh installed inventory required")
    types = set()
    for component in document["components"]:
        purl = component.get("purl", "")
        if purl.startswith(("pkg:deb/", "pkg:pypi/")):
            require(component["name"] and component["version"], "Missing runtime component identity")
            types.add(purl.split("/")[0])
    require({"pkg:deb", "pkg:pypi"} <= types, "Need installed OS and Python inventory")


def check_grype(data):
    require(data["source"] and data["descriptor"]["db"]["status"]["valid"] is True, "Invalid scanner DB")
    matches = data["matches"]
    require(isinstance(matches, list), "Incomplete advisory scan")
    return {m["vulnerability"]["id"] for m in matches
            if m["vulnerability"]["severity"].lower() in {"high", "critical", "unknown"}}


def manifest(bundle):
    expected = read(bundle / "FILES.sha256.json")
    actual = {p.relative_to(bundle).as_posix(): digest(p) for p in bundle.rglob("*")
              if p.is_file() and p != bundle / "FILES.sha256.json"}
    require(expected == actual and "SBOM.cdx.json" in actual, "Candidate files or SBOM changed")
    return actual | {"FILES.sha256.json": digest(bundle / "FILES.sha256.json")}


# Pin the full DER subject of the valid, timestamped desktop signature in the
# verified v0.7.14 GitHub ZIP. Microsoft signs the reserved Store GUID separately.
# Renewing the leaf is fine. A different legal identity requires a fresh review.
DESKTOP_SUBJECT_SHA256 = "8b0c7912fc7324cd2df85e9bae8adfc0271dc0144b1c2d6131efe169740ffc0d"


def verify_archive(path, files, prefix="", *, store=False):
    """Every payload member must match the approved bytes including the EXE."""
    if store:
        # MakeAppx uses URI spellings in the ZIP directory and logical paths in
        # the block map. Derive names only from the trusted payload inventory.
        # Never decode an archive-provided path or accept alternative spellings.
        encoded = {}
        for logical, expected_hash in files.items():
            require("%" not in logical, "Ambiguous percent in Store input")
            member_name = logical.replace("+", "%2B").replace(" ", "%20")
            require(member_name not in encoded, "Ambiguous Store filename")
            encoded[member_name] = expected_hash
        files = encoded
    with ZipFile(path) as package:
        seen = set()
        for member in package.infolist():
            name = member.filename.replace("\\", "/")
            require(name.startswith(prefix) and ".." not in name.split("/"), "Invalid member path")
            key = name[len(prefix):]
            if member.is_dir():
                continue
            require(key.casefold() not in seen, "Duplicate archive member")
            seen.add(key.casefold())
            if store and key in {"AppxBlockMap.xml", "[Content_Types].xml", "AppxSignature.p7x",
                                 "AppxMetadata/CodeIntegrity.cat"}:
                continue
            require(key in files, "Unexpected archive member")
            with package.open(member) as entry:
                require(file_digest(entry, "sha256").hexdigest() == files[key], "Repackaged bytes differ")
        require(all(key.casefold() in seen for key in files), "Incomplete payload")


class Gate:
    def __init__(self, output):
        self.out = output
        output.mkdir(parents=True, exist_ok=False)
        self.env = dict(os.environ, PIP_AUDIT_PROGRESS_SPINNER="off", PIP_DISABLE_PIP_VERSION_CHECK="1", PYTHONPATH="", PYTHONDONTWRITEBYTECODE="1",
                        SYFT_CHECK_FOR_APP_UPDATE="false", GRYPE_CHECK_FOR_APP_UPDATE="false",
                        GRYPE_DB_VALIDATE_AGE="true", GRYPE_DB_AUTO_UPDATE="false",
                        GRYPE_DB_MAX_ALLOWED_BUILT_AGE="120h", GRYPE_EXTERNAL_SOURCES_ENABLE="false")
        self.holds = []
        self.solo_scope = None
        self.diagnostics = {}
        self.package_controls = {}
        self.desktop_report = None
        self.standing = None
        self.receipt = {"commit": git("rev-parse", "HEAD"), "tree": git("rev-parse", "HEAD^{tree}"),
                        "started": datetime.now(timezone.utc).isoformat(), "commands": {},
                        "tools": read(POLICY / "scanners.json"), "decision": "HOLD"}
        self.persist()

    def persist(self):
        save(self.out / "decision.json", self.receipt)

    def run(self, tag, command, *, exits=(0,), output=None, env=None, cwd=ROOT):
        print("BUILD-01 running " + tag, flush=True)
        with (self.out / (tag + ".log")).open("xb") as log:
            if output is None:
                result = subprocess.run(command, cwd=cwd, stdout=log, stderr=log, env=env or self.env)
            else:
                with output.open("xb") as report:
                    result = subprocess.run(command, cwd=cwd, stdout=report, stderr=log, env=env or self.env)
        self.receipt["commands"][tag] = result.returncode
        self.persist()
        require(result.returncode in exits, "Tool failed: " + tag)
        return result.returncode

    def inventory(self, label, target):
        sbom = self.out / (label + ".syft.json")
        self.run(label + "-inventory", [KIT / "syft/syft.exe", "scan", "dir:" + str(target),
                                      "-q", "-o", "syft-json=" + str(sbom)])
        packages = read(sbom)["artifacts"]
        require(packages, "Empty inventory")
        self.receipt[label + "_components"] = len(packages)
        self.grype(label, sbom)
        return packages

    def grype(self, label, sbom, *extra):
        path = self.out / (label + ".grype.json")
        self.run(label + "-advisories", [KIT / "grype/grype.exe", "sbom:" + str(sbom), "-q",
                                         *extra, "-o", "json", "--file", path])
        raw = path.read_bytes()
        data = json.loads(raw)
        alerts = check_grype(data)
        if label == "desktop":
            self.desktop_report = sha256(raw).hexdigest()
        self.receipt[label + "_feed"] = data["descriptor"]["db"]["status"]["built"]
        verify_feed(self.receipt[label + "_feed"], datetime.now(timezone.utc))
        if alerts:
            self.holds.append(label + " dependency review")

    def record_scan(self, name, exit_code, report, root, files):
        inputs = {p.resolve(): p.relative_to(root).as_posix() for p in files}
        result = solo_review.diagnostic_summary(name, exit_code, read(report), inputs)
        self.diagnostics[name] = result
        self.receipt["diagnostics"] = self.diagnostics
        self.persist()
        if result["blocking"]:
            self.holds.append({"bandit": "Bandit", "shell": "ShellCheck"}[name])

    def source(self, tree):
        files = list(tree.rglob("*"))
        python = [p for p in files if p.suffix == ".py"]
        leaks = self.out / "secrets.json"
        self.run("secrets", [KIT / "leaks/gitleaks.exe", "dir", tree, "--redact=100", "--no-banner",
                             "--report-format=json", "--report-path", leaks], exits=(0, 1))
        require(read(leaks) == [], "Secret finding")
        isolated = dict(self.env, PYTHONPATH=str(KIT / "python"))
        bandit = self.out / "bandit.json"
        bandit_exit = self.run("bandit", [sys.executable, "-m", "bandit", "-r", tree, "-f", "json", "-o", bandit],
                               exits=(0, 1), env=isolated)
        self.record_scan("bandit", bandit_exit, bandit, tree, python)
        pins = dependencies(tree / "uv.lock")
        requirements = self.out / "pins.txt"
        requirements.write_text("".join(f"{k}=={v}\n" for k, v in sorted(pins.items())), "utf8")
        audit_file = self.out / "pypi.json"
        exit_code = self.run("pip-audit", [sys.executable, "-m", "pip_audit", "-r", requirements, "--no-deps",
                             "--disable-pip", "--strict", "-f", "json", "-o", audit_file], exits=(0, 1), env=isolated)
        report = read(audit_file)
        findings = audit(report, pins)
        require(bool(exit_code) == bool(findings), "Ambiguous audit exit")
        if findings:
            self.holds.append(solo_review.HOLD)
            if solo_review.only_pillow(report):
                # Keep the scanner hold. Only finish() can verify an owner decision.
                installed = sorted((p.metadata["Name"].lower(), p.version) for p in metadata.distributions())
                self.solo_scope = (report, digest(tree / "uv.lock"), solo_review.fingerprint(
                    [sys.platform, list(sys.version_info[:3]), installed]))
        packages = self.inventory("source", tree)
        require(set(pins) <= {p["name"].lower() for p in packages}, "Incomplete Python SBOM")
        self.scripts(tree, files)
        for language, ext in (("python", ".py"), ("javascript", ".js")):
            self.codeql(tree, language, [p for p in files if p.suffix == ext])

    def tests(self, tree):
        # Report policy independently of pytest. An interrupted test process
        # must not conceal an earlier review or expose a private scanner log.
        self.receipt["holds"] = list(self.holds)
        self.persist()
        print("BUILD-01 pending reviews: " + str(len(self.holds)) +
              " | Python advisory: " + ("HOLD" if "Python advisory review" in self.holds else "clear"),
              flush=True)
        for name in ("local", "roaming"):
            (self.out / name).mkdir()
        try:
            xml = ["--junitxml", self.out / "isolation.xml"] if self.standing is not None else []
            self.run("tests", [sys.executable, "-m", "pytest", "-q", "--tb=short", *xml,
                               "--basetemp", self.out / "temp"], cwd=tree,
                     env=dict(self.env, LOCALAPPDATA=str(self.out / "local"), APPDATA=str(self.out / "roaming"),
                              ICONEVOLVER_TEST_TK="1", ICONPRESS_TEST_TK="1"))
        finally:
            code = self.receipt["commands"].get("tests")
            if code == 0:
                print("BUILD-01 pytest PASS", flush=True)
            else:
                print("BUILD-01 pytest HOLD | exit " + str(code), flush=True)
                self.report_failed_modules(tree)

    def report_failed_modules(self, tree):
        """Report only opaque IDs matching tracked test modules, never captured text."""
        log = self.out / "tests.log"
        if not log.exists():
            return
        modules = {p.relative_to(tree).as_posix() for p in (tree / "tests").rglob("test_*.py")}
        failed = set()
        locations = set()
        with log.open(encoding="utf8", errors="replace") as stream:
            for line in stream:
                # pytest short tracebacks use a relative source location. A
                # public marker must never include paths, parameters or messages.
                source, _, rest = line.strip().replace("\\", "/").partition(":")
                number = rest.partition(":")[0]
                if source in modules and number.isascii() and number.isdecimal() and len(number) <= 5:
                    locations.add((sha256(source.encode()).hexdigest()[:12], int(number)))
                if line.startswith(("FAILED ", "ERROR ")):
                    module = line.split(" ", 1)[1].split("::", 1)[0].strip().replace("\\", "/")
                    if module in modules:
                        failed.add(sha256(module.encode()).hexdigest()[:12])
        if failed:
            print("BUILD-01 test module IDs: " + " ".join(sorted(failed)), flush=True)
        for token, number in sorted(locations):
            if token in failed:
                print(f"BUILD-01 test location: {token}:{number}", flush=True)

    def scripts(self, tree, files):
        shells = [f for f in files if f.suffix == ".sh"]
        powershell = [f for f in files if f.suffix in (".ps1", ".psm1")]
        require(shells and powershell, "Script coverage missing")
        # Windows autocrlf can turn deployed LF scripts into invalid shell
        # on disk. Analyze Git bytes and refuse to normalize a real CRLF blob.
        script_dir = self.out / "shell-input"
        for i, file in enumerate(shells):
            rel = file.relative_to(tree)
            canonical = subprocess.check_output(["git", "show", "HEAD:" + rel.as_posix()], cwd=ROOT)
            require(file.read_bytes().replace(b"\r\n", b"\n") == canonical, "Shell input differs from HEAD")
            target = script_dir / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(canonical)
            shells[i] = target
        shell = self.out / "shell.json"
        shell_exit = self.run("shell", [KIT / "shellcheck/shellcheck.exe", "--format=json", *shells],
                              exits=(0, 1), output=shell)
        self.record_scan("shell", shell_exit, shell, script_dir, shells)
        script = """$ErrorActionPreference = 'Stop'
Import-Module $env:BUILD01_PSSA
$results = foreach ($item in (Get-Content -Raw $env:BUILD01_SCRIPTS | ConvertFrom-Json)) {
    Invoke-ScriptAnalyzer -Path $item
}
ConvertTo-Json -InputObject @($results | Select-Object RuleName,Severity,Line,ScriptName) -Depth 3
"""
        paths = self.out / "scripts.json"
        save(paths, list(map(str, powershell)))
        ps = self.out / "powershell.json"
        self.run("powershell", ["pwsh", "-NoProfile", "-NonInteractive", "-Command", script],
                 env=dict(self.env, BUILD01_PSSA=str(KIT / "PSScriptAnalyzer/PSScriptAnalyzer.psd1"),
                          BUILD01_SCRIPTS=str(paths)), output=ps)
        if any(str(i["Severity"]).lower() in {"2", "error", "parseerror", "3"} for i in read(ps)):
            self.holds.append("PSScriptAnalyzer")

    def codeql(self, tree, language, sources):
        ql = KIT / "ql/codeql/codeql.exe"
        db = self.out / ("db-" + language)
        result = self.out / (language + ".sarif")
        suite = language + "-security-and-quality.qls"
        limits = ["--threads=2", "--ram=2600"]
        self.run(language + "-extract", [ql, "database", "create", db, "--language=" + language,
                 "--source-root=" + str(tree), "--build-mode=none", "--logdir=" + str(self.out / (language + "-extraction")), *limits], cwd=tree)
        self.run(language + "-analyze", [ql, "database", "analyze", db, suite, "--no-download", "--logdir=" + str(self.out / (language + "-queries")),
                 "--format=sarifv2.1.0", "--output=" + str(result), *limits], cwd=tree)
        report = read(result)
        require(sources, "Language missing")
        with ZipFile(db / "src.zip") as archive:
            names = {name.replace("\\", "/").lower() for name in archive.namelist()}
            for source in sources:
                suffix = "/" + source.relative_to(tree).as_posix().lower()
                require(any(("/" + name).endswith(suffix) for name in names), "CodeQL extraction gap")
        self.receipt[language] = {"suite": suite, "files": len(sources)}
        if sarif(report):
            self.holds.append("CodeQL " + language)

    def standing_decision(self, folder, now):
        try:
            decisions = standing_review.evaluate(self, folder)
        except (ValueError, SyntaxError, KeyError, TypeError, OSError, subprocess.SubprocessError, ImportError,
                RecursionError, OverflowError, IndexError, AttributeError):
            # Only the named policy step is public. Keep input bytes and credentials private.
            self.receipt["standing_hold"] = self.receipt.pop("checking", "eligibility")
            print("BUILD-01 standing review HOLD | " + self.receipt["standing_hold"], flush=True)
        else:
            self.receipt["standing_review"] = {
                "policy": standing_review.VERSION, "rechecked": now.isoformat(), "approvals": decisions,
            }
            self.receipt["decision"] = "PASS WITH EXCEPTION"

    def finish(self, solo_folder=None):
        # Only after all other checks. A signed exception never removes raw findings.
        now = datetime.now(timezone.utc)
        self.receipt["finished"] = now.isoformat()
        self.receipt["holds"] = list(self.holds)
        self.receipt["decision"] = "HOLD" if self.holds else "PASS"
        if self.standing is not None and self.holds:
            self.standing_decision(self.standing, now)
        elif self.holds == [solo_review.HOLD] and self.solo_scope is not None:
            context = solo_review.scope(self.receipt, *self.solo_scope, diagnostics=self.diagnostics)
            save(self.out / "solo-context.json", context)
            try:
                proof = solo_review.approval(context, solo_folder, now)
            except (KeyError, ValueError, TypeError, OSError, subprocess.SubprocessError, OverflowError, RecursionError):
                print("BUILD-01 needs a current, owner-signed decision for this scope.", flush=True)
            else:
                self.receipt["solo_review"] = proof
                self.receipt["decision"] = "PASS WITH EXCEPTION"
        self.receipt["reports"] = {f.name: digest(f) for f in self.out.iterdir()
                                   if f.is_file() and f.name != "decision.json"}
        self.persist()
        print("BUILD-01 " + self.receipt["decision"] + " | " + ", ".join(self.holds), flush=True)
        require(self.receipt["decision"] != "HOLD", "Review required")

    def candidate(self, bundle, archive, msix):
        require(not git("status", "--porcelain"), "A clean commit is required for a release")
        files = manifest(bundle)
        info = read(bundle / "BUILD-INFO.json")
        require(not info["onefile"] and not info["source_tree_dirty"] and
                info["source_commit"] == self.receipt["commit"], "Unattested or unsupported candidate")
        for filename, digest_value in info["source_files_sha256"].items():
            require(digest(ROOT / filename) == digest_value, "Build input changed")
        require(info["source_files_sha256"], "Missing build evidence")
        require(archive.with_suffix(".zip.sha256").read_text().split()[0] == digest(archive), "Archive digest")
        verify_archive(archive, files, bundle.name + "/")
        require(files[bundle.name + ".exe"], "Missing executable")
        if msix:
            require(msix.is_file(), "Missing Store package")
            # Regenerate the expected assets independently of the submitted archive.
            from io import BytesIO
            from PIL import Image

            extra = {}
            with Image.open(ROOT / "packaging/iconevolver.ico") as icon:
                for filename, size in (("StoreLogo.png", 50), ("Square44x44Logo.png", 44),
                                       ("Square150x150Logo.png", 150)):
                    png = BytesIO()
                    icon.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS).save(png, "PNG")
                    extra["Assets/" + filename] = sha256(png.getvalue()).hexdigest()
            extra["AppxManifest.xml"] = digest(ROOT / "packaging/msix/AppxManifest.xml")
            verify_archive(msix, files | extra, store=True)
            self.receipt["msix"] = digest(msix)
        self.receipt["zip"] = digest(archive)
        self.receipt["exe"] = files[bundle.name + ".exe"]
        self.receipt["sbom"] = files["SBOM.cdx.json"]
        self.run("authenticode", ["pwsh", "-NoProfile", "-NonInteractive", "-Command",
                 """$ErrorActionPreference = 'Stop'
$s = Get-AuthenticodeSignature -LiteralPath $env:BUILD01_EXE
if ($s.Status -ne 'Valid' -or !$s.TimeStamperCertificate -or !$s.SignerCertificate -or
    [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($s.SignerCertificate.SubjectName.RawData)) -ne $env:BUILD01_SIGNER_ID) {
    throw 'Verify publisher, chain and timestamp'
}
$s.SignerCertificate.Thumbprint; $s.TimeStamperCertificate.Thumbprint"""],
                 env=dict(self.env, BUILD01_EXE=str(bundle / (bundle.name + ".exe")),
                          BUILD01_SIGNER_ID=DESKTOP_SUBJECT_SHA256))
        from importlib.util import module_from_spec, spec_from_file_location

        spec = spec_from_file_location("candidate_version", ROOT / "src/iconevolver/version.py")
        version = module_from_spec(spec)
        spec.loader.exec_module(version)
        require(bundle == ROOT / "dist" / version.RELEASE_NAME and
                archive == bundle.with_name(bundle.name + "-windows-x64.zip"),
                "Smoke verification must use this exact ZIP")
        self.run("smoke", [sys.executable, ROOT / "tools/verify_portable.py", "--report", self.out / "smoke.json"])
        smoke = read(self.out / "smoke.json")
        require(smoke["sha256"] == self.receipt["zip"] and smoke["self-test"]["passed"] is True,
                "Missing packaged checks")
        self.desktop(bundle)
        if msix:
            require(self.receipt["msix"] == digest(msix), "Store package changed during review")
        require(self.receipt["zip"] == digest(archive) and files == manifest(bundle), "Candidate changed during scan")

    def desktop(self, bundle):
        if __name__ == "__main__":
            from native_runtime import TARGETS, inspect_frozen
        else:
            from tools.native_runtime import TARGETS, inspect_frozen
        internal = bundle / "_internal"
        initial = manifest(bundle)
        info = read(bundle / "BUILD-INFO.json")
        actual = [p for p in bundle.rglob("*") if p.name.lower() in TARGETS]
        require(len(actual) == 2 and set(info["native"]) == set(TARGETS), "Incomplete native evidence")
        for name, version in TARGETS.items():
            binary = internal / name
            require(info["native"][name] == {"version": version, "sha256": digest(binary)}, "Unknown native DLL")
        inspect_frozen(bundle, bundle.name)
        self.receipt["pillow_arithmetic_modules"] = "absent"
        self.run("runtime", [sys.executable, "-I", ROOT / "tools/native_runtime.py", internal])
        components = read(bundle / "SBOM.cdx.json")["components"]
        evidence = {c["bom-ref"]: c for c in components}
        for p in internal.rglob("*"):
            if p.suffix.lower() in (".dll", ".pyd"):
                require({"alg": "SHA-256", "content": digest(p)} in
                        evidence[p.relative_to(bundle).as_posix()]["hashes"], "SBOM binary missing")
        self.grype("cyclonedx", bundle / "SBOM.cdx.json")
        inventory = self.inventory("desktop", bundle)
        names = {i["name"].lower() for i in inventory}
        require(any("sqlite" in n for n in names) and any("zlib" in n for n in names)
                and any("python" in n for n in names), "Native detection gap")
        # Some embedded extension wheels retain an independent Cargo inventory.
        embedded = []
        for path in internal.rglob("*.cyclonedx.json"):
            for item in read(path)["components"]:
                if item.get("purl", "").startswith("pkg:cargo/"):
                    embedded.append(item)
        require(embedded, "Missing embedded Cargo inventory")
        cargo = self.out / "cargo.cdx.json"
        save(cargo, {"bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1, "components": embedded})
        self.grype("cargo", cargo)
        if self.standing is not None:
            require(manifest(bundle) == initial, "Candidate changed during desktop inspection")
            sql = internal / "sqlite3.dll"
            runtime = read(self.out / "runtime.log")
            require(runtime["sqlite_sha256"] == digest(sql) and
                    runtime["sqlite_version"] == TARGETS["sqlite3.dll"], "Unexpected runtime identity")
            self.package_controls = {
                **runtime, "manifest": digest(bundle / "FILES.sha256.json"),
                "single_sqlite": True, "code_sha256": standing_review.sqlite_code(sql),
            }
            self.receipt["desktop_controls"] = self.package_controls

    def host(self, inventory, distro):
        require(distro.startswith("ubuntu:") and distro[7:].replace(".", "").isdigit(), "Ubuntu release required")
        verify_host(read(inventory), datetime.now(timezone.utc))
        self.receipt["host_inventory"] = digest(inventory)
        self.grype("host", inventory, "--distro", distro)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("source", "release", "desktop", "host"))
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--msix", type=Path)
    parser.add_argument("--inventory", type=Path)
    parser.add_argument("--distro")
    parser.add_argument("--solo", type=Path, help="External owner decision directory (source or release only)")
    parser.add_argument("--standing", type=Path, default=os.getenv("BUILD01_STANDING_DIR") or None,
                        help="Local standing decision folder. Missing signatures keep HOLD.")
    args = parser.parse_args()
    require(not args.solo or args.mode in ("source", "release"), "Invalid decision scope")
    run = ROOT / "build/build01-private" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    require(not args.standing or (args.mode in ("desktop", "source", "release") and not args.solo),
            "Standing decisions are local desktop, source or release only. Select one procedure.")
    gate = Gate(run)
    if args.standing:
        require(not git("status", "--porcelain") and Path(git("rev-parse", "--show-toplevel")).resolve() == ROOT,
                "Standing decisions require a clean checkout")
        gate.standing = args.standing.resolve()
        require(not gate.standing.is_relative_to(ROOT), "Use a private owner folder outside the checkout")
    print("BUILD-01 " + args.mode + " " + gate.receipt["commit"] + " " + run.name, flush=True)
    gate.receipt["mode"] = args.mode
    gate.persist()
    if args.mode in ("source", "release"):
        require(not git("status", "--porcelain") and Path(git("rev-parse", "--show-toplevel")).resolve() == ROOT,
                "Use a clean isolated checkout")
        gate.run("lock", ["uv", "lock", "--check", "--offline"])
        tree = run / "source"
        for filename in git("ls-files", "-z").rstrip("\0").split("\0"):
            file = ROOT / filename
            require(file.is_file() and not file.is_symlink(), "Unsupported checkout entry")
            (tree / filename).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(file, tree / filename)
        gate.source(tree)
        gate.tests(tree)
        print("BUILD-01 checking source integrity", flush=True)
        require(not git("status", "--porcelain") and git("rev-parse", "HEAD") == gate.receipt["commit"],
                "Sources changed during review")
    if args.mode == "release":
        require(args.bundle and args.archive, "Release requires a verified ZIP and bundle")
        gate.candidate(args.bundle.resolve(), args.archive.resolve(), args.msix)
    if args.mode == "desktop":
        gate.desktop(args.bundle.resolve())
    if args.mode == "host":
        gate.host(args.inventory.resolve(), args.distro)
    gate.finish(args.solo)
    print("BUILD-01 " + gate.receipt["decision"] + " " + gate.receipt["commit"])


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("BUILD-01 HOLD. Check the preceding step and restricted evidence.", file=sys.stderr)
        # Never echo scanner output, user filenames or exception contents to CI.
        sys.exit(1)
