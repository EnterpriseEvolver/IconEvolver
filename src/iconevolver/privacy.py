"""Read the bundled notice locally, without credentials, browsing or provider calls."""

from iconevolver.resources import resource_root

SUPPORT_URL = "https://github.com/EnterpriseEvolver/IconEvolver/issues"


def privacy_text():
    path = resource_root() / "resources" / "privacy" / "PRIVACY.txt"
    with path.open("r", encoding="utf-8") as stream:
        text = stream.read(64001)
    if not text.startswith("IconEvolver privacy notice\n") or len(text) > 64000:
        raise ValueError("The bundled privacy notice is incomplete or invalid.")
    return text
