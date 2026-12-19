"""Offline Community posting and moderation with synthetic artwork and providers."""
from dataclasses import replace
from contextlib import closing
from hashlib import sha256
from io import BytesIO
from urllib.parse import parse_qs, urlencode, urlsplit
from unittest.mock import Mock
from zipfile import ZipFile

import pytest

from test_editing import editing
from test_advisor import record
from iconevolver.community_server import __main__ as server
from iconevolver.community_server.providers import Itch, ProviderError
from iconevolver.community_server.store import CatalogStore
from iconevolver.community_server.web import Publisher
from iconevolver.domain.verification import fingerprint
from iconevolver.services import community, community_pack, itch
from iconevolver.services.editing import EditingError

ORIGIN = "https://community.example.com"
RAW = "https://raw.githubusercontent.com/test/community/main/catalog.json"
FORM = dict(title="Synthetic icon", creator="Tester", project="https://tester.itch.io/icons",
            filename="test.zip", keywords="circle, orange", consent="yes", community_rules="yes")


def test_legacy_branded_pack_remains_exactly_validated(editing, tmp_path):
    service, _, prefs, config, editor, *_ = editing
    editor.create.return_value = editor.edit.return_value
    result = service.create(prefs, "synthetic compatibility artwork", config)
    pack = service.export_community(result.handle, prefs, tmp_path / "legacy.zip", consent=True)
    with ZipFile(BytesIO(pack.read_bytes())) as archive:
        contents = {name: archive.read(name) for name in archive.namelist()}
    current = community_pack.read_pack(pack.read_bytes())
    contents["LICENSE.txt"] = contents["LICENSE.txt"].replace(b"IconEvolver", b"IconPress")
    assert community_pack.read_pack(community_pack.zip_bytes(contents)) == current
    contents["LICENSE.txt"] += b"Unverified replacement terms"
    with pytest.raises(ValueError, match="license notice differs"):
        community_pack.read_pack(community_pack.zip_bytes(contents))


@pytest.mark.parametrize("flag", [None, "0", "true"])
def test_publisher_requires_independent_server_opt_in(tmp_path, monkeypatch, flag):
    database = tmp_path / "private.db"
    monkeypatch.setenv("ICONEVOLVER_COMMUNITY_DB", str(database))
    monkeypatch.setenv("ICONEVOLVER_COMMUNITY_PORTAL", ORIGIN)
    if flag is None:
        monkeypatch.delenv("ICONEVOLVER_COMMUNITY_SERVER_ENABLED", raising=False)
    else:
        monkeypatch.setenv("ICONEVOLVER_COMMUNITY_SERVER_ENABLED", flag)
    db, github = Mock(), Mock()
    monkeypatch.setattr(server, "CatalogStore", db)
    monkeypatch.setattr(server, "GitHubCatalog", github)
    with pytest.raises(server.PublisherDisabled):
        server.create_app()
    db.assert_not_called()
    github.assert_not_called()
    assert not database.exists()


@pytest.mark.parametrize("systemd_credential", [False, True])
def test_publisher_honors_configured_https_origin_and_catalog_repository(tmp_path, monkeypatch, systemd_credential):
    origin = "https://custom.example.com"
    database = tmp_path / "private.db"
    for name, value in {
        "SERVER_ENABLED": "1", "PORTAL": origin + "/", "REPO": "test/custom-catalog", "BRANCH": "main",
        "OWNER_ID": "31", "GITHUB_APP_ID": "32", "GITHUB_INSTALLATION_ID": "33", "DB": str(database),
        "ITCH_CLIENT_ID": "synthetic-client",
    }.items():
        monkeypatch.setenv("ICONEVOLVER_COMMUNITY_" + name, value)
    if systemd_credential:
        monkeypatch.delenv("ICONEVOLVER_COMMUNITY_GITHUB_KEY_PATH", raising=False)
        monkeypatch.setenv("CREDENTIALS_DIRECTORY", str(tmp_path))
        expected_key = tmp_path / "github-app.pem"
    else:
        expected_key = tmp_path / "app.pem"
        monkeypatch.setenv("ICONEVOLVER_COMMUNITY_GITHUB_KEY_PATH", str(expected_key))
    github = Mock()
    monkeypatch.setattr(server, "GitHubCatalog", github)
    publisher = server.create_app()
    assert publisher.origin == origin and publisher.itch.callback == origin + "/oauth/callback"
    assert database.exists() and publisher.store.role(31) == "owner"
    assert github.call_args.args[2] == expected_key
    assert github.call_args.args[3:5] == ("test/custom-catalog", "main")


def test_identity_setup_uses_profile_only_and_guards_writes(tmp_path):
    provider = Itch("client", ORIGIN + "/oauth/callback", Mock(), profile_only=True)
    assert parse_qs(urlsplit(provider.authorize_url("state", "verifier")).query)["scope"] == ["profile:me"]
    store = CatalogStore(tmp_path / "identity.db", None)
    app = Publisher(store, provider, Mock(), ORIGIN, identity_only=True)
    browser, csrf = login(app, 31)
    meta, page = call(app, cookie=browser)
    assert meta["status"] == 200 and b"itch.io account 31" in page and b"Post to Community" not in page
    meta, _ = call(app, "/post", values=FORM | {"csrf": csrf}, cookie=browser)
    assert meta["status"] == 403
    provider.http.json.assert_not_called()
    app.github.publish.assert_not_called()


def call(app, path="/", *, values=None, cookie="", origin=ORIGIN):
    request = urlsplit(path)
    data = urlencode(values or {}).encode()
    metadata = {}
    env = {"REQUEST_METHOD": "POST" if values is not None else "GET", "PATH_INFO": request.path,
           "QUERY_STRING": request.query, "HTTP_COOKIE": cookie, "HTTP_ORIGIN": origin,
           "CONTENT_LENGTH": str(len(data)), "CONTENT_TYPE": "application/x-www-form-urlencoded",
           "wsgi.input": BytesIO(data)}

    def start(status, headers):
        metadata.update(status=int(status.split()[0]), headers=dict(headers))

    return metadata, b"".join(app(env, start))


class GitHub:
    raw = b""
    broken = False

    def publish(self, raw):
        if self.broken:
            raise ProviderError("synthetic failure")
        self.raw = raw


class ItchMock:
    def __init__(self, raw, filename=FORM["filename"]):
        self.raw, self.filename = raw, filename

    def archive(self, token, project, filename):
        assert token == "synthetic-access-token"
        assert project == FORM["project"] and filename == self.filename
        return 17, self.raw


def login(app, account):
    key, csrf = f"synthetic-session-{account}", f"synthetic-csrf-{account}"
    app.sessions.put(key, (account, "synthetic-access-token", csrf), 60)
    return f"__Host-iconevolver={key}", csrf


def test_community_rules_are_public_and_unconfirmed_posts_never_fetch_uploads(tmp_path):
    provider = Mock()
    app = Publisher(CatalogStore(tmp_path / "rules.db", 1), provider, GitHub(), ORIGIN)
    status, rules = call(app, "/rules")
    assert status["status"] == 200
    assert b"nudity" in rules and b"graphic real-world violence" in rules
    assert b"reviewed manually" in rules and b"no automatic content screening" in rules
    assert b"Reports are public" in rules and b"require a GitHub account" in rules
    assert b"https://github.com/EnterpriseEvolver/IconEvolver/issues/new?" in rules
    _, public = call(app)
    assert b'href="/rules"' in public and b"Report Community content" in public
    author, csrf = login(app, 2)
    for flag in (None, "no"):
        values = FORM | {"csrf": csrf}
        if flag is None:
            values.pop("community_rules")
        else:
            values["community_rules"] = flag
        status, body = call(app, "/post", values=values, cookie=author)
        assert status["status"] == 400 and b"family-friendly Community rules" in body
    provider.archive.assert_not_called()
    assert app.store.public_listings() == [] and app.store.generation() == 1


def test_post_other_install_and_moderator_remove(editing, tmp_path):
    service, item, prefs, config, editor, *_ = editing
    editor.create.return_value = editor.edit.return_value
    result = service.create(prefs, "synthetic private prompt", config)
    pack = service.export_community(result.handle, prefs, tmp_path / "test.zip", consent=True)
    github = GitHub()
    app = Publisher(CatalogStore(tmp_path / "state.db", 1), ItchMock(pack.read_bytes()), github, ORIGIN)
    author, csrf = login(app, 2)
    mod, mod_csrf = login(app, 3)
    owner, owner_csrf = login(app, 1)
    home, _ = call(app, cookie=author)
    assert home["headers"]["Referrer-Policy"] == "same-origin"
    public_home, _ = call(app)
    assert public_home["headers"]["Referrer-Policy"] == "no-referrer"
    response, _ = call(app, "/post", values=FORM | {"csrf": csrf}, cookie=author, origin="null")
    assert response["status"] == 403
    response, _ = call(app, "/post", values=FORM | {"csrf": csrf}, cookie=author, origin="https://other.example.com")
    assert response["status"] == 403
    response, retry_form = call(app, "/post", values=FORM | {"csrf": csrf, "consent": "no"}, cookie=author)
    assert response["status"] == 400 and b'value="test.zip"' in retry_form
    response, _ = call(app, "/post", values=FORM | {"csrf": csrf}, cookie=author)
    assert response["status"] == 200
    app.itch.publishable_projects = lambda token: {FORM["project"]: {"id": 10, "title": "Old project"},
        "https://tester.itch.io/other": {"id": 11, "title": "Other project"}}
    app.itch.get = lambda path, token: (200, {"user": {"username": "Different account"}})
    draft = "/?filename=next.zip&title=New+artwork&keywords=artwork"
    _, author_form = call(app, draft, cookie=author)
    assert b'value="Tester"' in author_form and b'/game/edit/10' in author_form
    _, owner_form = call(app, draft, cookie=owner)
    assert b'value="Different account"' in owner_form and b'/game/edit/10' not in owner_form

    def desktop_fetch(request, timeout):
        if request.full_url.startswith(RAW):
            return BytesIO(github.raw)
        response, data = call(app, "/catalog-generation")
        assert response["status"] == 200
        return BytesIO(data)

    first_snapshot, rows = community.load_shared(RAW, ORIGIN, opener=desktop_fetch)
    listing, label = rows[0]
    assert listing.zip_sha256 == sha256(pack.read_bytes()).hexdigest()
    assert label == "Shared catalog" and listing.title == FORM["title"]
    assert b"synthetic private prompt" not in github.raw and b"synthetic-access-token" not in github.raw
    response, license_page = call(app, "/license/" + listing.id)
    assert response["status"] == 200 and b"CC0 1.0 Universal" in license_page
    assert listing.zip_sha256.encode() in license_page
    values = {"id": listing.id, "reason": "Abuse report", "csrf": mod_csrf}
    response, _ = call(app, "/hide", values=values, cookie=mod)
    assert response["status"] == 403
    response, _ = call(app, "/grant", values={"account": "3", "csrf": owner_csrf}, cookie=owner)
    assert response["status"] == 200

    github.broken = True
    response, body = call(app, "/hide", values=values, cookie=mod)
    assert response["status"] == 200 and b"waiting to sync" in body
    assert call(app, "/license/" + listing.id)[0]["status"] == 404
    with pytest.raises(ValueError, match="latest update"):
        community.load_shared(RAW, ORIGIN, opener=desktop_fetch)
    github.broken = False
    reopened = CatalogStore(tmp_path / "state.db", 1)
    assert reopened.try_sync(github)
    with closing(reopened.connect()) as db:
        audit = db.execute("SELECT actor, reason FROM audit WHERE action='hide' AND target=?", (listing.id,)).fetchone()
        assert tuple(audit) == (3, "Abuse report")
    generation, rows = community.load_shared(RAW, ORIGIN, opener=desktop_fetch)
    assert generation > first_snapshot and rows == []
    assert b"Abuse report" not in github.raw
    assert call(app, "/post", values=FORM | {"csrf": csrf}, cookie=author)[0]["status"] == 400

    assert call(app, "/restore", values=values, cookie=mod)[0]["status"] == 200
    assert len(community.load_shared(RAW, ORIGIN, opener=desktop_fetch)[1]) == 1
    assert call(app, "/revoke", values={"account": "3", "csrf": owner_csrf}, cookie=owner)[0]["status"] == 200
    assert call(app, "/hide", values=values, cookie=mod)[0]["status"] == 403
    assert call(app, "/withdraw", values={"csrf": csrf, "id": listing.id}, cookie=author)[0]["status"] == 200
    assert call(app, "/restore", values=values | {"csrf": owner_csrf}, cookie=owner)[0]["status"] == 200
    assert community.load_shared(RAW, ORIGIN, opener=desktop_fetch)[1] == []


def test_exact_cc0_remix_and_other_eligible_license_rejected(editing, tmp_path):
    service, item, prefs, config, *_ = editing
    alternate = service.generate(item, prefs, "Modify", config)
    path = tmp_path / "test.zip"
    with pytest.raises(EditingError, match="Commons CC0"):
        service.export_community(alternate.handle, prefs, path, consent=True)
    uri = itch.CC0_URL
    asset = replace(item.asset, license_code="cc0", license_version="1.0", declared_license_uri=uri,
                    normalized_license_uri=uri)
    evidence = replace(item.evidence, asset_fingerprint=fingerprint(asset), license_uri=uri)
    item = replace(item, asset=asset, evidence=evidence)
    service.verifier.verify.return_value = evidence
    result = service.generate(item, prefs, "Modify", config)
    with pytest.raises(EditingError, match="CC0 consent"):
        service.export_community(result.handle, prefs, path, consent=False)
    service.verifier.verify.return_value = replace(evidence, revision=evidence.revision + 1)
    with pytest.raises(EditingError, match="Source changed"):
        service.export_community(result.handle, prefs, path, consent=True)
    service.verifier.verify.return_value = evidence
    service.export_community(result.handle, prefs, path, consent=True)
    receipt = community_pack.read_pack(path.read_bytes())
    assert receipt["source"] == {"kind": "commons-remix", "page_id": evidence.page_id,
                                 "revision": evidence.revision, "media_sha1": evidence.media_sha1}
    seen = []
    github = GitHub()
    app = Publisher(CatalogStore(tmp_path / "state.db", 1), ItchMock(path.read_bytes()), github, ORIGIN,
                    verify_source=seen.append)
    author, csrf = login(app, 2)
    assert call(app, "/post", values=FORM | {"csrf": csrf}, cookie=author)[0]["status"] == 200
    assert seen == [receipt["source"]]
    corrupted = BytesIO()
    with ZipFile(path) as saved, ZipFile(corrupted, "w") as bad:
        for filename in saved.namelist():
            bad.writestr(filename, b"false claim" if filename == "LICENSE.txt" else saved.read(filename))
    with pytest.raises(ValueError, match="differs"):
        community_pack.read_pack(corrupted.getvalue())


def test_oauth_uses_pkce_and_bound_one_time_state(tmp_path):
    class OAuthHttp:
        def json(self, url, **kwargs):
            if url.endswith("/oauth/token"):
                submitted = parse_qs(kwargs["data"].decode())
                assert submitted["code"] == ["fake-code"] and len(submitted["code_verifier"][0]) >= 43
                return 200, {"access_token": "synthetic-access-token"}
            if url.endswith("/profile/games"):
                return 200, {"games": [{"id": 15, "title": "Red & Blue", "url": FORM["project"],
                                        "published": True, "min_price": 0}]}
            assert url.endswith("/profile")
            assert kwargs["headers"]["Authorization"] == "Bearer synthetic-access-token"
            return 200, {"user": {"id": 72, "username": "fake"}}

    provider = Itch("client", ORIGIN + "/oauth/callback", OAuthHttp())
    app = Publisher(CatalogStore(tmp_path / "state.db", 72), provider, GitHub(), ORIGIN)
    draft_url = community.community_draft_url(ORIGIN, "red-blue.zip", "Red & Blue.png")
    suffix = "?" + urlsplit(draft_url).query
    _, anonymous = call(app, "/" + suffix)
    assert b'/login?filename=red-blue.zip&amp;title=Red+%26+Blue' in anonymous
    launch, _ = call(app, "/login" + suffix)
    query = parse_qs(urlsplit(launch["headers"]["Location"]).query)
    assert query["code_challenge_method"] == ["S256"]
    assert set(query["scope"][0].split()) == {"profile:me", "profile:games", "game:view:uploads"}
    key = launch["headers"]["Set-Cookie"].split(";")[0]
    callback = "/oauth/callback?" + urlencode({"state": query["state"][0], "code": "fake-code"})
    assert call(app, callback)[0]["status"] == 403
    signed_in, _ = call(app, callback, cookie=key)
    assert signed_in["status"] == 303
    assert signed_in["headers"]["Location"] == "/?filename=red-blue.zip&title=Red+%26+Blue&keywords=red%2C+blue"
    session_cookie = signed_in["headers"]["Set-Cookie"]
    assert "Secure; HttpOnly; SameSite=Lax" in session_cookie and "fake-code" not in session_cookie
    assert b"account 72 (owner)" in call(app, "/", cookie=session_cookie.split(";")[0])[1]
    _, form = call(app, signed_in["headers"]["Location"], cookie=session_cookie.split(";")[0])
    assert b'value="Red &amp; Blue"' in form and b'value="fake"' in form and b'value="red-blue.zip"' in form
    assert b'https://itch.io/game/edit/15' in form and FORM["project"].encode() in form
    assert b'name="consent" value="yes" required' in form
    assert app.store.public_listings() == []
    assert call(app, callback, cookie=key)[0]["status"] == 403


def test_prefill_from_hosted_community_zip(editing, tmp_path):
    _, _, _, _, adapter, *_ = editing
    title = "Early 20th Century Dogs playing Billards"
    tags = community_pack.suggested_keywords("dogs playing billards", "watercolor picture")
    details = community_pack.draft_details(title, tags)
    filename = title.replace(" ", "-") + "-12345678.zip"
    assert community_pack.draft_filename_matches(title, filename)
    assert not community_pack.draft_filename_matches(title, "IconEvolver-Community-12345678.zip")
    raw = community_pack.make_pack(adapter.edit.return_value, {"kind": "text-only"}, draft=details)
    with ZipFile(BytesIO(raw)) as archive:
        assert community_pack.DRAFT_FILE in archive.namelist()
    github = GitHub()
    app = Publisher(CatalogStore(tmp_path / "state.db", 1), ItchMock(raw, filename), github, ORIGIN)
    author, csrf = login(app, 2)
    fields = FORM | {"title": "Old title", "filename": filename, "csrf": csrf, "consent": ""}
    fill = fields | {"fill_zip": "yes"}
    assert call(app, "/post", values=fill, cookie=author, origin="https://other.example")[0]["status"] == 403
    meta, page = call(app, "/post", values=fill, cookie=author)
    assert meta["status"] == 200
    assert title.encode() in page and b"dogs, playing, billards, watercolor" in page
    assert b'name="consent" value="yes" required' in page
    assert not app.store.public_listings()
    assert call(app, "/post", values=fields, cookie=author)[0]["status"] == 400
    assert call(app, "/post", values=fields | {"title": title, "consent": "yes"}, cookie=author)[0]["status"] == 200


@pytest.mark.parametrize("host", ["cdn.example.itch.zone",
    "itchio-mirror.cb031a832f44726753d6267436f3b414.r2.cloudflarestorage.com"])
def test_itch_download_drops_oauth_header_and_blocks_other_hosts(host):
    class DownloadHttp:
        redirect = f"https://{host}/object"

        def json(self, url, headers):
            assert headers == {"Authorization": "Bearer user-token"}
            if url.endswith("/profile/games"):
                return 200, {"games": [{"url": FORM["project"], "published": True, "min_price": 0, "id": 10}]}
            assert url.endswith("/games/10/uploads")
            return 200, {"uploads": [{"id": 20, "filename": FORM["filename"], "game_id": 10,
                                     "size": 3, "storage": "hosted", "type": "default"}]}

        def request(self, url, *, headers=None, limit):
            assert limit == community_pack.MAX_PACK
            if url == "https://api.itch.io/uploads/20/download":
                assert headers == {"Authorization": "Bearer user-token"}
                return 302, {"Location": self.redirect}, b""
            assert url == f"https://{host}/object" and headers is None
            return 200, {}, b"zip"

    http = DownloadHttp()
    adapter = Itch("client", ORIGIN + "/oauth/callback", http)
    assert adapter.archive("user-token", FORM["project"], FORM["filename"]) == (20, b"zip")
    for candidate in ("https://cdn.itch.zone.other.example/zip",
                      "https://arbitrary-account.r2.cloudflarestorage.com/zip",
                      f"http://{host}/zip", f"https://untrusted@{host}/zip"):
        http.redirect = candidate
        with pytest.raises(ProviderError, match="approved CDN"):
            adapter.archive("user-token", FORM["project"], FORM["filename"])


def test_github_app_only_updates_catalog_repository(tmp_path):
    import base64
    import json

    pytest.importorskip("cryptography")
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding, rsa
    from iconevolver.community_server.providers import GitHubCatalog

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = tmp_path / "mock-key.pem"
    pem.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                      serialization.NoEncryption()))
    old = b'{"schema":1,"generation":1,"listings":[]}'
    new = b'{"schema":1,"generation":2,"listings":[]}'

    class GitHubHttp:
        raw = old
        writes = 0

        def json(self, url, *, allowed, headers, method="GET", data=None):
            auth = headers["Authorization"].removeprefix("Bearer ")
            if url.endswith("/app/installations/10/access_tokens"):
                assert method == "POST"
                assert json.loads(data) == {"repositories": ["community"], "permissions": {"contents": "write"}}
                header, payload, signature = auth.split(".")
                key.public_key().verify(base64.urlsafe_b64decode(signature + "=="), f"{header}.{payload}".encode(),
                                        padding.PKCS1v15(), hashes.SHA256())
                return 201, {"token": "catalog-writer"}
            assert auth == "catalog-writer"
            path = "https://api.github.com/repos/test/community/contents/catalog.json"
            if method == "GET":
                assert url == path + "?ref=main"
                return 200, {"content": base64.b64encode(self.raw).decode(), "type": "file", "sha": "current-blob"}
            body = json.loads(data)
            assert url == path and method == "PUT" and body["sha"] == "current-blob"
            assert body["branch"] == "main"
            self.raw = base64.b64decode(body["content"])
            self.writes += 1
            return 200, {}

    http = GitHubHttp()
    adapter = GitHubCatalog("100", 10, pem, "test/community", "main", http)
    adapter.publish(new)
    adapter.publish(new)
    assert http.raw == new and http.writes == 1
    with pytest.raises(ProviderError, match="newer generation"):
        adapter.publish(old)
    assert http.writes == 1
