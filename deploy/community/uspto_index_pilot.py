"""Offline USPTO application XML pilot. A partial index cannot establish availability."""
import hashlib
import re
import sqlite3
import sys
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path
from xml.parsers import expat

DIRECT = {"serial-number", "registration-number", "transaction-date"}
HEADER = {"mark-identification", "status-code", "status-date", "filing-date"}
DAILY = re.compile(r"apc([0-9]{6})\.zip")
ANNUAL = re.compile(r"apc[0-9]{8}-[0-9]{8}-[0-9]+\.zip")
MAX_XML = 8 * 1024**3
MAX_ZIP = 512 * 1024**2
MAX_MARK_CHARS = 65536


if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from iconevolver.services.federal_names import normalize


def parse(stream, put):
    """Discard all fields outside the case and its immediate header, including owner data."""
    path, buf = [], []
    case = None
    count = 0

    field_size = 0

    def start(tag, attrs):
        nonlocal case, field_size
        field_size = 0
        path.append(tag)
        if len(path) > 64:
            raise ValueError("deep XML")
        if tag == "case-file":
            if case is not None or path[0] != "trademark-applications-daily":
                raise ValueError("unexpected case")
            case = {}
        buf.clear()

    def data(text):
        nonlocal field_size
        if case is not None and (path[-1] in DIRECT or path[-1] in HEADER):
            field_size += len(text)
            limit = MAX_MARK_CHARS if path[-1] == "mark-identification" else 8192
            if field_size > limit or len(buf) >= 4096:
                raise ValueError("oversize field")
            buf.append(text)

    def end(tag):
        nonlocal case, count, field_size
        field_size = 0
        if case is not None:
            if tag == "case-file":
                serial = case.get("serial-number", "")
                word = case.get("mark-identification", "")
                txn = case.get("transaction-date", "")
                if not re.fullmatch("[0-9]{8}", serial) or not re.fullmatch("[0-9]{8}", txn):
                    raise ValueError("missing serial or transaction date")
                datetime.strptime(txn, "%Y%m%d")
                put((serial, normalize(word), word, case.get("status-code", ""),
                     case.get("status-date", ""), case.get("registration-number", ""),
                     case.get("filing-date", ""), txn))
                case = None
                count += 1
                if count > 250_000:
                    raise ValueError("case limit")
            elif ((tag in DIRECT and path[-2] == "case-file") or
                  (tag in HEADER and path[-3:-1] == ["case-file", "case-file-header"])):
                case[tag] = "".join(buf).strip()
        path.pop()
        buf.clear()

    def reject(*args):
        raise ValueError("entity declaration or external reference")

    parser = expat.ParserCreate()
    parser.StartElementHandler = start
    parser.CharacterDataHandler = data
    parser.EndElementHandler = end
    parser.EntityDeclHandler = parser.ExternalEntityRefHandler = reject
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    size = 0
    while chunk := stream.read(131072):
        size += len(chunk)
        if size > MAX_XML:
            raise ValueError("XML limit")
        parser.Parse(chunk, False)
    parser.Parse(b"", True)
    if not count:
        raise ValueError("empty XML")
    return count


def initialize(db):
    db.executescript("""
        PRAGMA cache_size=-8192;
        PRAGMA temp_store=FILE;
        CREATE TABLE IF NOT EXISTS imports(file TEXT PRIMARY KEY, digest TEXT, records INTEGER);
        CREATE TABLE IF NOT EXISTS archive_audit(
            file TEXT PRIMARY KEY REFERENCES imports(file), created TEXT, last_filing TEXT,
            last_transaction TEXT, later_filings INTEGER, later_transactions INTEGER
        );
        CREATE TABLE IF NOT EXISTS marks(
            serial TEXT PRIMARY KEY, norm TEXT, mark TEXT, status TEXT,
            status_date TEXT, registration TEXT, filed TEXT, txn TEXT
        ) WITHOUT ROWID;
        CREATE INDEX IF NOT EXISTS exact_name ON marks(norm) WHERE norm <> '';
    """)


def audit_archive(db, name, created):
    # The catalog end date is a claim, not a filter or a daily-update watermark.
    cutoff = name.split("-")[1]
    datetime.strptime(cutoff, "%Y%m%d")
    db.execute("""
        INSERT INTO archive_audit
        SELECT ?, ?, max(filed), max(txn), sum(filed > ?), sum(txn > ?) FROM incoming
    """, (name, created, cutoff, cutoff))


def apply_file(db, path, expected):
    """Commit one archive and receipt together. Reject gaps and changed receipts."""
    if db.in_transaction:
        raise ValueError("requires an independent transaction")
    if not (DAILY.fullmatch(path.name) or ANNUAL.fullmatch(path.name)):
        raise ValueError("invalid filename")
    with path.open("rb") as src, db:
        if src.seek(0, 2) > MAX_ZIP:
            raise ValueError("archive too large")
        src.seek(0)
        checksum = hashlib.sha256()
        while chunk := src.read(131072):
            checksum.update(chunk)
        digest = checksum.hexdigest()
        db.execute("BEGIN IMMEDIATE")
        prior = db.execute("SELECT digest FROM imports WHERE file=?", (path.name,)).fetchone()
        if prior:
            if prior[0] != digest:
                raise ValueError("replacement file requires review")
            return 0
        if path.name != expected:
            raise ValueError("missing expected file: " + expected)
        db.execute("CREATE TEMP TABLE incoming AS SELECT * FROM marks WHERE 0")
        with zipfile.ZipFile(src) as archive:
            if len(archive.infolist()) != 1:
                raise ValueError("expected one XML member")
            part = archive.infolist()[0]
            if part.filename != path.stem + ".xml" or part.file_size > MAX_XML:
                raise ValueError("unexpected XML member or size")
            with archive.open(part) as stream:
                header = stream.read(65536).split(b"<case-file>", 1)[0]
                creation = re.search(rb"<creation-datetime>([0-9]{12})</creation-datetime>", header)
                created = creation[1].decode("ascii") if creation else ""
                stream.seek(0)
                count = parse(stream, lambda row: db.execute(
                    "INSERT INTO incoming VALUES (?,?,?,?,?,?,?,?)", row))
        try:
            db.execute("CREATE UNIQUE INDEX temp.batch_serial ON incoming(serial)")
        except sqlite3.IntegrityError:
            if not DAILY.fullmatch(path.name):
                raise
            # Daily files can repeat a case. Collapse only exact copies of the
            # retained fields. Conflicting versions still fail the unique check.
            db.execute("CREATE TEMP TABLE distinct_cases AS SELECT DISTINCT * FROM incoming")
            db.execute("DROP TABLE incoming")
            db.execute("ALTER TABLE temp.distinct_cases RENAME TO incoming")
            db.execute("CREATE UNIQUE INDEX temp.batch_serial ON incoming(serial)")
        if ANNUAL.fullmatch(path.name):
            audit_archive(db, path.name, created)
            if db.execute("""
                SELECT 1 FROM incoming i JOIN marks m USING(serial)
                WHERE i.txn=m.txn AND (i.status,i.registration,i.mark,i.status_date,i.filed)
                IS NOT (m.status,m.registration,m.mark,m.status_date,m.filed) LIMIT 1
            """).fetchone():
                raise ValueError("conflicting historical snapshot requires review")
        db.execute("""
            INSERT INTO marks SELECT * FROM incoming WHERE true
            ON CONFLICT(serial) DO UPDATE SET
                (norm,mark,status,status_date,registration,filed,txn) =
                (excluded.norm,excluded.mark,excluded.status,excluded.status_date,
                 excluded.registration,excluded.filed,excluded.txn)
            WHERE excluded.txn > marks.txn OR (excluded.txn = marks.txn AND ?)
        """, (bool(DAILY.fullmatch(path.name)),))
        changed = db.execute("SELECT changes()").fetchone()[0]
        db.execute("INSERT INTO imports VALUES(?,?,?)", (path.name, digest, count))
        db.execute("DROP TABLE incoming")
        return changed


def catch_up(db, folder: Path, start: date, through: date):
    """Require each calendar day in a pilot window. Resume from the last durable receipt."""
    if through < start or start.year < 2000 or through.year > 2099:
        raise ValueError("invalid window")
    changed = 0
    for offset in range((through - start).days + 1):
        name = (start + timedelta(days=offset)).strftime("apc%y%m%d.zip")
        path = folder / name
        if not path.is_file():
            raise FileNotFoundError(name)
        changed += apply_file(db, path, name)
    return changed


def main():
    from argparse import ArgumentParser

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Directory of downloaded USPTO ZIP files")
    parser.add_argument("database", type=Path, help="Separate pilot SQLite file")
    parser.add_argument("--annual-part", action="append", default=[], help="Exact annual ZIP filename")
    parser.add_argument("--start", type=date.fromisoformat)
    parser.add_argument("--through", type=date.fromisoformat)
    args = parser.parse_args()
    if bool(args.start) != bool(args.through) or not (args.start or args.annual_part):
        parser.error("supply annual parts or a daily window with --start and --through")
    if any(not ANNUAL.fullmatch(name) for name in args.annual_part):
        parser.error("invalid annual filename")
    db = sqlite3.connect(args.database)
    try:
        initialize(db)
        for name in args.annual_part:
            print(name, apply_file(db, args.folder / name, name), "changes")
        if args.start:
            print("Daily changes", catch_up(db, args.folder, args.start, args.through))
        for name, created, filed, txn, filings, transactions in db.execute(
                "SELECT * FROM archive_audit ORDER BY file"):
            print(name, "XML created", created or "unknown", "latest filing", filed,
                  "latest transaction", txn, "filings after cutoff", filings,
                  "transactions after cutoff", transactions)
            if not created or filings or transactions or created[:8] > name.split("-")[1]:
                print("REVIEW annual coverage. Verify inventory and load overlapping daily feeds.")
        print("Pilot records", db.execute("SELECT COUNT(*) FROM marks").fetchone()[0])
    finally:
        db.close()


if __name__ == "__main__":
    main()
