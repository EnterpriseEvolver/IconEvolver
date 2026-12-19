"""One paid Image API edit of a verified original, without retries or redirects."""

from base64 import b64decode
import json
import time

from iconevolver.domain.editing import ImageProviderError, ImageResult
from iconevolver.domain.intent import bounded_text
from iconevolver.services.diagnostics import masked_diagnostic
from iconevolver.services.raster import RasterError, decode_image

ENDPOINT = "https://api.openai.com/v1/images/edits"
MAX_RESPONSE_BYTES = 20_000_000


class OpenAIImageEditor:
    def __init__(self, config, key, transport=None):
        self.config, self._key, self._transport = config, key, transport

    def create(self, prompt):
        return self._request(None, prompt)

    def edit(self, image_bytes, prompt):
        if not image_bytes:
            raise ImageProviderError("A verified original is required.")
        return self._request(image_bytes, prompt)

    def _request(self, image_bytes, prompt):
        import httpx

        prompt = bounded_text(prompt, 1000)
        if self.config.provider != "openai" or self._key in prompt or self._key in self.config.model:
            raise ImageProviderError("Check the selected provider, model and prompt.")
        options = {"model": self.config.model, "n": 1, "size": "1024x1024", "output_format": "png"}
        if image_bytes is None:
            url = "https://api.openai.com/v1/images/generations"
            payload = {"json": {**options, "prompt": prompt}}
        else:
            url = ENDPOINT
            with decode_image(image_bytes):
                pass
            png = image_bytes.startswith(b"\x89PNG\r\n\x1a\n")
            upload = ("original.png" if png else "original.jpg", image_bytes, "image/png" if png else "image/jpeg")
            payload = {"data": {**options, "prompt": prompt}, "files": {"image[]": upload}}
        started = time.monotonic()
        try:
            with httpx.Client(transport=self._transport, timeout=120, trust_env=False, follow_redirects=False) as client:
                with client.stream("POST", url, headers={"Authorization": "Bearer " + self._key},
                                   **payload) as response:
                    body = bytearray()
                    for chunk in response.iter_bytes(chunk_size=65536):
                        body.extend(chunk)
                        if len(body) > MAX_RESPONSE_BYTES or time.monotonic() - started > 120:
                            raise ImageProviderError("OpenAI response exceeded the size or time limit.")
        except httpx.HTTPError:
            raise ImageProviderError("OpenAI connection failed. Check connectivity and usage before retrying.") from None

        try:
            payload = json.loads(body)
        except (ValueError, RecursionError):
            payload = None
        if not response.is_success:
            error = payload.get("error") if isinstance(payload, dict) else None
            fields = {k: error[k] for k in ("type", "param", "code", "message")
                      if isinstance(error, dict) and isinstance(error.get(k), str)}
            diagnostic = masked_diagnostic({"request": {"endpoint": url, **options},
                                            "response": {"http_status": response.status_code, "error": fields}},
                                           (self._key, prompt))
            hint = {401: "Check your API key.", 403: "Check project access.", 429: "Check quota and billing.",
                    400: "Check the model and input.", 404: "Check the model ID."}.get(response.status_code, "")
            raise ImageProviderError(f"OpenAI HTTP {response.status_code}. {hint} Open Error details.", diagnostic)
        try:
            items = payload["data"]
            if not isinstance(items, list) or len(items) != 1:
                raise ValueError
            data = b64decode(items[0]["b64_json"], validate=True)
            with decode_image(data, "image/png"):
                pass
            return ImageResult(data, "image/png", "openai", self.config.model,
                               payload.get("model"), response.headers.get("x-request-id"))
        except (KeyError, TypeError, ValueError, RasterError):
            raise ImageProviderError("OpenAI did not return one valid PNG. No automatic retry.") from None
