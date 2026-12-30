"""Build a private versioned Windows folder/ZIP; never publish or overwrite a release.

Run with the locked build group in an isolated environment (see docs/PACKAGING.md).
"""

from datetime import datetime, timezone
from hashlib import sha256
import importlib.metadata as metadata
import json
import argparse
import platform
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from iconevolver.version import MILESTONE, RELEASE_NAME, VERSION
from iconevolver.journeys import HELP_JOURNEYS, journey_pdf
from native_runtime import freeze
from release_sbom import write_sbom


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def main():
    if sys.platform != "win32":
        raise SystemExit("Build on Windows; cross-compilation is not supported.")
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    if project["project"]["version"] != VERSION:
        raise SystemExit("Version mismatch between pyproject.toml and version.py")
    parser = argparse.ArgumentParser()
    parser.add_argument("--onefile", action="store_true", help="Also support a separate self-extracting build")
    parser.add_argument("--preview", action="store_true", help="Build separately under dist/preview")
    args = parser.parse_args()
    if platform.machine().upper() != "AMD64" or sys.maxsize <= 2**32:
        raise SystemExit("Use 64-bit Python on Windows x64.")
    for requirement in project["project"]["dependencies"] + project["project"]["optional-dependencies"]["ai"] + project["dependency-groups"]["build"]:
        name, version = requirement.split("==")
        if metadata.version(name) != version:
            raise SystemExit(f"Install the locked version of {name}.")
    release = RELEASE_NAME + ("-single" if args.onefile else "")
    dist = ROOT / "dist" / ("preview" if args.preview else "")
    bundle = dist / release
    archive = dist / f"{release}-windows-x64.zip"
    if bundle.exists() or archive.exists() or archive.with_suffix(".zip.sha256").exists():
        raise SystemExit("This release already exists. Preserve it or explicitly move it before rebuilding.")
    journey_guides = [journey_pdf(filename) for _, filename in HELP_JOURNEYS]
    work = ROOT / "build" / ("preview" if args.preview else "") / release
    work.mkdir(parents=True, exist_ok=True)
    version_file = work / "windows-version.txt"
    parts = tuple(map(int, VERSION.split("."))) + (0,)
    version_file.write_text(f'''VSVersionInfo(
      ffi=FixedFileInfo(filevers={parts!r}, prodvers={parts!r}, mask=0x3f, flags=0,
                       OS=0x40004, fileType=0x1, subtype=0, date=(0, 0)),
      kids=[StringFileInfo([StringTable('040904B0', [
        StringStruct('FileDescription', 'IconEvolver {MILESTONE} License Advisor'),
        StringStruct('FileVersion', '{VERSION}'),
        StringStruct('ProductName', 'IconEvolver'),
        StringStruct('ProductVersion', '{VERSION}-{MILESTONE}'),
        StringStruct('OriginalFilename', '{RELEASE_NAME}.exe')])]),
        VarFileInfo([VarStruct('Translation', [1033, 1200])])])''', encoding="utf-8")
    icon = ROOT / "packaging" / "iconevolver.ico"
    command = [sys.executable, "-m", "PyInstaller", "--onefile" if args.onefile else "--onedir", "--windowed", "--noupx",
               "--icon", str(icon), "--add-data", f"{icon}:packaging",
               "--add-data", f"{ROOT / 'src/iconevolver/services/community.json'}:iconevolver/services",
               "--name", RELEASE_NAME, "--paths", str(ROOT / "src"), "--paths", str(ROOT / "tools"),
               "--distpath", str(bundle if args.onefile else dist), "--workpath", str(work / "pyinstaller"),
               "--specpath", str(work), "--version-file", str(version_file),
               "--add-data", f"{ROOT / 'policy' / 'license_rules.v0.4.1.json'}:policy",
               "--add-data", f"{ROOT / 'resources' / 'uspto'}:resources/uspto",
               "--add-data", f"{ROOT / 'resources' / 'privacy'}:resources/privacy",
               "--add-data", f"{ROOT / 'resources' / 'wordnet'}:resources/wordnet",
               "--exclude-module", "PIL.ImageMath", "--exclude-module", "PIL._imagingmath",
               "--hidden-import", "keyring.backends.Windows",
               "--collect-submodules", "tiktoken_ext",
               "--collect-data", "langchain_core",
               "--recursive-copy-metadata", "langchain-core",
               "--copy-metadata", "langchain-openai", "--copy-metadata", "langchain-anthropic",
               "--copy-metadata", "langchain-google-genai", "--copy-metadata", "google-genai",
               str(ROOT / "packaging" / "windows_entry.py")]
    native = freeze(command, work, bundle, RELEASE_NAME, args.onefile)
    shutil.copy2(ROOT / "packaging" / "PORTABLE_README.txt", bundle / "README.txt")
    shutil.copy2(ROOT / "TRADEMARKS.md", bundle / "TRADEMARKS.md")
    journeys = bundle / "DOCUMENTATION" / "customer-journeys"
    journey_source = ROOT / "docs" / "journeys"
    specs = json.loads((journey_source / "journeys.json").read_text(encoding="utf-8"))
    current_images = {step["image"] for spec in specs for step in spec["steps"] if "image" in step}
    shutil.copytree(journey_source, journeys, ignore=lambda folder, names:
                    set(names) - current_images if Path(folder) == journey_source / "screenshots" else ())
    for pdf in journey_guides:
        shutil.copy2(pdf, journeys / pdf.name)
    explainer = ROOT / "output" / "pdf" / "IconEvolver-Pinecone-RAG-Explained.pdf"
    shutil.copy2(explainer, journeys / explainer.name)
    architecture = ROOT / "docs" / "diagrams" / "IconEvolver-hosted-architecture.pdf"
    shutil.copy2(architecture, bundle / "DOCUMENTATION" / architecture.name)
    shutil.copy2(ROOT / "docs" / "TRADEMARK_ADVISOR_RAG.md", bundle / "DOCUMENTATION" / "TRADEMARK_ADVISOR_RAG.md")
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
    shutil.copy2(ROOT / "packaging/third_party/WordNet-NOTICE.txt", notices / "WordNet-NOTICE.txt")
    for distribution in metadata.distributions():
        package = distribution.metadata["Name"]
        for item in distribution.files or ():
            if "/licenses/" in item.as_posix() or item.name.lower().startswith(("copying", "license", "notice")):
                source = Path(distribution.locate_file(item))
                if source.is_file():
                    if ".." in item.parts or item.is_absolute():
                        continue
                    target = notices / package / item
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, target)
    info = {"native": native, "onefile": args.onefile, "product": "IconEvolver", "version": VERSION, "milestone": MILESTONE,
            "built_at_utc": datetime.now(timezone.utc).isoformat(), "source_commit": git("rev-parse", "HEAD"),
            "source_tree_dirty": bool(git("status", "--porcelain")),
            "python": sys.version.split()[0], "platform": "windows-x64", "signed": False,
            "dependencies": {d.metadata["Name"]: d.version for d in metadata.distributions() if d.metadata["Name"]},
            "policy_sha256": sha256((ROOT / "policy" / "license_rules.v0.4.1.json").read_bytes()).hexdigest(),
            "source_files_sha256": {str(p.relative_to(ROOT)).replace("\\", "/"): sha256(p.read_bytes()).hexdigest()
                                    for folder in ("src", "packaging") for p in (ROOT / folder).rglob("*")
                                    if p.is_file() and "__pycache__" not in p.parts}}
    for relative in ("tools/build_portable.py", "tools/release_sbom.py", "tools/native_runtime.py",
                     "tools/native-sources.json", "pyproject.toml", "uv.lock", "TRADEMARKS.md"):
        info["source_files_sha256"][relative] = sha256((ROOT / relative).read_bytes()).hexdigest()
    (bundle / "BUILD-INFO.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    write_sbom(bundle, VERSION, info["source_commit"], ROOT / "resources/wordnet/english-wordnet-2026.zip")
    hashes = {str(p.relative_to(bundle)).replace("\\", "/"): sha256(p.read_bytes()).hexdigest()
              for p in sorted(bundle.rglob("*")) if p.is_file()}
    (bundle / "FILES.sha256.json").write_text(json.dumps(hashes, indent=2), encoding="utf-8")
    shutil.make_archive(str(archive)[:-4], "zip", dist, release)
    digest = sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".zip.sha256").write_text(f"{digest}  {archive.name}\n", encoding="ascii")
    print(json.dumps({"zip": str(archive), "sha256": digest, "bytes": archive.stat().st_size}))


if __name__ == "__main__":
    main()
