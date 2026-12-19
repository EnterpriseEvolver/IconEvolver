"""Bounded itch.io and GitHub adapters for the publishing service."""
from base64 import b64decode, b64encode, urlsafe_b64encode
from hashlib import sha256
import json
import time
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener

from iconevolver.services.community import NoRedirect
from iconevolver.services.community_pack import MAX_CATALOG, MAX_PACK, positive_id


# Exact host returned by itch.io for its hosted public downloads. Other R2
# accounts can serve arbitrary files and must not match this exception.
ITCH_R2_DOWNLOAD_HOST = "itchio-mirror.cb031a832f44726753d6267436f3b414.r2.cloudflarestorage.com"


class ProviderError(Exception):
    pass


def b64url(value):
    return urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


class Http:
    def __init__(self, opener=None):
        self.open = opener or build_opener(NoRedirect()).open

    def request(self, url, *, method="GET", data=None, headers=None, limit=2_200_000):
        request = Request(url, data=data, method=method,
                          headers={"User-Agent": "IconEvolver-Community", **(headers or {})})
        try:
            with self.open(request, timeout=10) as response:
                raw = response.read(limit + 1)
                if len(raw) > limit:
                    raise ProviderError("Provider response exceeds the size limit.")
                return response.status, response.headers, raw
        except HTTPError as exc:
            with exc:
                return exc.code, exc.headers, b""
        except (ValueError, OSError) as exc:
            raise ProviderError("Could not reach the provider. Try again.") from exc

    def json(self, url, *, allowed=(200,), **kwargs):
        status, _, raw = self.request(url, **kwargs)
        if status not in allowed:
            raise ProviderError(f"Provider rejected the request (HTTP {status}).")
        try:
            value = json.loads(raw) if raw else {}
        except (ValueError, RecursionError) as exc:
            raise ProviderError("Invalid provider response.") from exc
        if not isinstance(value, dict) or value.get("errors") or value.get("error"):
            raise ProviderError("Provider rejected the request. Try again.")
        return status, value


class Itch:
    api = "https://api.itch.io"

    def __init__(self, client_id, callback, http, *, profile_only=False):
        self.client_id, self.callback, self.http = client_id, callback, http
        self.scope = "profile:me" if profile_only else "profile:me profile:games game:view:uploads"

    def authorize_url(self, state, verifier):
        return "https://itch.io/user/oauth?" + urlencode({
            "client_id": self.client_id, "redirect_uri": self.callback, "response_type": "code",
            "scope": self.scope, "state": state,
            "code_challenge": b64url(sha256(verifier.encode("ascii")).digest()), "code_challenge_method": "S256",
        })

    def exchange(self, code, verifier):
        body = urlencode({"grant_type": "authorization_code", "code": code, "code_verifier": verifier,
                          "redirect_uri": self.callback, "client_id": self.client_id}).encode("ascii")
        _, data = self.http.json(self.api + "/oauth/token", method="POST", data=body,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
        token = data.get("access_token")
        if (not isinstance(token, str) or not 1 <= len(token) <= 2048 or not token.isascii()
                or not token.isprintable() or any(char.isspace() for char in token)):
            raise ProviderError("itch.io did not return a valid access token.")
        _, profile = self.get("/profile", token)
        user = profile.get("user")
        if not isinstance(user, dict) or not positive_id(user.get("id")):
            raise ProviderError("itch.io did not return a valid account ID.")
        return user["id"], token

    def get(self, path, token, *, action="read the itch.io profile"):
        try:
            return self.http.json(self.api + path, headers={"Authorization": "Bearer " + token})
        except ProviderError as exc:
            raise ProviderError(f"Could not {action}. {exc}") from None

    def publishable_projects(self, token):
        _, profile = self.get("/profile/games", token, action="read your itch.io projects")
        games = profile.get("games")
        if not isinstance(games, list):
            raise ProviderError("itch.io did not return the account's projects.")
        return {row["url"].rstrip("/"): row for row in games
                if isinstance(row, dict) and isinstance(row.get("url"), str)
                and positive_id(row.get("id")) and row.get("published") is True and row.get("min_price") == 0}

    def archive(self, token, project, filename):
        game = self.publishable_projects(token).get(project)
        if game is None:
            raise ValueError("Use a published, free itch.io project you can edit.")
        game_id = game["id"]
        _, files = self.get(f"/games/{game_id}/uploads", token, action="read the itch.io project's uploads")
        uploads = files.get("uploads")
        if not isinstance(uploads, list):
            raise ProviderError("itch.io did not return the project's files.")
        matches = [row for row in uploads if isinstance(row, dict) and row.get("filename") == filename]
        if len(matches) != 1:
            raise ValueError("Upload the ZIP to itch.io first, then enter its exact filename.")
        upload = matches[0]
        upload_id, size = upload.get("id"), upload.get("size")
        traits = upload.get("traits", {})
        if (not positive_id(upload_id) or not positive_id(size) or size > MAX_PACK
                or upload.get("storage") != "hosted" or upload.get("type") != "default"
                or upload.get("game_id") != game_id or upload.get("hidden")
                or upload.get("min_price", 0) not in (None, 0) or upload.get("price", 0) not in (None, 0)
                or not isinstance(traits, (dict, list))
                or (isinstance(traits, list) and any(flag in traits for flag in ("hidden", "p_hide")))
                or (isinstance(traits, dict) and (traits.get("hidden") or traits.get("p_hide")))):
            raise ValueError("Use a visible, free ZIP hosted by itch.io, up to 10 MB.")
        status, headers, raw = self.http.request(f"{self.api}/uploads/{upload_id}/download",
                                               headers={"Authorization": "Bearer " + token}, limit=MAX_PACK)
        if status in (301, 302, 303, 307, 308):
            url = headers.get("Location", "")
            parsed = urlsplit(url)
            host = parsed.hostname or ""
            approved = host.endswith(".itch.zone") or host == ITCH_R2_DOWNLOAD_HOST
            if parsed.scheme != "https" or parsed.netloc != host or not approved:
                raise ProviderError("itch.io returned a download host outside its approved CDN.")
            status, _, raw = self.http.request(url, limit=MAX_PACK)
        if status != 200:
            raise ProviderError(f"itch.io returned HTTP {status} while fetching the ZIP. Check visibility and retry.")
        if len(raw) != size:
            raise ProviderError("The itch.io download size differs from its upload record. Check the file and retry.")
        return upload_id, raw


class GitHubCatalog:
    api = "https://api.github.com"

    def __init__(self, app_id, installation_id, private_key_path, repository, branch, http):
        from cryptography.hazmat.primitives.serialization import load_pem_private_key
        from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey

        self.key = load_pem_private_key(private_key_path.read_bytes(), password=None)
        if not isinstance(self.key, RSAPrivateKey):
            raise ValueError("GitHub App signing requires an RSA private key.")
        self.app_id, self.installation_id = app_id, installation_id
        self.path = self.api + f"/repos/{repository}/contents/catalog.json"
        self.name, self.branch, self.http = repository.split("/")[1], branch, http

    def _jwt(self):
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import padding

        now = int(time.time())
        claims = {"iat": now - 60, "exp": now + 480, "iss": self.app_id}
        body = b64url(b'{"alg":"RS256","typ":"JWT"}') + "." + b64url(json.dumps(claims).encode("ascii"))
        return body + "." + b64url(self.key.sign(body.encode("ascii"), padding.PKCS1v15(), hashes.SHA256()))

    @staticmethod
    def headers(bearer):
        return {"Authorization": "Bearer " + bearer, "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json"}

    def publish(self, data):
        _, access = self.http.json(self.api + f"/app/installations/{self.installation_id}/access_tokens",
                                   allowed=(201,), method="POST", headers=self.headers(self._jwt()),
                                   data=json.dumps({"repositories": [self.name],
                                                    "permissions": {"contents": "write"}}).encode())
        token = access.get("token")
        if not isinstance(token, str) or not token:
            raise ProviderError("GitHub did not return a catalog installation token.")
        headers = self.headers(token)
        status, previous = self.http.json(self.path + "?" + urlencode({"ref": self.branch}),
                                          allowed=(200, 404), headers=headers)
        body = {"branch": self.branch, "message": "Update public IconEvolver Community catalog",
                "content": b64encode(data).decode("ascii")}
        if status == 200:
            try:
                current = b64decode("".join(previous["content"].split()), validate=True)
                if len(current) > MAX_CATALOG or previous.get("type") != "file":
                    raise ValueError
                if current == data:
                    return
                if json.loads(current)["generation"] >= json.loads(data)["generation"]:
                    raise ValueError
                body["sha"] = previous["sha"]
            except (KeyError, ValueError, TypeError, AttributeError, RecursionError) as exc:
                raise ProviderError("The GitHub catalog has an unexpected or newer generation.") from exc
        self.http.json(self.path, allowed=(200, 201), method="PUT", headers=headers, data=json.dumps(body).encode())
