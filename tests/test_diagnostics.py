"""Synthetic privacy and bounded display checks; never real credentials."""

from urllib.parse import quote

from iconevolver.services.diagnostics import masked_diagnostic


def test_masks_credentials_payload_and_personal_data_without_hiding_options():
    key = "synthetic:key+with/slashes"
    report = masked_diagnostic({"message": key + " " + quote(key, safe="") + " email@example.test 192.0.2.1 projects/private-project",
        "Authorization": "Bearer unrelated-secret", "x-goog-api-key": key, "Set-Cookie": "private-cookie",
        "max_output_tokens": 8192, "inlineData": {"data": "encoded pixels"}, "prompt": "private prompt",
        "violations": [{"field": "generationConfig.imageConfig", "description": "Unsupported option"}]}, (key,))
    text = str(report)
    for private in (key, quote(key, safe=""), "email@example.test", "192.0.2.1", "private-project", "unrelated-secret", "private-cookie", "encoded pixels", "private prompt"):
        assert private not in text
    assert report["max_output_tokens"] == 8192
    assert report["violations"][0]["field"] == "generationConfig.imageConfig"


def test_diagnostic_bounds_and_redaction_before_truncation():
    key = "synthetic-" + "s" * 2500
    nested = "deep"
    for _ in range(20):
        nested = [nested]
    output = masked_diagnostic({"message": key + "\u202e\x00" + "b" * 5000,
                                "nested": nested, "rows": list(range(100))}, (key,))
    assert key[:100] not in str(output) and "\u202e" not in str(output) and "\x00" not in str(output)
    assert len(output["message"]) <= 2000 and len(output["rows"]) == 12
    assert "depth limit" in str(output)
