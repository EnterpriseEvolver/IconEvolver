"""Build a credential-free Azure Run Command script from the current checkout."""

import argparse
from base64 import b64encode
from io import BytesIO
from pathlib import Path
import re
import subprocess
import tarfile
import textwrap


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", help="The public DNS name assigned to the VM")
    parser.add_argument("output", type=Path, help="Directory for deployment artifacts")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", args.host):
        parser.error("Use the Azure VM's DNS name without a scheme or port.")

    root = Path(__file__).resolve().parents[2]
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    requirements = output / "requirements.txt"
    subprocess.run(["uv", "export", "--locked", "--offline", "--extra", "community", "--no-dev",
                    "--no-emit-project", "--format", "requirements-txt", "--output-file", str(requirements),
                    "--quiet"], cwd=root, check=True)

    bundle_dir = (root / "src" / "iconevolver", root / "policy", Path(__file__).resolve().parent)
    suffixes = {".py", ".json", ".sh", ".service", ".timer", ".example"}
    inputs = [(path, path.relative_to(root)) for directory in bundle_dir for path in directory.rglob("*")
              if path.is_file() and path.suffix in suffixes]
    inputs.append((requirements, Path("requirements.txt")))
    archive_path = output / "publisher.tar.gz"
    with tarfile.open(archive_path, "w:gz") as archive:
        for source, member_name in sorted(inputs, key=lambda item: item[1].as_posix()):
            data = source.read_bytes().replace(b"\r\n", b"\n")
            member = tarfile.TarInfo(member_name.as_posix())
            member.size = len(data)
            member.mode = 0o644
            archive.addfile(member, BytesIO(data))

    payload = "\n".join(textwrap.wrap(b64encode(archive_path.read_bytes()).decode("ascii"), 100))
    script = ("#!/usr/bin/env bash\nset -euo pipefail\n"
              "staging=$(mktemp -d /var/tmp/iconpress-deploy.XXXXXXXX)\n"
              "trap 'rm -rf -- \"$staging\"' EXIT\n"
              "base64 --decode <<'PUBLISHER_BUNDLE' | tar -xzf - -C \"$staging\"\n"
              f"{payload}\nPUBLISHER_BUNDLE\nexport ICONPRESS_HOST={args.host}\n"
              "bash \"$staging/deploy/community/bootstrap-azure.sh\"\n")
    (output / "install-azure.sh").write_bytes(script.encode("ascii"))
    print(f"Publisher bundle prepared with {len(inputs)} files, {archive_path.stat().st_size:,} bytes.")


if __name__ == "__main__":
    main()
