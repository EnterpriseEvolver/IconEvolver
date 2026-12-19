"""Native Google image SDK contracts with synthetic bytes/responses only."""

from io import BytesIO
from types import SimpleNamespace
from unittest.mock import MagicMock

from PIL import Image
import pytest

from iconevolver.domain.editing import ImageEditConfig
from iconevolver.providers import google_image


def png():
    output = BytesIO()
    Image.new("RGBA", (32, 16), (20, 100, 240, 150)).save(output, format="PNG")
    return output.getvalue()


def reply(data=None):
    from google.genai import types
    return types.GenerateContentResponse(model_version="synthetic-reported", response_id="synthetic-request",
        candidates=[types.Candidate(finish_reason="STOP", content=types.Content(role="model", parts=[
            types.Part.from_bytes(data=data or png(), mime_type="image/png")]))])


def test_native_google_contract_sends_exact_inline_bytes_and_no_tools():
    client = MagicMock(); client.models.generate_content.return_value = reply()
    factory = MagicMock(return_value=client)
    config = ImageEditConfig("google", "synthetic-image")
    original = png()
    result = google_image.GoogleImageEditor(config, "synthetic-key", factory).edit(original, "Add a square")
    factory.assert_called_once_with("synthetic-key")
    call = client.models.generate_content.call_args.kwargs
    assert call["model"] == "synthetic-image" and call["contents"][0].parts[1].inline_data.data == original
    assert call["contents"][0].parts[0].text == "Add a square"
    assert call["config"].candidate_count == 1 and call["config"].image_config.image_size == "1K"
    assert not call["config"].tools
    assert call["config"].automatic_function_calling.disable is True
    assert call["config"].automatic_continuation is False
    assert result.data == png() and result.reported_model == "synthetic-reported"
    assert result.request_id == "synthetic-request" and "synthetic-key" not in repr(result)
    client.close.assert_called_once()


@pytest.mark.parametrize("case", ["error", "none", "truncated", "svg", "url", "text", "multiple", "animated", "metadata-key", "blocked"])
def test_no_unsafe_missing_or_partial_image_can_be_success(case):
    from google.genai import types
    response = reply()
    if case == "none": response.candidates = []
    if case == "truncated": response.candidates[0].finish_reason = "MAX_TOKENS"
    if case == "svg": response.candidates[0].content.parts = [types.Part.from_bytes(data=b"<svg/>", mime_type="image/svg+xml")]
    if case == "url": response.candidates[0].content.parts = [types.Part.from_uri(file_uri="https://evil.invalid/image.png", mime_type="image/png")]
    if case == "text": response.candidates[0].content.parts = [types.Part.from_text(text="No image generated")]
    if case == "multiple": response.candidates[0].content.parts *= 2
    if case == "animated":
        output = BytesIO()
        Image.new("RGB", (4, 4), "blue").save(output, format="PNG", save_all=True, append_images=[Image.new("RGB", (4, 4), "red")])
        response.candidates[0].content.parts = [types.Part.from_bytes(data=output.getvalue(), mime_type="image/png")]
    if case == "metadata-key": response.model_version = "echo-synthetic-key"
    if case == "blocked": response.prompt_feedback = types.GenerateContentResponsePromptFeedback(block_reason="SAFETY")
    client = MagicMock();client.models.generate_content.return_value = response
    if case == "error": client.models.generate_content.side_effect = RuntimeError("synthetic-key remote body")
    adapter = google_image.GoogleImageEditor(ImageEditConfig("google", "synthetic-image"), "synthetic-key", lambda key: client)
    with pytest.raises(google_image.ImageProviderError) as exc: adapter.edit(png(), "Add a circle")
    assert "synthetic-key" not in str(exc.value)
    client.close.assert_called_once()


def test_google_transport_has_fixed_endpoint_no_retries_proxy_or_redirects_and_bounded_body(monkeypatch):
    import httpx
    from google import genai
    captured = {}
    def construct(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(close=MagicMock())
    monkeypatch.setattr(genai, "Client", construct)
    client = google_image.create_client("synthetic-key")
    options = captured["http_options"]
    assert options.base_url == "https://generativelanguage.googleapis.com"
    assert options.retry_options.attempts == 1 and options.timeout == 120000
    assert not captured["vertexai"] and not captured["enterprise"]
    http = options.httpx_client
    assert http.follow_redirects is False and http.trust_env is False
    request = httpx.Request("POST", options.base_url)
    response = httpx.Response(200, request=request, stream=httpx.ByteStream(b"small"))
    http.event_hooks["response"][0](response)
    assert response.content == b"small"
    monkeypatch.setattr(google_image, "MAX_RESPONSE_BYTES", 3)
    response = httpx.Response(200, request=request, stream=httpx.ByteStream(b"too large"))
    with pytest.raises(google_image.ImageProviderError): http.event_hooks["response"][0](response)
    client.close()
    assert http.is_closed


@pytest.mark.parametrize("finish", ["STOP", "CONTINUATION"])
@pytest.mark.parametrize("model", ["synthetic-image", "gemini-nano-banana-3", "models/gemini-nano-banana-3"])
def test_native_google_sdk_http_serialization_with_mock_transport(finish, model):
    import base64
    import json
    import httpx
    from google import genai
    from google.genai import types
    original = png()
    seen = []
    def respond(request):
        seen.append((str(request.url), json.loads(request.content)))
        return httpx.Response(200, json={"modelVersion": "synthetic-reported", "responseId": "synthetic-response",
            "candidates": [{"finishReason": finish, "continuationToken": "c3ludGhldGlj", "content": {"role": "model", "parts": [
                {"inlineData": {"mimeType": "image/png", "data": base64.b64encode(original).decode()}}]}}]})
    transport = httpx.Client(transport=httpx.MockTransport(respond))
    def factory(key):
        return genai.Client(api_key=key, vertexai=False, enterprise=False,
            http_options=types.HttpOptions(base_url="https://generativelanguage.googleapis.com", httpx_client=transport,
                                          retry_options=types.HttpRetryOptions(attempts=1)))
    adapter = google_image.GoogleImageEditor(ImageEditConfig("google", model), "synthetic-key", factory)
    if finish == "STOP":
        result = adapter.edit(original, "Add a square")
        assert result.data == original and result.reported_model == "synthetic-reported"
    else:
        with pytest.raises(google_image.ImageProviderError): adapter.edit(original, "Add a square")
    assert len(seen) == 1 and seen[0][0].endswith("/models/" + model.removeprefix("models/") + ":generateContent")
    options = seen[0][1]["generationConfig"]
    if model == "synthetic-image":
        assert options["maxOutputTokens"] == 8192
    else:
        assert "maxOutputTokens" not in options and "max_output_tokens" not in options
        assert options["candidateCount"] == 1
    sent = seen[0][1]["contents"][0]["parts"][1]["inlineData"]
    assert base64.urlsafe_b64decode(sent["data"]) == original
    assert sent.get("mimeType", sent.get("mime_type")) == "image/png"
    transport.close()


@pytest.mark.parametrize("code,status", [(400, "INVALID_ARGUMENT"), (403, "PERMISSION_DENIED"), (429, "RESOURCE_EXHAUSTED")])
def test_native_sdk_error_retains_masked_reason_and_fields_without_retry(code, status):
    import base64
    import json
    import httpx
    from google import genai
    from google.genai import types
    original = png()
    key, prompt = "synthetic-key", "private synthetic edit prompt"
    calls = []
    def respond(request):
        calls.append(request)
        return httpx.Response(code, headers={"set-cookie": "private-cookie", "x-request-id": "synthetic-request"},
            json={"error": {"code": code, "status": status, "message": "Rejected option; " + key + " " + prompt,
                "details": [{"@type": "type.googleapis.com/google.rpc.BadRequest", "fieldViolations": [
                    {"field": "generationConfig.imageConfig.imageSize", "description": "Unsupported image size"}],
                    "metadata": {"consumer": "projects/private"}, "data": base64.b64encode(original).decode()}]}})
    http = httpx.Client(transport=httpx.MockTransport(respond))
    def factory(secret):
        return genai.Client(api_key=secret, vertexai=False, enterprise=False,
            http_options=types.HttpOptions(base_url="https://generativelanguage.googleapis.com", httpx_client=http,
                                          retry_options=types.HttpRetryOptions(attempts=1)))
    adapter = google_image.GoogleImageEditor(ImageEditConfig("google", "synthetic-image"), key, factory)
    with pytest.raises(google_image.ImageProviderError) as caught:
        adapter.edit(original, prompt)
    diagnostic = caught.value.diagnostic
    assert diagnostic["response"]["http_status"] == code
    assert diagnostic["response"]["error"]["status"] == status
    assert "Rejected option" in str(caught.value)
    assert "Rejected option" in diagnostic["response"]["error"]["message"]
    assert "generationConfig.imageConfig.imageSize" in json.dumps(diagnostic)
    assert diagnostic["request_summary"]["generation_options"]["max_output_tokens"] == 8192
    assert diagnostic["response"]["headers"]["x-request-id"] == "synthetic-request"
    assert len(calls) == 1
    assert diagnostic["request_summary"]["endpoint"] == str(calls[0].url)
    assert diagnostic["request_summary"]["headers"]["x-goog-api-key"] == "[REDACTED]"
    http.close()  # This test owns its supplied transport, as create_client owns production transport.
    rendered = str(caught.value) + json.dumps(diagnostic)
    assert all(value not in rendered for value in (key, prompt, "private-cookie", "projects/private", base64.b64encode(original).decode()))


def test_text_only_request_contains_no_image():
    client = MagicMock()
    client.models.generate_content.return_value = reply()
    adapter = google_image.GoogleImageEditor(ImageEditConfig("google", "gemini-nano-banana-3"), "synthetic-key", lambda _: client)
    assert adapter.create("a cartoon press").data == png()
    parts = client.models.generate_content.call_args.kwargs["contents"][0].parts
    assert len(parts) == 1 and parts[0].text == "a cartoon press" and parts[0].inline_data is None
    client.models.generate_content.assert_called_once()
