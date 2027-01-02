"""Stage a verified portable build and create an unsigned, validated Store MSIX."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from defusedxml import ElementTree as ET
from zipfile import ZipFile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from iconevolver.version import RELEASE_NAME, VERSION


def read_manifest(path):
    """Validate the same bounded bytes that will be shipped."""
    with path.open("rb") as source:
        raw = source.read(65537)
    if len(raw) > 65536:
        raise ValueError("Store manifest exceeds 64 KiB.")
    return raw, ET.fromstring(raw, forbid_dtd=True, forbid_entities=True, forbid_external=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--makeappx", required=True, type=Path)
    parser.add_argument("--source", type=Path, help="Verified portable folder; defaults to the preview build")
    args = parser.parse_args()
    source = args.source.resolve() if args.source else ROOT / "dist/preview" / RELEASE_NAME
    stage = ROOT / "build/msix" / RELEASE_NAME
    output = ROOT / "dist/store" / (RELEASE_NAME + "-x64.msix")
    if stage.exists() or output.exists():
        raise SystemExit("Preserve the existing staging/package; choose a new version before rebuilding.")
    expected = json.loads((source / "FILES.sha256.json").read_text(encoding="utf-8"))
    actual = {path.relative_to(source).as_posix(): sha256(path.read_bytes()).hexdigest()
              for path in source.rglob("*") if path.is_file() and path.name != "FILES.sha256.json"}
    if expected != actual or not (source / (RELEASE_NAME + ".exe")).is_file():
        raise SystemExit("Frozen input differs from its file manifest or executable is missing.")
    identity = json.loads((ROOT / "packaging/store-identity.json").read_text(encoding="utf-8"))
    manifest_path = ROOT / "packaging/msix/AppxManifest.xml"
    manifest_bytes, manifest = read_manifest(manifest_path)
    ns = {"p": "http://schemas.microsoft.com/appx/manifest/foundation/windows10"}
    package = manifest.find("p:Identity", ns)
    if (package.attrib["Name"] != identity["identity_name"]
            or package.attrib["Publisher"] != identity["publisher"]
            or package.attrib["Version"] != VERSION + ".0"
            or manifest.find("p:Applications/p:Application", ns).attrib["Executable"] != RELEASE_NAME + ".exe"):
        raise SystemExit("Manifest does not match the reserved Store identity and frozen version.")
    shutil.copytree(source, stage)
    (stage / "AppxManifest.xml").write_bytes(manifest_bytes)
    assets = stage / "Assets"
    assets.mkdir()
    with Image.open(ROOT / "packaging/iconevolver.ico") as image:
        icon = image.convert("RGBA")
        for filename, size in (("StoreLogo.png", 50), ("Square44x44Logo.png", 44),
                               ("Square150x150Logo.png", 150)):
            icon.resize((size, size), Image.Resampling.LANCZOS).save(assets / filename)
    output.parent.mkdir(parents=True, exist_ok=True)
    # Keep MakeAppx validation enabled; never use /nv to conceal manifest errors.
    subprocess.run([str(args.makeappx.resolve()), "pack", "/d", str(stage), "/p", str(output)], check=True)
    with ZipFile(output) as archive:
        if archive.testzip() is not None:
            raise SystemExit("MSIX CRC verification failed.")
        if archive.read("AppxManifest.xml") != manifest_bytes:
            raise SystemExit("Packaged manifest differs from staged manifest.")
        if "AppxSignature.p7x" in archive.namelist():
            raise SystemExit("This workflow expects an unsigned Store submission candidate.")
    # security_gate imports the verifier from the repository's tools package.
    sys.path.insert(0, str(ROOT))
    from security_gate import manifest, verify_archive

    staged_payload = manifest(source)
    staged_payload["AppxManifest.xml"] = sha256(manifest_bytes).hexdigest()
    for asset in assets.iterdir():
        staged_payload["Assets/" + asset.name] = sha256(asset.read_bytes()).hexdigest()
    verify_archive(output, staged_payload, store=True)
    report = {"package": output.name, "sha256": sha256(output.read_bytes()).hexdigest(),
              "bytes": output.stat().st_size, "identity": identity["identity_name"],
              "publisher": identity["publisher"], "version": VERSION + ".0",
              "makeappx_validation": True, "signed": False, "installation_tested": False,
              "store_submitted": False, "source_files_verified": len(actual)}
    output.with_suffix(".msix.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
