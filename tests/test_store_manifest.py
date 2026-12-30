"""Submission identity and frozen executable must agree before MSIX staging."""

import json
from pathlib import Path
from defusedxml import ElementTree as ET

from iconevolver.version import RELEASE_NAME, VERSION


def test_manifest_matches_reserved_identity_and_release():
    root = Path(__file__).resolve().parents[1]
    identity = json.loads((root / "packaging/store-identity.json").read_text(encoding="utf-8"))
    manifest = ET.parse(root / "packaging/msix/AppxManifest.xml").getroot()
    ns = {"p": "http://schemas.microsoft.com/appx/manifest/foundation/windows10"}
    package = manifest.find("p:Identity", ns)
    assert package.attrib["Name"] == identity["identity_name"]
    assert package.attrib["Publisher"] == identity["publisher"]
    assert package.attrib["Version"] == VERSION + ".0"
    assert package.attrib["ProcessorArchitecture"] == "x64"
    assert manifest.find("p:Properties/p:DisplayName", ns).text == identity["display_name"]
    assert manifest.find("p:Properties/p:PublisherDisplayName", ns).text == identity["publisher_display_name"]
    app = manifest.find("p:Applications/p:Application", ns)
    assert app.attrib["Executable"] == RELEASE_NAME + ".exe"

def test_store_parser_rejects_doctype_and_oversized_input(tmp_path):
    import importlib.util

    import pytest
    from defusedxml.common import DefusedXmlException

    path = Path(__file__).resolve().parents[1] / "tools/build_msix.py"
    spec = importlib.util.spec_from_file_location("build_msix", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    data = tmp_path / "manifest.xml"
    data.write_bytes(b"<Package/>")
    assert module.read_manifest(data)[0] == data.read_bytes()
    data.write_bytes(b'<!DOCTYPE Package [<!ENTITY sample "text">]><Package>&sample;</Package>')
    with pytest.raises(DefusedXmlException):
        module.read_manifest(data)
    data.write_bytes(b" " * 65537)
    with pytest.raises(ValueError):
        module.read_manifest(data)
