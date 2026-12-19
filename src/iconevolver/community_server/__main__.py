"""Create the WSGI application, or synchronize a pending catalog from a job."""

import os

from iconevolver.compatibility import environment
from pathlib import Path
import re
import sys

from iconevolver.community_server.providers import GitHubCatalog, Http, Itch
from iconevolver.community_server.store import CatalogStore
from iconevolver.community_server.web import Publisher
from iconevolver.services.community import publishing_origin
from iconevolver.services.community_pack import positive_id


class PublisherDisabled(RuntimeError):
    pass


def create_app():
    if environment("ICONEVOLVER_COMMUNITY_SERVER_ENABLED") != "1":
        raise PublisherDisabled("Set ICONEVOLVER_COMMUNITY_SERVER_ENABLED=1 to enable the Community publisher.")

    def setting(name):
        value = environment("ICONEVOLVER_COMMUNITY_" + name)
        if value is None:
            raise KeyError("ICONEVOLVER_COMMUNITY_" + name)
        return value

    origin = publishing_origin(setting("PORTAL"))
    repository, branch = setting("REPO"), setting("BRANCH")
    if (not re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+", repository)
            or repository.split("/")[1].lower() in {"iconevolver", "iconpress", ".", ".."}
            or not re.fullmatch(r"[A-Za-z0-9_-]+", branch)):
        raise ValueError("Configure a dedicated GitHub Community repository and branch.")
    identity_only = environment("ICONEVOLVER_COMMUNITY_IDENTITY_ONLY") == "1"
    owner = None if identity_only else int(setting("OWNER_ID"))
    if not identity_only and not positive_id(owner):
        raise ValueError("Use the catalog owner's numeric itch.io account ID.")
    http = Http()
    app_id, installation = setting("GITHUB_APP_ID"), setting("GITHUB_INSTALLATION_ID")
    if not app_id.isascii() or not app_id.isdigit() or not positive_id(int(installation)):
        raise ValueError("Invalid GitHub App configuration.")
    db = Path(setting("DB"))
    key_path = environment("ICONEVOLVER_COMMUNITY_GITHUB_KEY_PATH")
    credential_directory = os.environ.get("CREDENTIALS_DIRECTORY")
    if key_path:
        key = Path(key_path)
    elif credential_directory:
        key = Path(credential_directory) / "github-app.pem"
    else:
        raise ValueError("Configure a GitHub App key path or a systemd credential.")
    if not db.is_absolute() or not key.is_absolute():
        raise ValueError("Configure absolute paths to private storage for the database and key.")
    github = GitHubCatalog(app_id, int(installation), key, repository, branch, http)
    itch = Itch(setting("ITCH_CLIENT_ID"), origin + "/oauth/callback", http, profile_only=identity_only)
    return Publisher(CatalogStore(db, owner), itch, github, origin, identity_only=identity_only)


if __name__ == "__main__":
    if sys.argv[1:] != ["sync"]:
        raise SystemExit("Run with 'sync' to retry catalog publication. Mount create_app() with a WSGI server.")
    try:
        app = create_app()
    except PublisherDisabled as exc:
        raise SystemExit(str(exc)) from None
    if not app.store.try_sync(app.github):
        raise SystemExit("Catalog sync pending. Check GitHub App access and repository configuration.")
