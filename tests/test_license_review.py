"""Synthetic federal file revisions and mocked language model only."""
from dataclasses import replace
import os
import json
from datetime import datetime, timedelta
from unittest.mock import MagicMock

from io import BytesIO
from PIL import Image
import pytest

from iconevolver.discovery.normalize import normalize
from iconevolver.domain.intent import ReasoningConfig
from iconevolver.domain.verification import Preferences, utcnow
from iconevolver.policy.engine import Policy, evaluate
from iconevolver.policy.federal import STATUTE
from iconevolver.services.advisor import AdvisorRecord, AdvisorResults, AdvisorService, AdvisorSession
from iconevolver.services.editing import EditingService
from iconevolver.services.intent import IntentService
from iconevolver.services import license_review as review
from test_policy import sample, verifier
from test_advisor_ui import tk_root


def federal(sample, agency="NASA", template="PD-USGov-NASA", extra=""):
    data, payload, image = sample
    data.update(license=None, license_url=None, license_version=None, creator=agency)
    page = payload["query"]["pages"][0]
    source = "https://www." + agency.lower() + ".gov/gallery/test"
    text = ("{{Information\n|Source=[" + source + " source]\n|Author=" + agency +
            "\n}}\n== {{int:license-header}} ==\n{{" + template + "}}\n" + extra)
    page["revisions"][0]["slots"] = {"main": {"content": text}}
    meta = {"Artist": agency, "LicenseShortName": "Public domain", "License": "pd",
            "Copyrighted": "False", "AttributionRequired": "false", "UsageTerms": "Public domain",
            "Credit": source}
    page["imageinfo"][0]["extmetadata"] = {k: {"value": v} for k, v in meta.items()}
    source = verifier(payload)
    asset = normalize(data)
    return AdvisorRecord(asset, source.verify(asset)), source, image


@pytest.mark.parametrize("agency,template", [("NASA", "PD-USGov-NASA"), ("USGS", "PD-USGov-Interior-USGS"),
                                             ("NOAA", "PD-USGov-DOC-NOAA"), ("FAA", "PD-USGov"),
                                             ("FAA", "PD-USGov-FAA")])
def test_federal_confirmation_and_export(sample, tmp_path, agency, template):
    record, source, image = federal(sample, agency, template)
    session = AdvisorSession()
    session.results = AdvisorResults("test", (record,), 1, 0, utcnow().isoformat())
    assert record.evidence.license_uri == STATUTE
    assert session.rows()[0][2].reason_codes == ("FEDERAL_SCOPE",)
    assert session.accept_terms(0)
    prefs = session.preferences_for(0)
    assert session.rows()[0][2].status == "eligible"
    assert evaluate(record.asset, record.evidence, replace(prefs, intended_use="brand"), Policy.load()).status == "review"
    assert evaluate(record.asset, record.evidence, replace(prefs, federal_snapshot="old"), Policy.load()).status != "eligible"
    folder = EditingService(source, MagicMock(return_value=image)).export_original(record, prefs, tmp_path / "out")
    assert STATUTE in (folder / "provenance.json").read_text()
    assert any(f"attributed to {agency}" in p.read_text() for p in folder.glob("*.txt"))


@pytest.mark.parametrize("extra", ["{{CC-BY-SA-4.0}}", "Third-party material", "{{PD-USGov}}",
                                   "NASA logo", "<nowiki>", "Copyrighted photo", "JPL"])
def test_conflicting_page_stays_locked(sample, extra):
    record, _, _ = federal(sample, extra=extra)
    assert record.evidence.license_uri != STATUTE
    assert evaluate(record.asset, record.evidence, Preferences(), Policy.load()).status != "eligible"


def model_service():
    from langchain_core.runnables import RunnableLambda
    supplied = MagicMock(return_value={
        "parsed": {"rating": "Favorable", "basis": "Federal attribution", "conditions": "Check usage.",
                   "quote": "{{PD-USGov-NASA}}", "permissions": {k: False for k in review.CHECKS}},
        "raw": MagicMock(response_metadata={"model_name": "reported-test"}), "parsing_error": None})
    factory = MagicMock()
    factory.return_value.with_structured_output.return_value = RunnableLambda(lambda value: supplied(value))
    keys = MagicMock()
    keys.get.return_value = "synthetic-secret"
    return IntentService(keys, factory), supplied


def test_advisory_only_and_revision_binding(sample, monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    record, source, _ = federal(sample, extra="Third-party material")
    service = AdvisorService(verifier=source, media_fetch=MagicMock())
    prefs = Preferences()
    intent, supplied = model_service()
    config = ReasoningConfig("google", "test-model")
    def run(confirmed=True):
        return review.review(service, intent, record, prefs, config, confirmed=confirmed, context_valid=lambda: True)
    with pytest.raises(review.ReviewError):
        run(False)
    supplied.assert_not_called()
    report = run()
    assert report.rating == "Favorable" and report.reported == "reported-test"
    assert "PD-USGov-NASA" in supplied.call_args.args[0].to_string()
    service.media_fetch.assert_not_called()
    assert evaluate(record.asset, record.evidence, prefs, Policy.load()).status != "eligible"
    path = review.report_path(record, prefs, Policy.load())
    assert review.read_report(path) == report
    changed = replace(record, evidence=replace(record.evidence, revision=999))
    assert review.read_report(review.report_path(changed, prefs, Policy.load())) is None
    assert review.read_report(review.report_path(record, Preferences("commercial"), Policy.load())) is None
    supplied.return_value["parsed"]["basis"] = "synthetic-secret"
    with pytest.raises(review.ReviewError):
        run()
    assert review.read_report(path) == report
    service.verifier = MagicMock()
    service.verifier.verify.return_value = changed.evidence
    with pytest.raises(review.ReviewError, match="changed"):
        run()
    assert supplied.call_count == 2


@pytest.mark.skipif(os.environ.get("ICONEVOLVER_TEST_TK") != "1", reason="Desktop Tk")
@pytest.mark.parametrize("short_desktop", [False, True])
def test_license_actions(sample, tmp_path, monkeypatch, short_desktop):
    import tkinter as tk
    from iconevolver.clients.windows.app import AdvisorApp
    from test_advisor_ui import finish
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    row, source, image = federal(sample)
    intent, supplied = model_service()
    service = AdvisorService(verifier=source)
    service.viewing_preview = MagicMock(return_value=Image.open(BytesIO(image)).convert("RGB"))
    window = tk.Tk()
    if short_desktop:
        window.maxsize(1024, 728)
    app = AdvisorApp(window, service, intent)
    try:
        app.session.results = AdvisorResults("test", (row,), 1, 0, utcnow().isoformat())
        app.render()
        app.root.update()
        assert "NASA" in app.edit_hint.get() and app.edit_button.instate(["disabled"])
        # A large preview must leave room for the license text and the acceptance row.
        app.viewing_photos[0] = tk.PhotoImage(master=app.root, width=320, height=240)
        app.inspect()
        app.root.update_idletasks()
        assert app.preview.displayed.height() <= 120
        assert app.details["Decision & obligations"].winfo_height() >= 120
        assert app.accept_button.winfo_ismapped()
        monkeypatch.setattr("tkinter.messagebox.askyesnocancel", MagicMock(return_value=False))
        monkeypatch.setattr("tkinter.messagebox.askyesno", MagicMock(side_effect=[False, True, False, True]))
        monkeypatch.setattr("tkinter.messagebox.showinfo", MagicMock())
        app.review_license.invoke()
        supplied.assert_not_called()
        app.review_license.invoke()
        finish(app, lambda: not app.busy)
        assert "Favorable" in app.review_license["text"]
        assert app.edit_button.instate(["disabled"])
        app.accept_button.invoke()
        assert app.edit_button.instate(["disabled"])
        app.accept_button.invoke()
        assert app.edit_button.instate(["!disabled"])
        app.accept_button.invoke()
        assert app.edit_button.instate(["disabled"])
    finally:
        app.close()


@pytest.mark.parametrize("change", ["fake-host", "permission", "copyright", "wrong-agency", "no-credit"])
def test_federal_requires_matching_source_and_credit(sample, change):
    federal(sample)
    data, payload, _ = sample
    page = payload["query"]["pages"][0]
    meta = page["imageinfo"][0]["extmetadata"]
    main = page["revisions"][0]["slots"]["main"]
    if change == "fake-host":
        main["content"] = main["content"].replace("nasa.gov", "nasa.gov.invalid")
        meta["Credit"]["value"] = meta["Credit"]["value"].replace("nasa.gov", "nasa.gov.invalid")
    elif change == "permission":
        meta["Permission"] = {"value": "permission needed"}
    elif change == "copyright":
        meta["Copyrighted"]["value"] = "true"
    elif change == "wrong-agency":
        main["content"] = main["content"].replace("PD-USGov-NASA", "PD-USGov-DOC-NOAA")
    else:
        del meta["Credit"]
    asset = normalize(data)
    ev = verifier(payload).verify(asset)
    assert ev.license_uri != STATUTE
    result = evaluate(asset, ev, Preferences(), Policy.load())
    assert result.status != "eligible" and not AdvisorSession.can_accept(result)


def test_ai_rejects_malformed_result_and_cancellation(sample, monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    record, source, _ = federal(sample)
    service = AdvisorService(verifier=source)
    prefs = Preferences()
    intent, model = model_service()
    config = ReasoningConfig("google", "test-model")
    for valid in (False, True):
        model.return_value["parsed"]["approved"] = True
        with pytest.raises(review.ReviewError):
            review.review(service, intent, record, prefs, config, confirmed=True, context_valid=lambda: valid)
        assert review.read_report(review.report_path(record, prefs, Policy.load())) is None
    model.assert_called_once()


GRANT = "You may use, modify, and redistribute this image for commercial purposes without attribution."


def free_file(sample, grant=GRANT):
    data, payload, image = sample
    data.update(license=None, license_version=None, license_url=None)
    page = payload["query"]["pages"][0]
    page["revisions"][0]["slots"] = {"main": {"content": "{{Information\n|Source={{own}}\n}}\n== Licensing ==\n" + grant}}
    meta = page["imageinfo"][0]["extmetadata"]
    meta.pop("Attribution")
    meta.pop("LicenseUrl")
    meta.update(AttributionRequired={"value": "false"}, License={"value": "free use"},
                LicenseShortName={"value": "Free use"}, UsageTerms={"value": "Free use"})
    if grant == "{{Copyrighted free use|Example Author}}":
        data["creator"] = "Example Author"
        meta.update(Artist={"value": "Example Author"}, License={"value": "Copyrighted free use"}, LicenseShortName={"value": "Copyrighted free use"},
                    UsageTerms={"value": "Copyrighted free use"})
    if grant == "{{PD-self}}":
        meta.update(License={"value": "pd"}, Copyrighted={"value": "false"},
                    LicenseShortName={"value": "Public domain"}, UsageTerms={"value": "Public domain"})
    if grant == "{{self|cc-zero}}":
        meta.update(License={"value": "cc-zero"}, Copyrighted={"value": "false"},
                    LicenseShortName={"value": "CC0"},
                    UsageTerms={"value": "Creative Commons Zero, Public Domain Dedication"})
    asset = normalize(data)
    source = verifier(payload)
    record = AdvisorRecord(asset, source.verify(asset))
    intent, stub = model_service()
    stub.return_value["parsed"].update(quote=grant, permissions={k: True for k in review.CHECKS},
                                        basis="File license", conditions="None")
    return record, source, intent, stub


@pytest.mark.parametrize("grant", [GRANT, "{{Copyrighted free use|Example Author}}",
                                   "Anyone can reuse, modify and redistribute this photo for any purpose, including commercial use. Credit is optional.", "{{PD-self}}", "{{self|cc-zero}}",
                                   "This work may be used, modified and distributed for any purpose. No credit is required.",
                                   "You are free to use, edit and package this file for commercial use without credit."])
def test_free_grant_roundtrip(sample, tmp_path, monkeypatch, grant):
    from iconevolver.domain.editing import ImageEditConfig
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    row, source, intent, stub = free_file(sample, grant)
    prefs, policy = Preferences("commercial"), Policy.load()
    before = evaluate(row.asset, row.evidence, prefs, policy)
    assert before.status == "review"
    report = review.review(AdvisorService(verifier=source), intent, row, prefs,
                           ReasoningConfig("google", "test-model"), confirmed=True, context_valid=lambda: True)
    expiry = datetime.fromisoformat(row.evidence.retrieved_at_utc) + timedelta(minutes=15)
    assert report.expires == expiry
    fresh = source.verify(row.asset)
    decision = evaluate(row.asset, fresh, prefs, Policy.load())
    assert decision.status == "eligible" and "VERIFIED_TEXT_GRANT" in decision.obligations
    assert evaluate(row.asset, fresh, Preferences("brand"), policy).status != "eligible"
    assert evaluate(row.asset, fresh, Preferences("private"), policy).status != "eligible"
    service = EditingService(source, MagicMock(return_value=sample[2]))
    preview = service.generate(row, prefs, "test", ImageEditConfig("local", "Circle"))
    folder = service.export(preview.handle, prefs, tmp_path / "package")
    assert grant in (folder / "ARTWORK_LICENSE.txt").read_text()
    assert json.loads((folder / "provenance.json").read_text())["license_text_validation"]["expires"] == expiry.isoformat()
    assert (folder / "icon.ico").is_file()
    path = review.report_path(row, prefs, policy)
    assert review.read_report(path, expiry) is None
    still_fresh = replace(fresh, retrieved_at_utc=(expiry-timedelta(seconds=30)).isoformat())
    assert evaluate(row.asset, still_fresh, prefs, policy, now=expiry).status != "eligible"
    stub.assert_called_once()


@pytest.mark.parametrize("failure", [*review.CHECKS, "incorrect_quote", "changed_file", "conflict", "unclear"])
def test_incomplete_grants_never_authorize(sample, tmp_path, monkeypatch, failure):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    row, source, intent, stub = free_file(sample)
    fields = stub.return_value["parsed"]
    if failure in review.CHECKS:
        fields["permissions"][failure] = False
    elif failure == "incorrect_quote":
        fields["quote"] = "Invented grant"
    elif failure == "unclear":
        fields["rating"] = "Unclear"
    prefs = Preferences()
    review.review(AdvisorService(verifier=source), intent, row, prefs, ReasoningConfig("google", "test-model"),
                  confirmed=True, context_valid=lambda: True)
    if failure == "changed_file":
        row = replace(row, evidence=replace(row.evidence, media_sha1="a"*40))
    if failure == "conflict":
        row = replace(row, evidence=replace(row.evidence, reasons=("LICENSE_CONFLICT",)))
    assert evaluate(row.asset, row.evidence, prefs, Policy.load()).status != "eligible"


@pytest.mark.skipif(os.environ.get("ICONEVOLVER_TEST_TK") != "1", reason="Desktop Tk")
@pytest.mark.parametrize("initial", ["review", "blocked"])
def test_ui_text_grant(sample, tmp_path, monkeypatch, tk_root, initial):
    import tkinter as tk
    from iconevolver.clients.windows.app import AdvisorApp
    from test_advisor_ui import finish
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    if initial == "blocked":
        _, _, intent, stub = free_file(sample, "{{Copyrighted free use|Example Author}}")
        data, payload, _ = sample
        url = "https://commons.wikimedia.org/wiki/Template:Copyrighted_free_use"
        data["license_url"] = url
        payload["query"]["pages"][0]["imageinfo"][0]["extmetadata"]["LicenseUrl"] = {"value": url}
        asset, source = normalize(data), verifier(payload)
        row = AdvisorRecord(asset, source.verify(asset))
    else:
        row, source, intent, stub = free_file(sample)
    service = AdvisorService(verifier=source)
    service.viewing_preview = MagicMock(return_value=Image.open(BytesIO(sample[2])).convert("RGB"))
    app = AdvisorApp(tk.Toplevel(tk_root), service, intent)
    try:
        app.session.results = AdvisorResults("test", (row,), 1, 0, utcnow().isoformat())
        app.filter.set(initial)
        app.render()
        assert app.session.rows()[0][2].status == initial
        assert app.edit_button.instate(["disabled"])
        monkeypatch.setattr("tkinter.messagebox.askyesno", MagicMock(return_value=True))
        monkeypatch.setattr("tkinter.messagebox.showinfo", MagicMock())
        app.review_license.invoke()
        finish(app, lambda: not app.busy)
        assert app.edit_button.instate(["!disabled"]) and app.original_button.instate(["!disabled"])
        assert "Policy eligible" in app.tree.item("0", "values") and app.validation_timer
        assert "No credit" in app.edit_hint.get()
        stub.assert_called_once()
    finally:
        app.close()


@pytest.mark.parametrize("code", ["by", "by-sa"])
@pytest.mark.parametrize("version", ["1.0", "2.0", "2.5", "3.0", "4.0"])
def test_exact_commons_terms(sample, code, version):
    data, payload, _ = sample
    uri = f"https://creativecommons.org/licenses/{code}/{version}/"
    data.update(license=code, license_version=version, license_url=uri)
    page = payload["query"]["pages"][0]
    meta = page["imageinfo"][0]["extmetadata"]
    meta.update(License={"value": f"cc-{code}-{version}"}, LicenseUrl={"value": uri.rstrip("/")},
                LicenseShortName={"value": f"CC {code.upper()} {version}"}, AttributionRequired={"value": "true"},
                UsageTerms={"value": f"Creative Commons Attribution{'-ShareAlike' if code == 'by-sa' else ''} {version}"})
    asset = normalize(data)
    row = AdvisorRecord(asset, verifier(payload).verify(asset))
    assert not row.evidence.reasons
    session = AdvisorSession()
    session.results = AdvisorResults("test", (row,), 1, 0, utcnow().isoformat())
    assert session.can_accept(session.rows()[0][2])
    assert session.accept_terms(0)
    assert session.rows()[0][2].status == "eligible"
    assert session.preferences_for(0).accepts_share_alike == (code == "by-sa")
    meta["License"]["value"] = "cc-by-9.0"
    assert "LICENSE_CONFLICT" in verifier(payload).verify(asset).reasons


@pytest.mark.parametrize("failure", ["", "required", "unknown_url", "wrong_template", "restricted", "mixed"])
def test_ai_resolves_only_exact_blocked_free_template(sample, tmp_path, monkeypatch, failure):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    grant = "{{Copyrighted free use|Example Author}}"
    _, _, intent, stub = free_file(sample, grant)
    data, payload, _ = sample
    url = "https://commons.wikimedia.org/wiki/Template:Copyrighted_free_use"
    page = payload["query"]["pages"][0]
    meta = page["imageinfo"][0]["extmetadata"]
    if failure == "required":
        meta["AttributionRequired"]["value"] = "true"
    elif failure == "restricted":
        meta["Restrictions"]["value"] = "No commercial use"
    elif failure == "unknown_url":
        url = "https://example.invalid/license"
    elif failure == "wrong_template":
        url = "https://commons.wikimedia.org/wiki/Template:PD-self"
    elif failure == "mixed":
        page["revisions"][0]["slots"]["main"]["content"] += "\n{{cc-by-2.0}}"
    data["license_url"] = url
    meta["LicenseUrl"] = {"value": url}
    asset, source = normalize(data), verifier(payload)
    row = AdvisorRecord(asset, source.verify(asset))
    prefs = Preferences("commercial")
    assert evaluate(asset, row.evidence, prefs, Policy.load()).status == "blocked"
    review.review(AdvisorService(verifier=source), intent, row, prefs, ReasoningConfig("google", "test-model"),
                  confirmed=True, context_valid=lambda: True)
    decision = evaluate(asset, row.evidence, prefs, Policy.load())
    assert (decision.status == "eligible") == (not failure)
    stub.assert_called_once()


@pytest.mark.skipif(os.environ.get("ICONEVOLVER_TEST_TK") != "1", reason="Desktop Tk")
def test_ai_review_offers_free_attribution_acceptance(sample, tk_root, monkeypatch):
    import tkinter as tk
    from iconevolver.clients.windows.app import AdvisorApp
    data, payload, png = sample
    data.update(license_version="2.0", license_url="https://creativecommons.org/licenses/by/2.0/")
    meta = payload["query"]["pages"][0]["imageinfo"][0]["extmetadata"]
    meta.update(LicenseUrl={"value": data["license_url"]}, LicenseShortName={"value": "CC BY 2.0"},
                License={"value": "cc-by-2.0"}, UsageTerms={"value": "Creative Commons Attribution 2.0"})
    asset, source = normalize(data), verifier(payload)
    row = AdvisorRecord(asset, source.verify(asset))
    intent, stub = model_service()
    app = AdvisorApp(tk.Toplevel(tk_root), AdvisorService(verifier=source, media_fetch=MagicMock(return_value=png)), intent)
    try:
        app.session.results = AdvisorResults("test", (row,), 1, 0, utcnow().isoformat())
        app.render()
        assert "Attribution required" in app.tree.item("0", "values")
        monkeypatch.setattr("tkinter.messagebox.askyesnocancel", MagicMock(side_effect=[None, True]))
        app.review_license.invoke()
        assert app.edit_button.instate(["disabled"])
        app.review_license.invoke()
        assert "Policy eligible" in app.tree.item("0", "values")
        assert app.edit_button.instate(["!disabled"])
        stub.assert_not_called()
    finally:
        app.close()


@pytest.mark.skipif(os.environ.get("ICONEVOLVER_TEST_TK") != "1", reason="Desktop Tk")
def test_faa_review_offers_scoped_acceptance_without_model(sample, tk_root, monkeypatch):
    import tkinter as tk
    from iconevolver.clients.windows.app import AdvisorApp
    federal(sample, "FAA", "PD-USGov")
    data, payload, png = sample
    data["creator"] = "Federal Aviation Administration"
    page = payload["query"]["pages"][0]
    meta = page["imageinfo"][0]["extmetadata"]
    meta["Artist"]["value"] = data["creator"]
    url = "https://www.faa.gov/space/example.pdf"
    meta["Credit"]["value"] = f'Page 31 of <a href="{url}">{url}</a>'
    page["revisions"][0]["slots"]["main"]["content"] = (
        "{{Information\n|source=Page 31 of report, available at " + url +
        "\n|author=Federal Aviation Administration\n|permission=\n|other versions=\n}}\n"
        "{{Location|1|2}}\n=={{int:license-header}}==\n{{PD-USGov}}\n\n[[Category:Illustrations]]")
    asset, source = normalize(data), verifier(payload)
    row = AdvisorRecord(asset, source.verify(asset))
    intent, model = model_service()
    app = AdvisorApp(tk.Toplevel(tk_root), AdvisorService(verifier=source, media_fetch=MagicMock(return_value=png)), intent)
    try:
        app.session.results = AdvisorResults("test", (row,), 1, 0, utcnow().isoformat())
        app.render()
        dialog = MagicMock(side_effect=[None, True])
        monkeypatch.setattr("tkinter.messagebox.askyesnocancel", dialog)
        assert "Confirm U.S. use" in app.tree.item("0", "values")
        app.review_license.invoke()
        assert app.edit_button.instate(["disabled"])
        app.review_license.invoke()
        assert "FAA" in dialog.call_args.args[1]
        assert "Policy eligible" in app.tree.item("0", "values")
        assert app.edit_button.instate(["!disabled"]) and app.original_button.instate(["!disabled"])
        model.assert_not_called()
        app.accept_button.invoke()
        assert app.edit_button.instate(["disabled"])
    finally:
        app.close()
