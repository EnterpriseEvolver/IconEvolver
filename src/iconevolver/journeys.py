"""Fixed local PDF help destinations used by the desktop and portable builder."""

from pathlib import Path
import sys

from iconevolver.resources import resource_root


HELP_JOURNEYS = (
    ("Name an app, create a logo and prepare trademark filing materials", "01-brand-image-and-trademark-filing.pdf"),
    ("Create an image from scratch and save it to My Images", "02-create-from-scratch-and-save.pdf"),
    ("Share an image from My Images with the Community", "03-my-images-to-community.pdf"),
    ("Create a holiday card or photo collage", "04-holiday-card-photo-collage.pdf"),
    ("Set up Google AI and configure AI settings", "05-google-ai-account-and-settings.pdf"),
    ("Understand the IconEvolver Architecture", "06-understand-iconevolver-architecture.pdf"),
)

USPTO_CHECKLIST_URL = "https://www.uspto.gov/sites/default/files/documents/TM-Prefiling-Checklist-flyer.pdf"


def uspto_checklist_pdf():
    if getattr(sys, "frozen", False):
        folder = Path(sys.executable).resolve().parent / "DOCUMENTATION" / "customer-journeys" / "source"
    else:
        folder = resource_root() / "docs" / "journeys" / "source"
    path = folder / "USPTO-Pre-filing-Checklist_2026-12-18.pdf"
    if not path.is_file():
        raise FileNotFoundError("The USPTO pre-filing checklist is missing.")
    return path


def journey_pdf(filename):
    if filename not in {name for _, name in HELP_JOURNEYS}:
        raise ValueError("Unknown IconEvolver help journey.")
    if getattr(sys, "frozen", False):
        folder = Path(sys.executable).resolve().parent / "DOCUMENTATION" / "customer-journeys"
    else:
        folder = resource_root() / "output" / "pdf"
    path = folder / filename
    if not path.is_file():
        raise FileNotFoundError("The IconEvolver journey PDF is missing.")
    return path
