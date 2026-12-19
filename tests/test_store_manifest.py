"""Submission identity and frozen executable must agree before MSIX staging."""

import json
from pathlib import Path
from xml.etree import ElementTree as ET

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
