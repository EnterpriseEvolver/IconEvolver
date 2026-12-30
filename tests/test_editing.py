"""Offline M5 gate, exact-byte transmission and export tests. All artwork synthetic."""

from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from io import BytesIO
import json
from unittest.mock import MagicMock

from PIL import Image
import pytest

from test_advisor import record
from iconevolver.credentials.store import CredentialStore
from iconevolver.domain.editing import ImageEditConfig, ImageResult
from iconevolver.domain.verification import Preferences, fingerprint, utcnow
from iconevolver.policy.engine import Policy
from iconevolver.services.editing import EditingError, EditingService
from iconevolver.services.export import supplied_notices, write_new_bundle


@pytest.fixture
def editing(record):
    item, original = record
    output = BytesIO()
    Image.new("RGBA", (80, 40), (240, 130, 20, 160)).save(output, format="PNG")
    result = ImageResult(output.getvalue(), "image/png", "google", "synthetic-image", "synthetic-reported", "synthetic-request")
    verifier = MagicMock(); verifier.verify.return_value = item.evidence
    fetch = MagicMock(return_value=original)
    editor = MagicMock(); editor.edit.return_value = result
    factory = MagicMock(return_value=editor)
    credentials = CredentialStore(environ={}); credentials.set("google", "synthetic-api-key")
    service = EditingService(verifier, fetch, credentials, editor_factory=factory)
    return service, item, Preferences("commercial", "MIT", True, True), ImageEditConfig("google", "synthetic-image"), editor, fetch, factory


def test_success_sends_exact_original_and_exports_reopenable_files_and_hashes(editing, record, tmp_path):
    service, item, prefs, config, editor, fetch, factory = editing
    preview = service.generate(item, prefs, "Add a small orange circle", config)
    editor.edit.assert_called_once_with(record[1], "Add a small orange circle")
    factory.assert_called_once_with(config, "synthetic-api-key")
    assert preview.reported_model == "synthetic-reported"
    destination = tmp_path / "export with spaces"
    assert service.export(preview.handle, prefs, destination) == destination
    with Image.open(destination / "icon.png") as png:
        assert png.size == (1024, 1024) and png.mode == "RGBA"
        assert png.getpixel((0, 0))[3] == 0
        assert 0 < png.getpixel((512, 512))[3] < 255
    with Image.open(destination / "icon.ico") as ico:
        assert {(16, 16), (32, 32), (48, 48), (256, 256)} <= ico.ico.sizes()
    assert (destination / "original.png").read_bytes() == record[1]
    assert (destination / "edited.png").read_bytes() == editor.edit.return_value.data
    hashes = json.loads((destination / "SHA256SUMS.json").read_text())
    assert set(hashes) == {p.name for p in destination.iterdir()} - {"SHA256SUMS.json"}
    assert all(sha256((destination / name).read_bytes()).hexdigest() == digest for name, digest in hashes.items())
    provenance = json.loads((destination / "provenance.json").read_text())
    assert provenance["provider"] == "google" and provenance["reported_model"] == "synthetic-reported"
    assert provenance["source_sha256"] == sha256(record[1]).hexdigest()
    assert provenance["edit_prompt"] == "Add a small orange circle"
    assert "synthetic-api-key" not in (destination / "provenance.json").read_text()
    assert "Synthetic Creator" in (destination / "ATTRIBUTION.txt").read_text()
    assert "CC BY-SA 4.0" in (destination / "ARTWORK_LICENSE.txt").read_text()


def test_controlled_provider_diagnostic_survives_service_with_defensive_masking(editing):
    from iconevolver.domain.editing import ImageProviderError
    service, item, prefs, config, editor, *_ = editing
    editor.edit.side_effect = ImageProviderError("Google HTTP 400 synthetic-api-key", {
        "response": {"http_status": 400, "error": {"status": "INVALID_ARGUMENT", "message": "Unsupported option synthetic-api-key"}},
        "prompt": "private prompt", "authorization": "Bearer different-token"})
    with pytest.raises(EditingError) as caught:
        service.generate(item, prefs, "Make a square", config)
    assert caught.value.diagnostic["response"]["http_status"] == 400
    assert "synthetic-api-key" not in str(caught.value) + str(caught.value.diagnostic)
    assert "different-token" not in str(caught.value.diagnostic)
    assert not service._edits


@pytest.mark.parametrize("case", ["notices", "brand", "missing", "stale", "unsupported", "identity", "bytes", "context", "changed-source", "changed-policy"])
def test_gate_blocks_provider_on_every_rejection(editing, case):
    service, item, prefs, config, editor, fetch, factory = editing
    context = lambda: True
    if case == "notices": prefs = replace(prefs, accepts_credit=False)
    if case == "brand": prefs = replace(prefs, intended_use="brand")
    if case == "missing": item = replace(item, evidence=None)
    if case == "stale": item = replace(item, evidence=replace(item.evidence, retrieved_at_utc=(utcnow() - timedelta(minutes=16)).isoformat()))
    if case == "unsupported": item = replace(item, asset=replace(item.asset, source="flickr"))
    if case == "identity": item = replace(item, asset=replace(item.asset, title="tampered"))
    if case == "bytes": fetch.return_value = b"not the verified image"
    if case == "context":
        live = [True]
        original = fetch.return_value
        fetch.side_effect = lambda *a, **k: (live.__setitem__(0, False), original)[1]
        context = lambda: live[0]
    if case == "changed-source": service.verifier.verify.return_value = replace(item.evidence, revision=999)
    if case == "changed-policy":
        factory.side_effect = lambda *a: (setattr(service, "policy_loader", lambda: Policy("")), editor)[1]
    with pytest.raises(EditingError): service.generate(item, prefs, "Make a square icon", config, context_valid=context)
    editor.edit.assert_not_called()


@pytest.mark.parametrize("case", ["invalid-image", "wrong-provider", "provider-error", "late-context", "late-source"])
def test_bad_or_late_provider_result_never_creates_export_handle(editing, case, tmp_path):
    service, item, prefs, config, editor, fetch, factory = editing
    context = lambda: True
    if case == "invalid-image": editor.edit.return_value = replace(editor.edit.return_value, data=b"<svg/>")
    if case == "wrong-provider": editor.edit.return_value = replace(editor.edit.return_value, provider="other")
    if case == "provider-error": editor.edit.side_effect = RuntimeError("synthetic-api-key secret echoed")
    if case == "late-context":
        live = [True]; result = editor.edit.return_value
        editor.edit.side_effect = lambda *a: (live.__setitem__(0, False), result)[1]
        context = lambda: live[0]
    if case == "late-source":
        result = editor.edit.return_value
        editor.edit.side_effect = lambda *a: (setattr(service.verifier.verify, "return_value", replace(item.evidence, revision=999)), result)[1]
    with pytest.raises(EditingError) as exc:
        service.generate(item, prefs, "Make an icon", config, context_valid=context)
    assert "synthetic-api-key" not in str(exc.value) and not service._edits
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("case", ["preferences", "source", "policy", "tamper", "cancel", "unknown", "existing"])
def test_export_refuses_changed_context_or_overwrite(editing, case, tmp_path):
    service, item, prefs, config, editor, fetch, factory = editing
    result = service.generate(item, prefs, "Make an icon", config)
    destination = tmp_path / "bundle"
    context = lambda: True
    handle = result.handle
    if case == "preferences": prefs = replace(prefs, intended_use="brand")
    if case == "source": service.verifier.verify.return_value = replace(item.evidence, revision=999)
    if case == "policy": service.policy_loader = lambda: Policy("")
    if case == "tamper": object.__setattr__(service._edits[handle], "result_sha256", "wrong")
    if case == "cancel": context = lambda: False
    if case == "unknown": handle = "caller-approved"
    if case == "existing": destination.mkdir(); (destination / "keep.txt").write_text("keep")
    with pytest.raises(EditingError): service.export(handle, prefs, destination, context_valid=context)
    if case == "existing": assert (destination / "keep.txt").read_text() == "keep"
    else: assert not destination.exists()
    assert not list(tmp_path.glob(".iconevolver-export-*"))


@pytest.mark.parametrize("code,version,uri,phrase", [
    ("cc0", "1.0", "https://creativecommons.org/publicdomain/zero/1.0/", "CC0 1.0"),
    ("by", "2.0", "https://creativecommons.org/licenses/by/2.0/", "Attribution 2.0 Generic"),
    ("by-sa", "3.0", "https://creativecommons.org/licenses/by-sa/3.0/", "same CC BY-SA 3.0"),
    ("by", "4.0", "https://creativecommons.org/licenses/by/4.0/", "Attribution 4.0"),
    ("by-sa", "4.0", "https://creativecommons.org/licenses/by-sa/4.0/", "same CC BY-SA 4.0"),
])
def test_supported_license_notices_retained(editing, tmp_path, code, version, uri, phrase):
    service, item, prefs, config, editor, fetch, factory = editing
    asset = replace(item.asset, license_code=code, license_version=version, declared_license_uri=uri, normalized_license_uri=uri)
    evidence = replace(item.evidence, asset_fingerprint=fingerprint(asset), license_uri=uri)
    item = replace(item, asset=asset, evidence=evidence)
    service.verifier.verify.return_value = evidence
    result = service.generate(item, prefs, "Add a circle", config)
    destination = service.export(result.handle, prefs, tmp_path / "bundle")
    assert phrase in (destination / "ARTWORK_LICENSE.txt").read_text()
    assert uri in (destination / "ATTRIBUTION.txt").read_text()
    assert "AI-assisted" in (destination / "ATTRIBUTION.txt").read_text()


def test_failed_staged_export_never_publishes_partial_bundle(tmp_path):
    calls = []
    def authorize():
        calls.append(1)
        if len(calls) == 2: raise RuntimeError("source changed before publish")
    with pytest.raises(RuntimeError): write_new_bundle(tmp_path / "export", {"icon.png": b"synthetic"}, authorize)
    assert not list(tmp_path.iterdir())


def test_missing_key_does_not_download_and_key_in_prompt_is_not_sent(editing):
    service, item, prefs, config, editor, fetch, factory = editing
    with pytest.raises(EditingError): service.generate(item, prefs, "synthetic-api-key", config)
    fetch.assert_not_called(); editor.edit.assert_not_called()
    service.credentials = CredentialStore(backend=MagicMock(get_password=MagicMock(return_value=None)), environ={})
    with pytest.raises(EditingError, match="Google API key"): service.generate(item, prefs, "Make an icon", config)
    fetch.assert_not_called()


def test_source_notices_are_preserved_as_inert_text():
    snapshot = json.dumps({"query": {"pages": [{"imageinfo": [{"extmetadata": {
        "CopyrightNotice": {"value": "Copyright Synthetic Creator"},
        "Permission": {"value": '<a href="https://example.invalid/notice">Synthetic notice</a>'},
        "Credit": {"value": "Original credit"}}}]}]}})
    notices = "\n".join(supplied_notices(snapshot))
    assert "Copyright Synthetic Creator" in notices and "https://example.invalid/notice" in notices
    assert "Original credit" in notices


@pytest.mark.parametrize("status", [200, 307, 400, 401, 429, 500])
def test_openai_transport_through_gate(editing, record, monkeypatch, status, tmp_path):
    import base64
    import httpx
    from iconevolver.providers import openai_image
    service, item, prefs, _, editor, _, _ = editing
    service.editor_factory = None
    service.credentials.set("openai", "synthetic-openai-key")
    config = ImageEditConfig("openai", "test-image")
    calls = []

    def respond(request):
        calls.append(request)
        if status != 200:
            return httpx.Response(status, headers={"Location": "https://example.invalid"},
                                  json={"error": {"message": "synthetic-openai-key draw a circle", "code": "test"}})
        return httpx.Response(200, json={"data": [{"b64_json": base64.b64encode(editor.edit.return_value.data).decode()}]})

    adapter = openai_image.OpenAIImageEditor
    monkeypatch.setattr(openai_image, "OpenAIImageEditor", lambda c, k: adapter(c, k, httpx.MockTransport(respond)))
    with pytest.raises(EditingError):
        service.generate(item, Preferences(), "draw a circle", config)
    assert not calls
    if status == 200:
        result = service.generate(item, prefs, "draw a circle", config)
        assert result.provider == "openai" and result.reported_model is None
        dest = service.export(result.handle, prefs, tmp_path / "openai")
        assert json.loads((dest / "provenance.json").read_text())["provider"] == "openai"
    else:
        with pytest.raises(EditingError) as caught:
            service.generate(item, prefs, "draw a circle", config)
        diagnostic = caught.value.diagnostic
        assert diagnostic["response"]["http_status"] == status
        assert "synthetic-openai-key" not in str(diagnostic) and "draw a circle" not in str(diagnostic)
    assert len(calls) == 1 and str(calls[0].url) == openai_image.ENDPOINT
    assert calls[0].headers["authorization"] == "Bearer synthetic-openai-key"
    assert record[1] in calls[0].content and b'name="image[]"' in calls[0].content


@pytest.mark.parametrize("response", [[], [{"b64_json": "invalid"}], [{"url": "https://example.invalid"}],
                                      [{"b64_json": "AAAA"}, {"b64_json": "AAAA"}], [{"b64_json": "AAAA"}]])
def test_openai_rejects_unusable_results(record, response):
    import httpx
    from iconevolver.providers.openai_image import OpenAIImageEditor
    from iconevolver.domain.editing import ImageProviderError
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={"data": response}))
    adapter = OpenAIImageEditor(ImageEditConfig("openai", "test-image"), "synthetic-key", transport)
    with pytest.raises(ImageProviderError, match="one valid PNG"):
        adapter.edit(record[1], "test prompt")


@pytest.mark.parametrize("layout", ["fit", "crop", None])
def test_reformat_saved_bundle_without_another_model_request(editing, tmp_path, layout):
    service, item, prefs, config, editor, fetch, factory = editing
    result = service.generate(item, prefs, "test", config)
    original = service.export(result.handle, prefs, tmp_path / "old")
    service.clear()
    new = service.export_saved(original, prefs, tmp_path / "new", teams=layout)
    assert not (original / "teams-background.png").exists()
    assert (new / "edited.png").read_bytes() == (original / "edited.png").read_bytes()
    with Image.open(new / "icon.ico") as ico:
        assert {(s, s) for s in (16, 24, 32, 48, 64, 128, 256)} == ico.ico.sizes()
    background = new / "teams-background.png"
    assert background.exists() == bool(layout)
    if layout:
        with Image.open(background) as image:
            assert image.mode == "RGB" and image.size == (1920, 1080)
        assert json.loads((new / "SHA256SUMS.json").read_text())[background.name] == sha256(background.read_bytes()).hexdigest()
    assert json.loads((new / "provenance.json").read_text())["imported_bundle"]
    editor.edit.assert_called_once()


@pytest.mark.parametrize("failure", ["edited", "preferences", "source", "context", "layout"])
def test_reformat_fails_closed(editing, tmp_path, failure):
    service, item, prefs, config, editor, fetch, factory = editing
    result = service.generate(item, prefs, "test", config)
    original = service.export(result.handle, prefs, tmp_path / "old")
    if failure == "edited":
        (original / "edited.png").write_bytes(b"changed")
    if failure == "preferences":
        prefs = Preferences()
    if failure == "source":
        service.verifier.verify.return_value = replace(item.evidence, revision=1234567)
    with pytest.raises(EditingError):
        service.export_saved(original, prefs, tmp_path / "new", teams="bad" if failure == "layout" else "fit",
                             context_valid=lambda: failure != "context")
    assert not (tmp_path / "new").exists()


def test_teams_background_framing():
    from iconevolver.services.export import teams_background
    original = Image.new("RGBA", (90, 90), "red")
    original.paste("blue", (0, 0, 90, 15))
    fit = teams_background(original, "fit", (160, 90))
    crop = teams_background(original, "crop", (160, 90))
    assert fit.getpixel((80, 3)) == (0, 0, 255)
    assert crop.getpixel((80, 3)) == (255, 0, 0)


def test_saved_export_default_label_capitalization(editing, tmp_path):
    service, item, prefs, config, editor, _, _ = editing
    prefs = replace(prefs, software_license_label="unspecified")
    result = service.generate(item, prefs, "test", config)
    original = service.export(result.handle, prefs, tmp_path / "old")
    current = replace(prefs, software_license_label="Unspecified")
    dest = service.export_saved(original, current, tmp_path / "saved")
    assert (dest / "icon.ico").is_file()
    editor.edit.assert_called_once()


def test_generate_from_text_only_openai_and_export(editing, tmp_path, monkeypatch):
    import httpx
    import base64
    from iconevolver.providers import openai_image
    service, _, prefs, config, editor, fetch, _ = editing
    service.editor_factory = None
    service.credentials.set("openai", "synthetic-openai-key")
    calls = []
    def respond(request):
        calls.append(request)
        return httpx.Response(200, json={"data": [{"b64_json": base64.b64encode(editor.edit.return_value.data).decode()}]})
    adapter = openai_image.OpenAIImageEditor
    monkeypatch.setattr(openai_image, "OpenAIImageEditor", lambda c, k: adapter(c, k, httpx.MockTransport(respond)))
    result = service.create(prefs, "cartoon press", ImageEditConfig("openai", "test-image"))
    assert len(calls) == 1 and str(calls[0].url) == "https://api.openai.com/v1/images/generations"
    assert set(json.loads(calls[0].content)) == {"prompt", "model", "size", "n", "output_format"}
    dest = service.export(result.handle, prefs, tmp_path / "fresh", teams="fit")
    assert (dest / "icon.ico").exists() and (dest / "teams-background.png").exists()
    assert not (dest / "source-evidence.json").exists()
    meta = json.loads((dest / "provenance.json").read_text())
    assert meta["origin"] == "text_to_image" and "artwork_license_uri" not in meta
    assert "synthetic-openai-key" not in str(meta)
    service.export_saved(dest, prefs, tmp_path / "reexport")
    service.verifier.verify.assert_not_called()
    fetch.assert_not_called()
    assert len(calls) == 1


def test_text_creation_rejects_ineligible_context(editing):
    service, _, prefs, config, editor, fetch, factory = editing
    with pytest.raises(EditingError):
        service.create(replace(prefs, intended_use="brand"), "cartoon", config)
    with pytest.raises(EditingError):
        service.create(prefs, "cartoon", config, context_valid=lambda: False)
    with pytest.raises(EditingError):
        service.generate(None, prefs, "cartoon", config)
    factory.assert_not_called()

def test_changed_bytes_do_not_reach_editor_or_export(editing, tmp_path):
    """Hold legacy metadata constant and independently enforce the reviewed bytes."""
    service, item, prefs, config, editor, fetch, _ = editing
    item.media_pin.check(b"previously reviewed bytes")
    with pytest.raises(EditingError, match="changed"):
        service.generate(replace(item), prefs, "Add a circle", config)
    editor.edit.assert_not_called()
    with pytest.raises(EditingError, match="verify the original"):
        service.export_original(item, prefs, tmp_path / "unverified")
    assert not list(tmp_path.iterdir())
