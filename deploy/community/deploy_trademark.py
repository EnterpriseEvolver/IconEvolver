"""Deploy the isolated gateway via Azure Managed Run Command protected parameters.

The existing project key and Azure token stay in process memory. The script
prints only the HTTP result and deployment identifier, never request bodies.
"""

import argparse
import base64
from hashlib import sha256
import os
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tarfile
from urllib.error import HTTPError
from urllib.request import Request, build_opener, HTTPRedirectHandler

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from iconevolver.clients.windows.trademark_setup import saved_key
from iconevolver.providers.pinecone_trademark import TrademarkIndex


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def install_script(snapshot=None):
    from iconevolver.services.guidance_integrity import trusted_records, SNAPSHOT_SHA256
    if snapshot is None:
        snapshot = (Path(os.environ["LOCALAPPDATA"]) / "IconEvolver" / "Backups" / "Pinecone"
                    / "uspto-guidance-v1-20261229" / "guidance.json")
    trusted_records(snapshot)
    files = [ROOT / "src/iconevolver" / name for name in (
        "__init__.py", "version.py", "trademark_server.py", "guidance_audit.py", "domain/__init__.py", "domain/intent.py",
        "credentials/__init__.py", "credentials/store.py", "discovery/__init__.py", "discovery/network.py",
        "providers/__init__.py", "providers/pinecone_trademark.py", "services/__init__.py",
        "services/guidance_integrity.py", "services/trademark_corpus.py", "services/trademark_retrieval.py",
    )]
    files += [ROOT / "deploy/community" / name for name in (
        "iconevolver-guidance-audit.service", "iconevolver-guidance-audit.timer", "install-trademark.sh", "iconevolver-trademark.service", "trademark.nginx.conf",
    )]
    archive = BytesIO()
    with tarfile.open(fileobj=archive, mode="w:gz") as tar:
        member = tarfile.TarInfo("guidance.json")
        raw = snapshot.read_bytes()
        if sha256(raw).hexdigest() != SNAPSHOT_SHA256:
            raise ValueError("Backup changed during packaging.")
        member.size, member.mode = len(raw), 0o644
        tar.addfile(member, BytesIO(raw))
        for source in sorted(files):
            data = source.read_bytes().replace(b"\r\n", b"\n")
            member = tarfile.TarInfo(source.relative_to(ROOT).as_posix())
            member.size, member.mode = len(data), 0o644
            tar.addfile(member, BytesIO(data))
    payload = base64.b64encode(archive.getvalue()).decode("ascii")
    return ("#!/usr/bin/env bash\nset -euo pipefail\n"
            "staging=$(mktemp -d /var/tmp/iconevolver-trademark.XXXXXXXX)\n"
            "trap 'rm -rf -- \"$staging\"' EXIT\n"
            "base64 --decode <<'BUNDLE' | tar -xzf - -C \"$staging\"\n"
            + payload + "\nBUNDLE\n"
            "bash \"$staging/deploy/community/install-trademark.sh\"\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--azure-cli", type=Path, required=True)
    parser.add_argument("--resource-group", default="iconpress-community-pilot")
    parser.add_argument("--vm", default="iconpress-community-vm")
    parser.add_argument("--command-name", default="iconevolver-trademark-install")
    args = parser.parse_args()
    try:
        key = saved_key()
        if not key:
            raise ValueError("No locally saved Pinecone project credential")
        info = TrademarkIndex(key).describe()
        if not info.get("status", {}).get("ready"):
            raise ValueError("Index not ready")
        host = info["host"]
        cli = str(args.azure_cli.resolve())
        vm = json.loads(subprocess.check_output([cli, "vm", "show", "-g", args.resource_group,
                                                "-n", args.vm, "--query", "{id:id,location:location}",
                                                "-o", "json", "--only-show-errors"]))
        auth = json.loads(subprocess.check_output([cli, "account", "get-access-token",
                                                   "--resource", "https://management.azure.com/",
                                                   "--output", "json", "--only-show-errors"]))
        target = "https://management.azure.com" + vm["id"] + "/runCommands/" + args.command_name + "?api-version=2025-04-01"
        body = {"location": vm["location"], "properties": {
            "source": {"script": install_script()},
            "parameters": [{"name": "ICONEVOLVER_PINECONE_HOST", "value": host}],
            "protectedParameters": [{"name": "ICONEVOLVER_PINECONE_KEY", "value": key}],
            "asyncExecution": False, "timeoutInSeconds": 300, "treatFailureAsDeploymentFailure": True,
        }}
        request = Request(target, data=json.dumps(body).encode(), method="PUT", headers={
            "Authorization": "Bearer " + auth["accessToken"], "Content-Type": "application/json",
        })
        with build_opener(NoRedirect()).open(request, timeout=60) as result:
            print(f"Azure Managed Run Command HTTP {result.status}; command: {args.command_name}")
    except HTTPError as exc:
        raise SystemExit(f"Azure Managed Run Command HTTP {exc.code}; protected payload retained only in memory.") from None
    except Exception as exc:
        raise SystemExit(f"Deployment preparation or request failed ({type(exc).__name__}). No credential was printed.") from None


if __name__ == "__main__":
    main()
