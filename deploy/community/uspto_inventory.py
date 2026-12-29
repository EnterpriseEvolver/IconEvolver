"""Audit an operator's Open Data Portal catalog against the ZIPs and import receipts."""
import hashlib
import json
import re
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from zipfile import ZipFile, BadZipFile

from deploy.community.uspto_index_pilot import DAILY, ANNUAL, MAX_XML, MAX_ZIP


def catalog_rows(metadata):
    """Take one product detail response. Ignore URLs, which may contain credentials."""
    data = metadata.get("bulkDataProductBag", [metadata])
    if not isinstance(data, list) or len(data) != 1:
        raise ValueError("expected one catalog product")
    bag = data[0]["productFileBag"]
    entries = bag["fileDataBag"]
    if not isinstance(entries, list) or not 0 < len(entries) <= 5000:
        raise ValueError("incomplete or oversized catalog")
    if int(bag.get("count", len(entries))) != len(entries):
        raise ValueError("truncated inventory")
    result = {}
    for row in entries:
        name = row["fileName"]
        if not (DAILY.fullmatch(name) or ANNUAL.fullmatch(name)):
            continue
        size = row["fileSize"]
        if isinstance(size, str) and re.fullmatch("[0-9]{1,10}", size):
            size = int(size)
        if type(size) is not int or not 0 < size <= MAX_ZIP:
            raise ValueError("invalid size or oversized ZIP")
        if name in result:
            raise ValueError("duplicate filename; review reissues")
        result[name] = {"bytes": size, "release": str(row.get("fileReleaseDate", ""))[:19]}
    if not result:
        raise ValueError("no application XML archives in catalog")
    return result


def calendar(start, through):
    if not 2000 <= start.year <= through.year <= 2099 or start > through:
        raise ValueError("invalid dates")
    return {(start + timedelta(days=n)).strftime("apc%y%m%d.zip")
            for n in range((through - start).days + 1)}


def inspect_zip(path, size):
    if type(size) is not int or not 0 < size <= MAX_ZIP or path.stat().st_size != size:
        raise ValueError("catalog size differs")
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        while chunk := stream.read(131072):
            digest.update(chunk)
        with ZipFile(stream) as archive:
            if len(archive.infolist()) != 1:
                raise ValueError("unexpected archive structure")
            item = archive.infolist()[0]
            if item.filename != path.stem + ".xml" or item.file_size > MAX_XML:
                raise ValueError("unexpected member")
            with archive.open(item) as xml:
                header = xml.read(65536).split(b"<case-file>", 1)[0]
                # Reach EOF so zipfile checks the member CRC, including on resume.
                while xml.read(131072):
                    pass
            created = re.search(rb"<creation-datetime>([0-9]{12})</creation-datetime>", header)
            return digest.hexdigest(), created[1].decode("ascii") if created else ""


def reconcile(folder, expected, start, through, db=None):
    """Report gaps separately from missing downloads. Always require review before publication."""
    required = calendar(start, through)
    if any(not (DAILY.fullmatch(name) or ANNUAL.fullmatch(name)) for name in expected):
        raise ValueError("unexpected manifest filename")
    receipts = dict(db.execute("SELECT file,digest FROM imports")) if db is not None else {}
    issues = {key: [] for key in ("missing_calendar", "missing_parts", "missing_local",
                                  "unverified", "changed", "unimported", "date_review")}
    issues["missing_calendar"] = sorted(required - expected.keys())
    annual = [name for name in expected if ANNUAL.fullmatch(name)]
    prefixes = {name.rsplit("-", 1)[0] for name in annual}
    if len(prefixes) != 1:
        issues["missing_parts"].append("Select one historical edition")
    else:
        prefix, = prefixes
        indices = {int(name.rsplit("-", 1)[1][:-4]) for name in annual}
        if not 1 <= min(indices) <= max(indices) <= 5000:
            raise ValueError("invalid historical part number")
        issues["missing_parts"] = sorted(set(range(1, max(indices)+1)) - indices)
    verified = {}
    for name in sorted(set(annual) | (required & expected.keys())):
        path = folder / name
        if not path.is_file():
            issues["missing_local"].append(name)
            continue
        try:
            digest, created = inspect_zip(path, expected[name]["bytes"])
        except (OSError, ValueError, BadZipFile):
            issues["unverified"].append(name)
            continue
        verified[name] = digest
        if name not in receipts:
            issues["unimported"].append(name)
        elif receipts[name] != digest:
            issues["changed"].append(name)
        cutoff = name.split("-")[1] if ANNUAL.fullmatch(name) else "20" + name[3:9]
        try:
            datetime.strptime(created, "%Y%m%d%H%M")
        except ValueError:
            issues["date_review"].append(name)
            continue
        if created[:8] != cutoff:
            issues["date_review"].append(name)
    return {"coverage": "partial", "issues": issues, "sha256": verified}


def main():
    import argparse
    from contextlib import closing

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("database", type=Path)
    parser.add_argument("manifest", type=Path, help="Sanitized catalog JSON with filenames, sizes and release dates")
    parser.add_argument("--start", required=True, type=date.fromisoformat)
    parser.add_argument("--through", required=True, type=date.fromisoformat)
    args = parser.parse_args()
    with closing(sqlite3.connect(args.database.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        report = reconcile(args.folder, json.loads(args.manifest.read_text(encoding="utf8")),
                           args.start, args.through, db)
    print(json.dumps(report, indent=2))
    if any(report["issues"].values()):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
