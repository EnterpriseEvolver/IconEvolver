"""Verify a locally built Windows archive after extraction, without Python on PATH."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from iconevolver.version import RELEASE_NAME, VERSION, MILESTONE


def verify(onefile, live, preview=False):
    release = RELEASE_NAME + ("-single" if onefile else "")
    archive = ROOT / "dist" / ("preview" if preview else "") / f"{release}-windows-x64.zip"
    digest = sha256(archive.read_bytes()).hexdigest()
    if archive.with_suffix(".zip.sha256").read_text().split()[0] != digest:
        raise ValueError("Unexpected archive checksum")
    report = {"archive": archive.name, "sha256": digest, "bytes": archive.stat().st_size,
              "tested_at_utc": datetime.now(timezone.utc).isoformat(), "host": platform.platform(),
              "clean_machine": False, "python_on_child_path": False}
    with TemporaryDirectory(prefix="IconEvolver M6 ") as directory:
        root = Path(directory)
        with zipfile.ZipFile(archive) as z:
            if z.testzip() is not None:
                raise ValueError("ZIP CRC check failed")
            z.extractall(root)
        folder = root / release
        files = json.loads((folder / "FILES.sha256.json").read_text())
        actual = {p.relative_to(folder).as_posix(): sha256(p.read_bytes()).hexdigest()
                  for p in folder.rglob("*") if p.is_file() and p != folder / "FILES.sha256.json"}
        if files != actual:
            raise ValueError("Bundle file list or hash differs")
        report["verified_files"] = len(files)
        env = {k: v for k, v in os.environ.items() if k.upper() in
               {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA", "APPDATA",
                "PROGRAMDATA", "COMSPEC", "SYSTEMDRIVE", "PROGRAMFILES", "PUBLIC"}}
        # Smoke runs must not migrate, write or read the operator's desktop profiles.
        for key in ("LOCALAPPDATA", "APPDATA"):
            profile = root / key
            profile.mkdir()
            env[key] = str(profile)
        env["PATH"] = str(Path(env["SYSTEMROOT"]) / "System32")
        exe = folder / (RELEASE_NAME + ".exe")
        checks = ["self-test"] + (["live-search-test"] if live else [])
        for check in checks:
            output = root / (check + ".json")
            proc = subprocess.run([str(exe), "--" + check, str(output)], cwd=root, env=env, timeout=240)
            data = json.loads(output.read_text(encoding="utf-8"))
            report[check] = data
            if proc.returncode or not data["passed"] or not data["frozen"] or (data["version"], data["milestone"]) != (VERSION, MILESTONE):
                raise RuntimeError(data)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--onefile", action="store_true")
    parser.add_argument("--live", action="store_true", help="Also query free Wikimedia Commons search")
    parser.add_argument("--report", type=Path, help="Write a new JSON evidence file")
    args = parser.parse_args()
    output = json.dumps(verify(args.onefile, args.live, args.preview), indent=2)
    if args.report:
        with args.report.open("x", encoding="utf-8") as stream:
            stream.write(output + "\n")
    print(output)
