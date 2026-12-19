"""Register an explicitly authorized client and retain its secret in Windows vault.

Run with build/.venv-packaging Python (existing pywin32-ctypes dependency).
Contact email is read from stdin, never written to reports or command arguments.
No browser cookies, redirects, automatic challenges or production app changes.
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from iconevolver.discovery.network import PinnedHTTPS, public_address

DESCRIPTION = (
    "IconEvolver is a Windows desktop prototype helping individual developers find candidate "
    "images for application and shortcut icons and understand their licensing obligations. "
    "It uses bounded interactive Openverse image-metadata searches (1-20 results; no bulk "
    "scraping), corroborates exact file-level license metadata against Wikimedia Commons, "
    "and displays creator/source, exact license/version, attribution and share-alike "
    "obligations, evidence and deterministic eligible/review/blocked explanations based "
    "on intended use. It does not claim ownership verification or legal clearance. "
    "Initial access is for a personal/course prototype and low-volume evaluation. "
    "A future standalone release is being evaluated; client secrets will not be bundled "
    "or shared with end users. Expanded access, if needed, would be requested separately."
)


class WindowsVault:
    def __init__(self):
        from win32ctypes.pywin32 import win32cred
        self.api = win32cred

    def save(self, target, credentials):
        content = json.dumps(credentials)
        if len(content.encode("utf-16-le")) > 2560:
            raise ValueError("Credential blob too large")
        self.api.CredWrite({"Type": self.api.CRED_TYPE_GENERIC, "TargetName": target,
                            "UserName": "Openverse OAuth client", "CredentialBlob": content,
                            "Persist": self.api.CRED_PERSIST_LOCAL_MACHINE}, 0)
        blob = self.api.CredRead(target, self.api.CRED_TYPE_GENERIC)["CredentialBlob"]
        if isinstance(blob, bytes):
            blob = blob.decode("utf-16-le")
        if json.loads(blob) != credentials:
            raise ValueError("Vault verification failed")

    def check(self):
        target = "IconEvolver/Openverse/storage-check-" + uuid.uuid4().hex
        # A new random target is used; no existing user credential is touched.
        self.save(target, {"client_id": "synthetic", "client_secret": "synthetic"})
        self.api.CredDelete(target, self.api.CRED_TYPE_GENERIC, 0)


def registration_request(payload):
    connection = None
    try:
        deadline = time.monotonic() + 15
        address = public_address("api.openverse.org")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError
        connection = PinnedHTTPS("api.openverse.org", address, remaining)
        connection.request("POST", "/v1/auth_tokens/register/", body=json.dumps(payload).encode(), headers={
            "Content-Type": "application/json", "Accept": "application/json", "Accept-Encoding": "identity",
            "User-Agent": "IconEvolver/0.1 (license metadata research; https://EnterpriseEvolver.ai/iconevolver)"})
        response = connection.getresponse()
        result = {"http_status": response.status,
                  "json_response": response.getheader("Content-Type", "").split(";", 1)[0].strip().lower() == "application/json",
                  "challenge_header": response.getheader("cf-mitigated", "").lower() == "challenge"}
        if response.status != 201 or not result["json_response"]:
            return result, None
        if response.getheader("Content-Encoding", "identity") != "identity":
            raise ValueError("Compressed response refused")
        raw = bytearray()
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError
            if connection.sock:
                connection.sock.settimeout(remaining)
            chunk = response.read1(min(16384, 65537 - len(raw)))
            if not chunk:
                break
            raw.extend(chunk)
            if len(raw) > 65536:
                raise ValueError("Response exceeded bound")
        return result, json.loads(raw)
    finally:
        if connection is not None:
            connection.close()


def curl_registration_request(payload):
    """Use the API's documented standard cURL client; no cookies or redirects."""
    run = subprocess.run([
        "curl.exe", "--silent", "--show-error", "--include", "--proto", "=https",
        "--noproxy", "*", "--max-time", "15", "--max-filesize", "65536",
        "--json", "@-", "--write-out", "\n%{http_code}",
        "https://api.openverse.org/v1/auth_tokens/register/"],
        input=json.dumps(payload).encode(), capture_output=True, timeout=20)
    if run.returncode != 0:
        raise RuntimeError("cURL request failed")
    response, status = run.stdout.rsplit(b"\n", 1)
    headers, _, body = response.partition(b"\r\n\r\n")
    header_text = headers.decode("latin-1").lower()
    info = {"http_status": int(status), "json_response": "content-type: application/json" in header_text,
            "challenge_header": "cf-mitigated: challenge" in header_text}
    return info, json.loads(body) if info["http_status"] == 201 and info["json_response"] else None


def register(email, vault, send=registration_request, name=None):
    report = {"attempted_at_utc": datetime.now(timezone.utc).isoformat(),
              "application_name": name or "IconEvolver-desktop-M3-" + uuid.uuid4().hex[:12],
              "registration_created": False, "credentials_stored": False}
    try:
        if not isinstance(email, str) or len(email) > 254 or email.count("@") != 1 or any(ord(c) < 33 for c in email):
            raise ValueError("Invalid contact email")
        vault.check()  # Establish usable secure storage BEFORE requesting one-time credentials.
        report["secure_storage_ready"] = True
        report["response"], payload = send({"name": report["application_name"], "description": DESCRIPTION, "email": email})
        if report["response"]["http_status"] != 201:
            report["outcome"] = "Registration not completed; endpoint rejected or challenged the request."
            return report
        report["registration_created"] = True
        credentials = {key: payload[key] for key in ("client_id", "client_secret")}
        if not all(isinstance(value, str) and value for value in credentials.values()):
            raise ValueError("Invalid registration response")
        target = "IconEvolver/Openverse/" + report["application_name"]
        vault.save(target, credentials)
        report.update(credentials_stored=True, credential_target=target, email_verification_required=True,
                      outcome="Client registered; credentials saved in Windows Credential Manager. Verify email next.")
    except Exception:
        report["outcome"] = "Registration could not be completed safely; exception and response details omitted."
    return report


if __name__ == "__main__":
    output = ROOT / "docs" / "openverse-registration-result.json"
    if output.is_file():
        previous = json.loads(output.read_text(encoding="utf-8"))
        if previous.get("registration_created"):
            print(json.dumps({"outcome": "A client was already created. Use its saved credentials; no duplicate registration attempted."}))
            sys.exit(0)
    email = sys.stdin.readline().strip()
    try:
        report = register(email, WindowsVault(), send=curl_registration_request if "--curl" in sys.argv else registration_request)
    except Exception:
        report = {"registration_created": False, "credentials_stored": False, "outcome": "Secure storage unavailable; no registration attempted."}
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
