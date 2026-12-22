"""Bundle captured guides, their sources and explicitly selected demo exports."""
from pathlib import Path
from hashlib import sha256
import json
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]


def main():
    target = ROOT / "output/IconEvolver-Documentation-and-Sources_2026-12-21.zip"
    if target.exists():
        raise FileExistsError(target)
    entries = {}
    guides = json.loads((ROOT / "docs/journeys/journeys.json").read_text(encoding="utf-8"))
    current_images = {step["image"] for guide in guides for step in guide["steps"] if "image" in step}
    for folder, prefix in ((ROOT / "docs/journeys", "journeys"),
                           (ROOT / "build/journey-help-20261221/frog-candidates/01-dark-specs", "examples/brand-filing-package"),
                           (ROOT / "output/IconPress-20261218-151309-7bb0006a", "examples/holiday-card")):
        if not folder.is_dir():
            raise FileNotFoundError(folder)
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                if path.parent == ROOT / "docs/journeys/screenshots" and path.name not in current_images:
                    continue
                entries[f"{prefix}/{path.relative_to(folder).as_posix()}"] = path.read_bytes()
    for guide in guides:
        pdf = ROOT / "output/pdf" / (guide["slug"] + ".pdf")
        entries[f"journeys/{pdf.name}"] = pdf.read_bytes()
    if sum(name.endswith(".pdf") and name.count("/") == 1 for name in entries) != len(guides):
        raise ValueError("All rendered journey PDFs are required.")
    architecture = ROOT / "output/pdf/06-understand-iconevolver-architecture.pdf"
    entries[f"journeys/{architecture.name}"] = architecture.read_bytes()
    explainer = ROOT / "output/pdf/IconEvolver-Pinecone-RAG-Explained.pdf"
    entries[f"journeys/{explainer.name}"] = explainer.read_bytes()
    entries["README.txt"] = (
        "IconEvolver customer journeys — refreshed 21 December 2026.\n"
        "Start with journeys/README.md. Each journey has its own PDF and Markdown.\n"
        "Current guide images, dated USPTO PDFs and project documentation are in journeys/.\n"
        "examples/ contains the actual demo brand and holiday-card exports.\n"
        "No trademark application or new Community listing was submitted.\n"
    ).encode("utf-8")
    hashes = {name: sha256(data).hexdigest() for name, data in entries.items()}
    with ZipFile(target, "w", ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
        archive.writestr("FILES.sha256.json", json.dumps(hashes, indent=2))
    with ZipFile(target) as archive:
        assert archive.testzip() is None
        assert all(sha256(archive.read(n)).hexdigest() == h for n, h in hashes.items())
    digest = sha256(target.read_bytes()).hexdigest()
    target.with_suffix(".zip.sha256").write_text(f"{digest}  {target.name}\n", encoding="ascii")
    print(json.dumps({"path": str(target), "verified_files": len(hashes), "bytes": target.stat().st_size, "sha256": digest}))


if __name__ == "__main__":
    main()
