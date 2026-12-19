"""Google image adapter: inline verified source, no tools, retries or fallback."""

from hashlib import sha256
import time

from iconevolver.domain.editing import ImageProviderError, ImageResult
from iconevolver.domain.intent import bounded_text
from iconevolver.services.diagnostics import google_failure
from iconevolver.services.raster import decode_image

MAX_RESPONSE_BYTES = 20_000_000


class _OwnedClient:
    def __init__(self, client, transport):
        self.client, self.transport = client, transport

    @property
    def models(self):
        return self.client.models

    def close(self):
        try:
            self.client.close()
        finally:
            self.transport.close()


def create_client(key):
    import httpx
    from google import genai
    from google.genai import types

    def bounded_response(response):
        started = response.request.extensions.get("iconevolver_started", time.monotonic())
        data = bytearray()
        for chunk in response.iter_bytes(chunk_size=65536):
            data.extend(chunk)
            if len(data) > MAX_RESPONSE_BYTES or time.monotonic() - started > 120:
                response.close()
                raise ImageProviderError("Image provider response exceeded the size/time limit.")
        response._content = bytes(data)

    transport = httpx.Client(timeout=120, trust_env=False, follow_redirects=False,
        event_hooks={"request": [lambda request: request.extensions.update(iconevolver_started=time.monotonic())],
                     "response": [bounded_response]})
    try:
        client = genai.Client(api_key=key, vertexai=False, enterprise=False,
                            http_options=types.HttpOptions(base_url="https://generativelanguage.googleapis.com",
                                timeout=120_000, retry_options=types.HttpRetryOptions(attempts=1), httpx_client=transport))
        return _OwnedClient(client, transport)
    except Exception:
        transport.close()
        raise


class GoogleImageEditor:
    def __init__(self, config, key, client_factory=create_client):
        self.config, self._key, self._client_factory = config, key, client_factory

    def create(self, prompt):
        return self._request(None, prompt)

    def edit(self, image_bytes, prompt):
        if not image_bytes:
            raise ImageProviderError("A verified original is required.")
        return self._request(image_bytes, prompt)

    def _request(self, image_bytes, prompt):
        client = None
        try:
            from google.genai import types
            from google.genai.errors import APIError
            prompt = bounded_text(prompt, 1000)
            if self._key in prompt or self._key in self.config.model:
                raise ValueError("Credential in prompt/model")
            parts = [types.Part.from_text(text=prompt)]
            image_info = None
            if image_bytes is not None:
                with decode_image(image_bytes):
                    pass
                mime = "image/png" if image_bytes.startswith(b"\x89PNG\r\n\x1a\n") else "image/jpeg"
                parts.append(types.Part.from_bytes(data=image_bytes, mime_type=mime))
                image_info = {"mime_type": mime, "byte_count": len(image_bytes), "sha256": sha256(image_bytes).hexdigest()}
            client = self._client_factory(self._key)
            # Nano Banana 3 rejects an explicit output token budget, even for one image.
            model_id = self.config.model.removeprefix("models/")
            token_options = {} if model_id == "gemini-nano-banana-3" else {"max_output_tokens": 8192}
            options = types.GenerateContentConfig(candidate_count=1, **token_options,
                    automatic_continuation=False,
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                    response_modalities=["TEXT", "IMAGE"],
                    image_config=types.ImageConfig(aspect_ratio="1:1", image_size="1K"))
            try:
                response = client.models.generate_content(model=self.config.model,
                    contents=[types.Content(role="user", parts=parts)], config=options)
            except APIError as exc:
                request = {"method": "POST", "configured_api_host": "https://generativelanguage.googleapis.com",
                    "model": self.config.model, "authentication": {"x-goog-api-key": "[REDACTED]"},
                    "generation_options": options.model_dump(mode="json", exclude_none=True),
                    "input_image": image_info}
                diagnostic = google_failure(exc, request, (self._key, prompt))
                code = diagnostic["response"]["http_status"]
                status = diagnostic["response"]["error"]["status"]
                reason = diagnostic["response"]["error"].get("message")
                detail = reason[:220] if isinstance(reason, str) and reason else "See Error details."
                raise ImageProviderError(f"Google HTTP {code} ({status or 'unspecified status'}). {detail} "
                    "No image accepted. No automatic retry.", diagnostic) from None
            candidates = response.candidates or []
            feedback = getattr(response, "prompt_feedback", None)
            blocked = getattr(feedback, "block_reason", None)
            if blocked is not None and getattr(blocked, "value", blocked) not in {"BLOCK_REASON_UNSPECIFIED", 0}:
                raise ValueError("Provider safety rejection")
            if len(candidates) != 1 or getattr(candidates[0].finish_reason, "value", candidates[0].finish_reason) != "STOP":
                raise ValueError("No completed image candidate")
            parts = candidates[0].content.parts if candidates[0].content else []
            images = []
            if not parts or len(parts) > 32:
                raise ValueError("Unexpected image response")
            for part in parts:
                if part.thought:
                    continue
                if part.inline_data:
                    if part.inline_data.mime_type not in {"image/png", "image/jpeg"}:
                        raise ValueError("Unsupported inline format")
                    images.append((part.inline_data.data, part.inline_data.mime_type))
                elif part.text is None:
                    raise ValueError("Non-inline result refused")
            if len(images) != 1:
                raise ValueError("Exactly one generated image required")
            data, mime = images[0]
            with decode_image(data, mime):
                pass
            def metadata(value):
                if value is None:
                    return None
                value = bounded_text(value, 200)
                if self._key in value:
                    raise ValueError("Credential echoed")
                return value
            return ImageResult(data, mime, "google", self.config.model,
                               metadata(response.model_version), metadata(response.response_id))
        except ImageProviderError:
            raise
        except Exception:
            raise ImageProviderError("Google image editing failed. Check model access, paid API billing, quota and connectivity. "
                                     "No image result was accepted and no alternate provider was called.") from None
        finally:
            if client is not None:
                try:
                    client.close()
                except Exception:
                    pass
