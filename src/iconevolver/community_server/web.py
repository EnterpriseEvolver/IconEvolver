"""Browser publishing and moderation. Mount at an HTTPS origin."""
from dataclasses import asdict
from hashlib import sha256
from html import escape
from http.cookies import CookieError, SimpleCookie
from io import BytesIO
import json
from secrets import compare_digest, token_urlsafe
from threading import Lock
import time
from urllib.parse import parse_qs, urlencode

from iconevolver.community_server.providers import ProviderError
from iconevolver.community_server.store import Forbidden
from iconevolver.discovery.commons import CommonsVerifier
from iconevolver.discovery.commons_search import CommonsSearch
from iconevolver.domain.intent import bounded_text
from iconevolver.policy.engine import Policy
from iconevolver.services.community import FILENAME, prepare
from iconevolver.services.community_pack import NOTICE, notice, positive_id, read_pack, sha256_id, source_receipt
from iconevolver.services.itch import ShareError, project_url


COOKIE = "__Host-iconevolver"
ACCESS = ("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'")
SESSION_TTL = 7 * 24 * 3600
POST_FIELDS = (("Title", "title", 90), ("Public creator name", "creator", 60),
               ("itch.io project URL", "project", 200), ("Uploaded ZIP filename", "filename", 124),
               ("Keywords, separated by commas", "keywords", 500))
REPORT_URL = "https://github.com/EnterpriseEvolver/IconEvolver/issues/new?" + urlencode({
    "title": "Community content report",
    "body": "Listing URL or ID:\n\nReason for report (text only; no private information or image attachments):\n"})
COMMUNITY_RULES = (
    "<h2>Family-friendly Community rules</h2>"
    "<p>Public Community artwork must not contain nudity, sexually explicit material, "
    "or graphic real-world violence. These rules apply to the artwork, listing text "
    "and linked Community download. Only share artwork you have the right to release.</p>"
    "<p>Moderators can hide listings that violate these rules. Reports are reviewed "
    "manually; there is no automatic content screening or guaranteed response time. "
    "A visible listing is not proof that its content has been reviewed.</p>"
    "<p>Hiding a listing removes it from the current catalog after refresh; it does "
    "not remove itch.io uploads, previously downloaded copies or GitHub history, "
    "and does not revoke a valid CC0 dedication.</p>")


class Sessions:
    """OAuth tokens stay in process memory and expire with the browser session."""
    def __init__(self):
        self.records, self.lock = {}, Lock()

    def put(self, key, value, ttl):
        now = time.monotonic()
        with self.lock:
            for expired in [key for key, (end, _) in self.records.items() if end <= now]:
                del self.records[expired]
            if len(self.records) >= 2048:
                del self.records[next(iter(self.records))]
            self.records[key] = (now + ttl, value)

    def get(self, key, *, pop=False):
        with self.lock:
            end, value = self.records.pop(key, (0, None)) if pop else self.records.get(key, (0, None))
        return value if end > time.monotonic() else None


def cookie(record, ttl):
    return ("Set-Cookie", f"{COOKIE}={record}; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age={ttl}")


def session_id(environ):
    try:
        parsed = SimpleCookie(environ.get("HTTP_COOKIE", "")[:8192])
        return parsed[COOKIE].value if COOKIE in parsed else ""
    except CookieError:
        return ""


def respond(start, status, body="", headers=(), content_type="text/html; charset=utf-8", *, form_page=False):
    raw = body.encode("utf-8")
    # Browsers send Origin: null for HTML form POSTs from a no-referrer page.
    referrer_policy = "same-origin" if form_page else "no-referrer"
    start(status, [("Content-Type", content_type), ("Content-Length", str(len(raw))),
                   ("Cache-Control", "no-store"), ("Referrer-Policy", referrer_policy),
                   ("X-Content-Type-Options", "nosniff"), ACCESS, *headers])
    return [raw]


def page(title, content):
    title = escape(title)
    return (f'<!doctype html><html lang="en"><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1"><title>{title}</title>'
            f'<main><h1>{title}</h1>{content}'
            '<footer><p><a href="/rules">Community rules</a> | '
            f'<a href="{escape(REPORT_URL, quote=True)}">Report Community content (public GitHub issue)</a></p>'
            '<p>Reports are public and require a GitHub account. Include the listing URL or ID '
            'and a text description. Do not attach the offending image, private details, '
            'API keys or credentials.</p></footer></main></html>')


def fields(raw):
    if len(raw) > 8192:
        raise ValueError("Form is too large.")
    parsed = parse_qs(raw, keep_blank_values=True, max_num_fields=16, errors="strict")
    if any(len(values) != 1 for values in parsed.values()):
        raise ValueError("Duplicate form field.")
    return {key: value[0] for key, value in parsed.items()}


def form_data(environ):
    length = int(environ.get("CONTENT_LENGTH") or 0)
    if not 0 < length <= 8192 or environ.get("CONTENT_TYPE", "").split(";")[0] != "application/x-www-form-urlencoded":
        raise ValueError("Invalid Community form.")
    return fields(environ.get("wsgi.input", BytesIO()).read(length).decode("utf-8"))


def hidden(name, value):
    return f'<input type="hidden" name="{name}" value="{escape(value)}">'


def form(action, csrf, content, label):
    return (f'<form method="post" action="/{action}">{hidden("csrf", csrf)}{content}'
            f'<p><button type="submit">{label}</button></p></form>')


def input_line(label, name, maxlength, value=""):
    return (f'<p><label>{label} <input name="{name}" maxlength="{maxlength}" '
            f'value="{escape(value)}" required></label></p>')


def desktop_draft(raw):
    query = fields(raw)
    filename = query.get("filename", "")
    if not FILENAME.fullmatch(filename):
        return {}
    draft = {"filename": filename}
    for key, limit in (("title", 90), ("keywords", 500)):
        try:
            draft[key] = bounded_text(query.get(key, ""), limit, empty=True)
        except ValueError:
            pass
    return draft


def draft_suffix(draft):
    return "?" + urlencode(draft) if draft else ""


class Publisher:
    def __init__(self, store, itch, github, origin, verify_source=None, *, identity_only=False):
        self.store, self.itch, self.github, self.origin = store, itch, github, origin
        self.identity_only = identity_only
        self.verify_source = verify_source or self.verify_commons
        self.login_flows, self.sessions = Sessions(), Sessions()

    @staticmethod
    def verify_commons(source):
        identity = f"commons:pageid:{source['page_id']}"
        try:
            asset = CommonsSearch().file_by_id(identity)
            evidence = CommonsVerifier().verify(asset)
        except Exception:
            raise ProviderError("Could not recheck the Commons file. Try again.") from None
        if source_receipt(asset, evidence, Policy.load()) != source:
            raise ValueError("The Commons revision or original file changed. Reopen it in IconEvolver.")

    def publish(self, actor, token, fields):
        if fields.get("consent") != "yes":
            raise ValueError("Confirm the CC0 dedication and your right to share the artwork.")
        if fields.get("community_rules") != "yes":
            raise ValueError("Confirm that the artwork and listing follow the family-friendly Community rules.")
        listing = prepare(fields.get("title", ""), fields.get("creator", ""), fields.get("project", ""),
                          fields.get("keywords", ""))
        filename = fields.get("filename", "").strip()
        if not FILENAME.fullmatch(filename):
            raise ValueError("Enter the exact ZIP filename shown on itch.io.")
        upload, raw = self.itch.archive(token, listing.url, filename)
        receipt = read_pack(raw)
        if receipt["source"]["kind"] == "commons-remix":
            self.verify_source(receipt["source"])
        digest = sha256(raw).hexdigest()
        item = {"id": self.store.listing_id(upload, digest), "listing": asdict(listing), "filename": filename,
                "zip_sha256": digest, "provenance": receipt}
        self.store.add(actor, upload, json.loads(json.dumps(item)))
        return item["id"]

    def prefill(self, actor, token, draft):
        latest = next((json.loads(row["data"])["listing"] for row in self.store.account_listings(actor)
                       if row["owner"] == actor), {})
        creator = latest.get("creator", "")
        if not creator:
            try:
                _, profile = self.itch.get("/profile", token)
                creator = bounded_text(profile.get("user", {}).get("username"), 60)
            except (ProviderError, ValueError, AttributeError):
                creator = ""
        try:
            projects = self.itch.publishable_projects(token)
        except ProviderError:
            projects = {}
        title = draft.get("title", "").casefold()
        matches = [url for url, game in projects.items() if str(game.get("title", "")).casefold() == title]
        project = matches[0] if len(matches) == 1 else latest.get("url", "")
        if project not in projects:
            project = next(iter(projects)) if len(projects) == 1 else ""
        return {**draft, "creator": creator, "project": project}, projects.get(project, {}).get("id")

    def fill_from_zip(self, token, draft):
        filename = draft.get("filename", "").strip()
        if not FILENAME.fullmatch(filename):
            raise ValueError("Enter the exact ZIP filename shown on itch.io.")
        project = project_url(draft.get("project", "").strip())
        _, raw = self.itch.archive(token, project, filename)
        _, details = read_pack(raw, include_draft=True)
        if details is None:
            raise ValueError("This ZIP has no saved listing details. Enter the title and keywords manually.")
        return {**draft, "filename": filename, "project": project, "title": details["title"],
                "keywords": ", ".join(details["keywords"])}

    def home(self, actor=None, csrf="", message="", *, draft=None, upload_project=None):
        draft = draft or {}
        banner = f'<p role="status">{escape(message)}</p>' if message else ""
        if self.identity_only:
            details = ('<p><a href="/login">Sign in with itch.io</a></p>' if actor is None else
                       f"<p>Signed in as itch.io account {actor}.</p>" + form("logout", csrf, "", "Sign out"))
            return page("IconEvolver Community", banner + "<p>Publisher setup. Posting is disabled.</p>" + details)
        if actor is None:
            listings = "".join(f'<li><a href="/license/{item["id"]}">{escape(item["listing"]["title"])}</a>'
                               f' by {escape(item["listing"]["creator"])}</li>'
                               for item in self.store.public_listings())
            login = escape("/login" + draft_suffix(draft))
            return page("IconEvolver Community", banner + f'<p><a href="{login}">Sign in with itch.io to post</a></p>'
                        + (f"<ul>{listings}</ul>" if listings else "<p>No listings yet.</p>"))
        role = self.store.role(actor)
        sections = [banner, f"<p>Signed in as itch.io account {actor} ({role}).</p>",
                    form("logout", csrf, "", "Sign out"),
                    "<h2>Post artwork</h2><p>Save a Community ZIP in IconEvolver, then upload it to a free, public "
                    "itch.io project. Use a new filename for each artwork revision.</p>"]
        if draft.get("filename"):
            upload = f"https://itch.io/game/edit/{upload_project}" if positive_id(upload_project) else "https://itch.io/dashboard"
            sections.append(f'<p>Review these details. <a href="{upload}" target="_blank" rel="noopener noreferrer">'
                            'Open itch.io to upload the ZIP</a>, then return here to post.</p>')
        inputs = "".join(input_line(label, name, maximum, draft.get(name, ""))
                         for label, name, maximum in POST_FIELDS)
        inputs += ('<p><button type="submit" name="fill_zip" value="yes" formnovalidate>Fill from uploaded ZIP</button></p>'
                   '<p><label><input type="checkbox" name="consent" value="yes" required> I have the rights '
                   'to share this artwork and dedicate my rights under CC0 1.0 Universal.</label></p>'
                   '<p><label><input type="checkbox" name="community_rules" value="yes" required> '
                   'My artwork, listing and Community download follow the '
                   '<a href="/rules">family-friendly Community rules</a>: no nudity, sexually explicit '
                   'material or graphic real-world violence.</label></p>')
        sections.append(form("post", csrf, inputs, "Post to Community"))
        sections.append("<h2>Listings</h2>")
        for row in self.store.account_listings(actor):
            item = json.loads(row["data"])
            title, state = escape(item["listing"]["title"]), row["state"]
            target = hidden("id", row["id"])
            if state == "visible":
                title = f'<a href="/license/{row["id"]}">{title}</a>'
            sections.append(f"<h3>{title}</h3><p>{state}</p>")
            if row["owner"] == actor and state in {"visible", "hidden"}:
                sections.append(form("withdraw", csrf, target, "Withdraw listing"))
            if role != "member" and state in {"visible", "hidden"}:
                action = "hide" if state == "visible" else "restore"
                sections.append(form(action, csrf, target + input_line("Reason", "reason", 300), action.capitalize()))
        if role == "owner":
            sections.append("<h2>Moderators</h2>")
            for account in self.store.moderators(actor):
                sections.append(form("revoke", csrf, f"<p>itch.io account {account}</p>" +
                                     hidden("account", str(account)), "Revoke moderator"))
            sections.append(form("grant", csrf, input_line("Numeric itch.io account ID", "account", 19),
                                 "Grant moderator"))
        return page("IconEvolver Community", "".join(sections))

    def route(self, environ, start):
        method, path = environ["REQUEST_METHOD"], environ["PATH_INFO"]
        key = session_id(environ)
        session = self.sessions.get(key)
        actor, token, csrf = session or (None, "", "")
        if method == "GET" and path == "/login":
            state, verifier, browser = (token_urlsafe(32) for _ in range(3))
            draft = desktop_draft(environ.get("QUERY_STRING", ""))
            self.login_flows.put(browser, (state, verifier, draft), 600)
            return respond(start, "303 See Other", headers=(
                ("Location", self.itch.authorize_url(state, verifier)), cookie(browser, 600)))
        if method == "GET" and path == "/oauth/callback":
            query = fields(environ.get("QUERY_STRING", ""))
            pending = self.login_flows.get(key, pop=True)
            if not pending or not compare_digest(pending[0].encode(), query.get("state", "").encode()) or not query.get("code"):
                raise Forbidden("Sign-in could not be verified. Start again from the Community page.")
            actor, token = self.itch.exchange(query["code"], pending[1])
            self.sessions.get(key, pop=True)
            key = token_urlsafe(32)
            self.sessions.put(key, (actor, token, token_urlsafe(32)), SESSION_TTL)
            return respond(start, "303 See Other", headers=(("Location", "/" + draft_suffix(pending[2])),
                                                            cookie(key, SESSION_TTL)))
        if method == "GET":
            if path == "/rules":
                return respond(start, "200 OK", page("Community rules", COMMUNITY_RULES))
            if path == "/catalog-generation":
                return respond(start, "200 OK", str(self.store.generation()), content_type="application/json")
            if path == "/":
                draft = desktop_draft(environ.get("QUERY_STRING", ""))
                project_id = None
                if session and draft and not self.identity_only:
                    draft, project_id = self.prefill(actor, token, draft)
                return respond(start, "200 OK", self.home(actor, csrf, draft=draft, upload_project=project_id),
                               form_page=bool(session))
            item_id = path.removeprefix("/license/")
            if path.startswith("/license/") and sha256_id(item_id):
                item = self.store.get(item_id, "visible")
                if item:
                    details = (f'<p>Shared by {escape(item["listing"]["creator"])}</p>'
                               f'<p><a href="{escape(item["listing"]["url"])}">Open on itch.io</a></p>'
                               f'<p>File: {escape(item["filename"])}<br>ZIP SHA-256: {item["zip_sha256"]}</p>'
                               f'<p><a href="{item["provenance"]["license"]}">CC0 1.0 Universal</a></p>'
                               f'<pre>{escape(notice(item["provenance"]))}</pre>')
                    return respond(start, "200 OK", page(item["listing"]["title"], details))
            return respond(start, "404 Not Found", page("Listing unavailable", '<p><a href="/">Community</a></p>'))
        if method != "POST" or path not in {"/post", "/hide", "/restore", "/withdraw", "/grant", "/revoke", "/logout"}:
            return respond(start, "404 Not Found", page("Page unavailable", '<p><a href="/">Community</a></p>'))
        values = form_data(environ)
        if not session or environ.get("HTTP_ORIGIN") != self.origin or not compare_digest(csrf.encode(), values.get("csrf", "").encode()):
            raise Forbidden("Sign in from the Community page and try again.")
        action = path[1:]
        if action == "logout":
            self.sessions.get(key, pop=True)
            return respond(start, "303 See Other", headers=(("Location", "/"), cookie("", 0)))
        if self.identity_only:
            raise Forbidden("Posting and moderation are disabled during publisher setup.")
        if action == "post" and values.get("fill_zip") == "yes":
            draft = {name: values.get(name, "")[:maximum] for _, name, maximum in POST_FIELDS}
            try:
                draft = self.fill_from_zip(token, draft)
                message = "Filled the title and keywords from the uploaded ZIP. Review before posting."
            except (ValueError, ShareError, ProviderError) as exc:
                status = "502 Bad Gateway" if isinstance(exc, ProviderError) else "400 Bad Request"
                return respond(start, status, self.home(actor, csrf, str(exc), draft=draft), form_page=True)
            return respond(start, "200 OK", self.home(actor, csrf, message, draft=draft), form_page=True)
        if action in {"grant", "revoke"}:
            target = int(values.get("account", "0"))
            if not positive_id(target):
                raise ValueError("Enter a valid numeric itch.io account ID.")
            self.store.set_moderator(actor, target, action == "grant")
            message = "Moderator assignment updated."
        else:
            if action == "post":
                try:
                    self.publish(actor, token, values)
                except (ValueError, ShareError, ProviderError) as exc:
                    draft = {name: values.get(name, "")[:maximum] for _, name, maximum in POST_FIELDS}
                    status = "502 Bad Gateway" if isinstance(exc, ProviderError) else "400 Bad Request"
                    return respond(start, status, self.home(actor, csrf, str(exc), draft=draft), form_page=True)
            else:
                item = values.get("id", "")
                if not sha256_id(item):
                    raise ValueError("Invalid listing ID.")
                reason = "" if action == "withdraw" else bounded_text(values.get("reason", ""), 300)
                if action == "restore":
                    if self.store.role(actor) == "member":
                        raise Forbidden("A moderator or catalog owner is required.")
                    row = self.store.get(item, "hidden")
                    if row and row["provenance"]["source"]["kind"] == "commons-remix":
                        self.verify_source(row["provenance"]["source"])
                self.store.manage(actor, item, action, reason)
            synced = self.store.try_sync(self.github)
            message = "Catalog updated." if synced else "Change saved. The catalog is waiting to sync with GitHub."
        return respond(start, "200 OK", self.home(actor, csrf, message), form_page=True)

    def __call__(self, environ, start):
        try:
            return self.route(environ, start)
        except (ValueError, ShareError) as exc:
            status, message = "400 Bad Request", str(exc)
        except Forbidden as exc:
            status, message = "403 Forbidden", str(exc)
        except ProviderError as exc:
            status, message = "502 Bad Gateway", str(exc)
        session = self.sessions.get(session_id(environ))
        body = self.home(session[0], session[2], message) if session else self.home(message=message)
        return respond(start, status, body, form_page=bool(session))
