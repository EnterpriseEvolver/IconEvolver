"""Build the Windows x64 Tcl and CPython dependencies from verified archives.

No replacement in the developer's interpreter or an existing release. Only
pinned inputs belong in build/native-cache. See docs/BUILD-01.md.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "build/native-cache"
PINS = Path(__file__).with_name("native-sources.json")
TARGETS = {"sqlite3.dll": "3.55.0", "zlib1.dll": "1.4"}


def digest(path):
    with path.open("rb") as stream:
        return sha256(stream.read()).hexdigest()


def prepare(work):
    pins = json.loads(PINS.read_text("utf8"))
    for name, entry in pins.items():
        archive = CACHE / name
        if not archive.is_file() or digest(archive) != entry["sha256"]:
            raise SystemExit(f"Missing or altered {name}. See docs/BUILD-01.md.")
    destination = work / "native"
    destination.mkdir(exist_ok=True)
    env = dict(os.environ, ZIG_GLOBAL_CACHE_DIR=str(CACHE / "zig-global"),
               ZIG_LOCAL_CACHE_DIR=str(CACHE / "zig-local"))
    for var in ("ZIG_GLOBAL_CACHE_DIR", "ZIG_LOCAL_CACHE_DIR"):
        Path(env[var]).mkdir(exist_ok=True)
    with TemporaryDirectory(dir=work) as folder:
        tmp = Path(folder)
        for name in pins:
            path = CACHE / name
            if name.endswith(".tar.gz"):
                with tarfile.open(path) as tar:
                    for member in tar:
                        if member.isfile():
                            safe = tarfile.data_filter(member, tmp)
                            target = (tmp / safe.name).resolve()
                            if not target.is_relative_to(tmp):
                                raise ValueError("Invalid dependency path")
                            target.parent.mkdir(parents=True, exist_ok=True)
                            with tar.extractfile(member) as source, target.open("xb") as out:
                                shutil.copyfileobj(source, out)
            else:
                with ZipFile(path) as z:
                    for member in z.infolist():
                        if member.is_dir():
                            continue
                        target = (tmp / member.filename).resolve()
                        if not target.is_relative_to(tmp):
                            raise ValueError("Invalid toolchain entry")
                        target.parent.mkdir(parents=True, exist_ok=True)
                        with z.open(member) as source, target.open("xb") as output:
                            shutil.copyfileobj(source, output)
        cc = [str(tmp / "ziglang/zig.exe"), "cc", "-target", "x86_64-windows-gnu",
              "-O2", "-fstack-protector-strong", "-shared", "-DNDEBUG"]
        sqlite = tmp / "sqlite-amalgamation-3550000"
        # FTS5 and loadable extension SQL are unnecessary for the desktop.
        # CPython's _sqlite3 still needs the C load-extension exports.
        (sqlite / "version.rc").write_text("""
#include <winver.h>
1 VERSIONINFO
FILEVERSION 3,55,0,0
PRODUCTVERSION 3,55,0,0
FILEOS VOS_NT_WINDOWS32
FILETYPE VFT_DLL
BEGIN
 BLOCK "StringFileInfo"
 BEGIN
  BLOCK "040904B0"
  BEGIN
   VALUE "FileDescription", "SQLite library (IconEvolver build without FTS5)"
   VALUE "FileVersion", "3.55.0.0"
   VALUE "ProductName", "SQLite"
   VALUE "ProductVersion", "3.55.0"
   VALUE "OriginalFilename", "sqlite3.dll"
   VALUE "CompanyName", "SQLite Development Team"
  END
 END
 BLOCK "VarFileInfo"
 BEGIN
  VALUE "Translation", 0x409, 1200
 END
END
""", encoding="ascii")
        subprocess.run([*cc, "-DSQLITE_API=__declspec(dllexport)", "-DSQLITE_THREADSAFE=1",
                        "-DSQLITE_ENABLE_COLUMN_METADATA", "-DSQLITE_ENABLE_RTREE",
                        "-DSQLITE_ENABLE_MATH_FUNCTIONS", "-DSQLITE_ENABLE_DBSTAT_VTAB",
                        "sqlite3.c", "version.rc", "-o", str(destination / "sqlite3.dll")],
                       env=env, cwd=sqlite, check=True)
        zlib = tmp / "zlib-1.4"
        units = "adler32 compress crc32 deflate gzclose gzlib gzread gzwrite infback inffast inflate inftrees trees uncompr zutil"
        subprocess.run([*cc, "-DWIN32", "-DZLIB_DLL", "-I.", *(u + ".c" for u in units.split()),
                        "win32/zlib.def", "win32/zlib1.rc", "-o", str(destination / "zlib1.dll")],
                       env=env, cwd=zlib, check=True)
        shutil.copyfile(zlib / "LICENSE", destination / "zlib-LICENSE.txt")
        shutil.copyfile(tmp / "ziglang/LICENSE", destination / "Zig-LICENSE.txt")
    subprocess.run([sys.executable, "-I", str(Path(__file__).resolve()), str(destination)], check=True)
    return destination


def check_fts5_absent(db):
    """Fail closed on a runtime module, even when compile flags claim it is disabled."""
    import sqlite3

    modules = {name.casefold() for (name,) in db.execute("SELECT name FROM pragma_module_list")}
    if not modules or "fts5" in modules or "fts5vocab" in modules:
        raise ValueError("Missing SQLite module inventory or FTS5 present")
    try:
        db.execute("create virtual table probe using fts5(body)")
    except sqlite3.OperationalError as error:
        if str(error) != "no such module: fts5":
            raise
        return {"fts5": "absent", "fts5_creation": str(error), "modules": sorted(modules)}
    else:
        raise ValueError("FTS5 is available")


def probe(folder):
    # Run in a fresh process so a previously loaded interpreter DLL cannot pass.
    import ctypes

    sqlite = ctypes.CDLL(str(folder / "sqlite3.dll"))
    zlib = ctypes.CDLL(str(folder / "zlib1.dll"))
    zlib.zlibVersion.restype = ctypes.c_char_p
    if zlib.zlibVersion() != b"1.4":
        raise ValueError("Unexpected zlib version")
    import sqlite3

    # Bind Python's SQL probe to the pinned binary, including its upstream source ID.
    sqlite.sqlite3_sourceid.restype = ctypes.c_char_p
    db = sqlite3.connect(":memory:")
    try:
        if sqlite3.sqlite_version != "3.55.0" or db.execute(
                "select sqlite_compileoption_used('ENABLE_FTS5')").fetchone() != (0,):
            raise ValueError("Unexpected SQLite version or feature set")
        if db.execute("SELECT sqlite_source_id()").fetchone() != (sqlite.sqlite3_sourceid().decode("ascii"),):
            raise ValueError("SQLite runtime source mismatch")
        outcome = check_fts5_absent(db)
        db.execute("create table probe (v text)")
        db.execute("insert into probe values (?)", ("ready",))
        if db.execute("select v from probe").fetchone() != ("ready",):
            raise ValueError("SQLite readback failed")
        if not sqlite.sqlite3_threadsafe():
            raise ValueError("SQLite requires thread safety")
        outcome.update(fts5_compile_option=False, sqlite_version=sqlite3.sqlite_version,
                       source_id=db.execute("select sqlite_source_id()").fetchone()[0],
                       sqlite_sha256=digest(folder / "sqlite3.dll"))
        print(json.dumps(outcome, sort_keys=True))
    finally:
        db.close()


def check_pillow_payload(names):
    """Reject ImageMath in either PYZ module notation or filesystem notation."""
    for name in names:
        parts = name.lower().replace(chr(92), ".").replace("/", ".").split(".")
        if {"imagemath", "_imagingmath"}.intersection(parts):
            raise ValueError("Unexpected Pillow arithmetic module in frozen application")


def inspect_frozen(bundle, name):
    """Inspect both the bootloader archive and embedded Python namespace."""
    from PyInstaller.archive.readers import CArchiveReader

    archive = CArchiveReader(str(bundle / (name + ".exe")))
    check_pillow_payload(archive.toc)
    modules = archive.open_embedded_archive("PYZ.pyz").toc
    if "PIL.Image" not in modules:
        raise ValueError("Missing Pillow coverage in PYZ")
    check_pillow_payload(modules)
    check_pillow_payload(p.name for p in bundle.rglob("*") if p.is_file())
    return archive


def freeze(command, work, bundle, name, single):
    """Resolve DLL paths before PyInstaller creates either kind of archive."""
    native = prepare(work)
    # Use the pinned PyInstaller spec generator. Replace source paths in the
    # analyzed table before PYZ/EXE/COLLECT. Reject unexpected layouts.
    spec = work / (name + ".spec")
    args = command[3:]
    for flag in ("--workpath", "--distpath"):
        index = args.index(flag)
        del args[index:index + 2]
    subprocess.run([sys.executable, "-c", "from PyInstaller.utils.cliutils.makespec import run; run()",
                    *args], cwd=ROOT, check=True)
    generated = spec.read_text("utf8")
    if generated.count("pyz = PYZ(") != 1:
        raise ValueError("Review the changed PyInstaller spec format.")
    override = f"""
overrides = {{key: str(Path({str(native)!r}) / key) for key in {tuple(TARGETS)!r}}}
if sorted(key.lower() for key, _, _ in a.binaries if key.lower() in overrides) != sorted(overrides):
    raise ValueError('Unexpected Python/Tcl native dependencies')
a.binaries = [(key, overrides.get(key.lower(), src), kind) for key, src, kind in a.binaries]
"""
    spec.write_text(generated.replace("pyz = PYZ(", "from pathlib import Path\n" + override + "\npyz = PYZ("), "utf8")
    subprocess.run(command[:3] + ["--distpath", str(bundle if single else bundle.parent),
                                  "--workpath", str(work / "pyinstaller"), str(spec)], cwd=ROOT, check=True)
    archive = inspect_frozen(bundle, name)
    if single:
        files = {key: archive.extract(key) for key in archive.toc if Path(key).name.lower() in TARGETS}
    else:
        files = {p.relative_to(bundle / "_internal").as_posix(): p.read_bytes()
                 for p in (bundle / "_internal").rglob("*") if p.name.lower() in TARGETS}
    if set(files) != set(TARGETS) or any(sha256(files[k]).hexdigest() != digest(native / k) for k in TARGETS):
        raise ValueError("Frozen native libraries differ from the tested build.")
    for notice in native.glob("*-LICENSE.txt"):
        shutil.copyfile(notice, bundle / notice.name)
    return {k: {"version": version, "sha256": digest(native / k)} for k, version in TARGETS.items()}


if __name__ == "__main__":
    probe(Path(sys.argv[1]).resolve())
