"""CycloneDX inventory of the release build environment and bundled files."""

from datetime import datetime, timezone
from hashlib import sha256
from importlib import metadata
import json
from pathlib import Path
import platform
import re
from uuid import uuid4


def write_sbom(bundle, version, source_commit, wordnet_archive=None):
    bundle = Path(bundle)
    components = []
    for dist in sorted(metadata.distributions(), key=lambda d: d.metadata["Name"].lower()):
        name = dist.metadata["Name"]
        normalized = re.sub(r"[-_.]+", "-", name).lower()
        ref = f"pkg:pypi/{normalized}@{dist.version}"
        component = {"type": "library", "bom-ref": ref, "name": name, "version": dist.version,
                     "purl": ref, "properties": [{"name": "iconevolver:inventory-source",
                                                 "value": "installed build environment"}]}
        declared = dist.metadata.get("License-Expression") or dist.metadata.get("License")
        if declared:
            component["licenses"] = [{"license": {"name": declared}}]
        for item in dist.files or ():
            if "/licenses/" not in item.as_posix() and not item.name.lower().startswith(("license", "copying", "notice")):
                continue
            path = Path(dist.locate_file(item))
            if path.is_file():
                component["properties"].append({"name": "iconevolver:license-evidence",
                    "value": f"{item.as_posix()} SHA-256 {sha256(path.read_bytes()).hexdigest()}"})
        components.append(component)
    archive = Path(wordnet_archive) if wordnet_archive else bundle / "_internal/resources/wordnet/english-wordnet-2026.zip"
    notice = bundle / "THIRD_PARTY_NOTICES/WordNet-NOTICE.txt"
    components.append({
        "type": "data", "bom-ref": "open-english-wordnet-2026", "name": "Open English Wordnet",
        "version": "2026", "licenses": [{"license": {"id": "CC-BY-4.0"}}],
        "hashes": [{"alg": "SHA-256", "content": sha256(archive.read_bytes()).hexdigest()}],
        "externalReferences": [{"type": "distribution", "url":
            "https://github.com/globalwordnet/english-wordnet/releases/tag/2026-edition"}],
        "evidence": {"licenses": [{"license": {"id": "CC-BY-4.0", "text": {
            "contentType": "text/plain", "content": notice.read_text(encoding="utf-8")}}}]},
        "properties": [{"name": "iconevolver:license-evidence",
                        "value": "THIRD_PARTY_NOTICES/WordNet-NOTICE.txt; upstream notice and disclaimer retained"}]})
    components.append({"type": "framework", "bom-ref": "python-runtime",
                       "name": "CPython", "version": platform.python_version(),
                       "licenses": [{"license": {"id": "PSF-2.0"}}]})
    info = json.loads((bundle / "BUILD-INFO.json").read_text(encoding="utf8")) if (bundle / "BUILD-INFO.json").is_file() else {}
    for name, item in info.get("native", {}).items():
        component = {"sqlite3.dll": "SQLite3", "zlib1.dll": "zlib"}[name]
        components.append({"type": "library", "bom-ref": "native:" + name,
                           "name": component, "version": item["version"],
                           "hashes": [{"alg": "SHA-256", "content": item["sha256"]}],
                           "properties": [{"name": "iconevolver:binary", "value": name}]})
    for path in sorted((bundle / "_internal").rglob("*")):
        if path.suffix.lower() in {".dll", ".pyd"}:
            relative = path.relative_to(bundle).as_posix()
            components.append({"type": "file", "bom-ref": relative, "name": relative,
                               "hashes": [{"alg": "SHA-256", "content": sha256(path.read_bytes()).hexdigest()}]})
    document = {
        "$schema": "https://cyclonedx.org/schema/bom-1.6.schema.json",
        "bomFormat": "CycloneDX", "specVersion": "1.6", "serialNumber": f"urn:uuid:{uuid4()}", "version": 1,
        "metadata": {"timestamp": datetime.now(timezone.utc).isoformat(),
                     "component": {"type": "application", "bom-ref": "iconevolver", "name": "IconEvolver", "version": version},
                     "properties": [{"name": "iconevolver:source-commit", "value": source_commit},
                                    {"name": "iconevolver:coverage",
                                     "value": "Build environment packages, bundled WordNet, CPython and native file hashes. "
                                              "Includes build tools. Native license/version attribution is incomplete."}]},
        "components": components,
        "compositions": [{"aggregate": "incomplete", "assemblies": ["iconevolver"]}]}
    (bundle / "SBOM.cdx.json").write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    return document
