"""Provision an isolated Windows scanner kit from reviewed hashes; no admin install."""
import hashlib
import json
from pathlib import Path
import os
import subprocess
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "build/build01-tools"


def install(name, item, folder):
    destination = folder / name
    if not destination.exists():
        if not item["url"].startswith("https://"):
            raise ValueError("Insecure download")
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            partial = Path(tmp) / "download"
            curl = Path(os.environ["SystemRoot"]) / "System32/curl.exe"
            subprocess.run([curl, "-q", "--proto", "=https", "--proto-redir", "=https", "--retry", "2",
                            "--max-time", "550", "-fsSL", "-o", partial, item["url"]], check=True)
            partial.replace(destination)
    with destination.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != item["sha256"]:
            raise ValueError(f"Unverified download: {name}")
    if "folder" in item:
        target = TOOLS / item["folder"]
        if name.endswith(".tar.gz"):
            # CodeQL bundle has long paths on Windows. Use the system bsdtar.
            target.mkdir(parents=True, exist_ok=True)
            subprocess.run(["tar.exe", "-xf", str(destination), "-C", str(target)], check=True)
            if not (target / "codeql/codeql.exe").is_file():
                raise ValueError("Expected CodeQL executable missing after extraction")
        else:
            with ZipFile(destination) as archive:
                for member in archive.infolist():
                    if member.is_dir():
                        continue
                    path = (target / member.filename).resolve()
                    if not path.is_relative_to(target):
                        raise ValueError("Unexpected archive member")
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(archive.read(member))


def main():
    if sys.platform != "win32":
        raise SystemExit("Use an isolated Windows x64 builder.")
    TOOLS.mkdir(parents=True, exist_ok=False)
    for name, item in json.loads((ROOT / "security/scanners.json").read_text()).items():
        install(name, item, TOOLS)
    subprocess.run(["uv", "pip", "install", "--target", str(TOOLS / "python"),
                    "--require-hashes", "--no-deps", "-r", str(ROOT / "security/requirements.txt")], check=True)
    subprocess.run([str(TOOLS / "grype/grype.exe"), "db", "update"], check=True)


if __name__ == "__main__":
    main()
