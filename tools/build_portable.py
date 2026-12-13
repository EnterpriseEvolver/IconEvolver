"""Build a private versioned Windows folder/ZIP; never publish or overwrite a release.

Run with the locked build group in an isolated environment (see docs/PACKAGING.md).
"""

from datetime import datetime, timezone
from hashlib import sha256
import importlib.metadata as metadata
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from iconpress.version import MILESTONE, RELEASE_NAME, VERSION


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def main():
    if sys.platform != "win32":
        raise SystemExit("Build on Windows; cross-compilation is not supported.")
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    if project["project"]["version"] != VERSION:
        raise SystemExit("Version mismatch between pyproject.toml and version.py")
    dist = ROOT / "dist"
    bundle = dist / RELEASE_NAME
    archive = dist / f"{RELEASE_NAME}-windows-x64.zip"
    if bundle.exists() or archive.exists():
        raise SystemExit("This release already exists. Preserve it or explicitly move it before rebuilding.")
    work = ROOT / "build" / RELEASE_NAME
    work.mkdir(parents=True, exist_ok=True)
    version_file = work / "windows-version.txt"
    parts = tuple(map(int, VERSION.split("."))) + (0,)
    version_file.write_text(f'''VSVersionInfo(
      ffi=FixedFileInfo(filevers={parts!r}, prodvers={parts!r}, mask=0x3f, flags=0,
                       OS=0x40004, fileType=0x1, subtype=0, date=(0, 0)),
      kids=[StringFileInfo([StringTable('040904B0', [
        StringStruct('FileDescription', 'IconPress {MILESTONE} License Advisor'),
        StringStruct('FileVersion', '{VERSION}'),
        StringStruct('ProductName', 'IconPress'),
        StringStruct('ProductVersion', '{VERSION}-{MILESTONE}'),
        StringStruct('OriginalFilename', '{RELEASE_NAME}.exe')])]),
        VarFileInfo([VarStruct('Translation', [1033, 1200])])])''', encoding="utf-8")
    command = [sys.executable, "-m", "PyInstaller", "--onedir", "--windowed", "--noupx",
               "--name", RELEASE_NAME, "--paths", str(ROOT / "src"),
               "--distpath", str(dist), "--workpath", str(work / "pyinstaller"),
               "--specpath", str(work), "--version-file", str(version_file),
               "--add-data", f"{ROOT / 'policy' / 'license_rules.v0.1.0.json'}:policy",
               str(ROOT / "packaging" / "windows_entry.py")]
    subprocess.run(command, cwd=ROOT, check=True)
    shutil.copy2(ROOT / "packaging" / "PORTABLE_README.txt", bundle / "README.txt")
    notices = bundle / "THIRD_PARTY_NOTICES"
    notices.mkdir()
    # Keep the distribution license plus supplemental incorporated-library notices.
    python_home = Path(sys.base_prefix)
    shutil.copy2(python_home / "LICENSE.txt", notices / "Python-LICENSE.txt")
    tk_license = python_home / "tcl" / "tk8.6" / "license.terms"
    shutil.copy2(tk_license, notices / "Tk-license.terms")
    tcl_license = python_home / "tcl" / "tcl8.6" / "license.terms"
    if tcl_license.is_file():
        shutil.copy2(tcl_license, notices / "Tcl-license.terms")
    shutil.copytree(ROOT / "packaging" / "third_party", notices / "supplemental")
    for package in ("pillow", "pyinstaller", "pyinstaller-hooks-contrib"):
        distribution = metadata.distribution(package)
        for item in distribution.files or ():
            if "/licenses/" in str(item).replace("\\", "/") or item.name.lower() in {"copying.txt", "license.txt", "license"}:
                source = Path(distribution.locate_file(item))
                if source.is_file():
                    target = notices / package / item.name
                    target.parent.mkdir(exist_ok=True)
                    shutil.copy2(source, target)
    info = {"product": "IconPress", "version": VERSION, "milestone": MILESTONE,
            "built_at_utc": datetime.now(timezone.utc).isoformat(), "source_commit": git("rev-parse", "HEAD"),
            "source_tree_dirty": bool(git("status", "--porcelain")),
            "python": sys.version.split()[0], "platform": "windows-x64", "signed": False,
            "dependencies": {d.metadata["Name"]: d.version for d in metadata.distributions() if d.metadata["Name"]},
            "policy_sha256": sha256((ROOT / "policy" / "license_rules.v0.1.0.json").read_bytes()).hexdigest(),
            "source_files_sha256": {str(p.relative_to(ROOT)).replace("\\", "/"): sha256(p.read_bytes()).hexdigest()
                                    for folder in ("src", "packaging") for p in (ROOT / folder).rglob("*")
                                    if p.is_file() and "__pycache__" not in p.parts}}
    for relative in ("tools/build_portable.py", "pyproject.toml", "uv.lock"):
        info["source_files_sha256"][relative] = sha256((ROOT / relative).read_bytes()).hexdigest()
    (bundle / "BUILD-INFO.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    hashes = {str(p.relative_to(bundle)).replace("\\", "/"): sha256(p.read_bytes()).hexdigest()
              for p in sorted(bundle.rglob("*")) if p.is_file()}
    (bundle / "FILES.sha256.json").write_text(json.dumps(hashes, indent=2), encoding="utf-8")
    shutil.make_archive(str(archive)[:-4], "zip", dist, RELEASE_NAME)
    digest = sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".zip.sha256").write_text(f"{digest}  {archive.name}\n", encoding="ascii")
    print(json.dumps({"zip": str(archive), "sha256": digest, "bytes": archive.stat().st_size}))


if __name__ == "__main__":
    main()
