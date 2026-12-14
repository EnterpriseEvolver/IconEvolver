"""Google image adapter: inline verified source, no tools, retries or fallback."""

import time

from iconpress.domain.editing import ImageResult
from iconpress.domain.intent import bounded_text
from iconpress.services.raster import decode_image

MAX_RESPONSE_BYTES = 20_000_000


class ImageProviderError(Exception):
    """Controlled failure; SDK bodies/messages and credentials stay private."""


def create_client(key):
    import httpx
    from google import genai
    from google.genai import types

    def bounded_response(response):
        started = response.request.extensions.get("iconpress_started", time.monotonic())
        data = bytearray()
        for chunk in response.iter_bytes(chunk_size=65536):
            data.extend(chunk)
            if len(data) > MAX_RESPONSE_BYTES or time.monotonic() - started > 120:
                response.close()
                raise ImageProviderError("Image provider response exceeded the size/time limit.")
        response._content = bytes(data)

    transport = httpx.Client(timeout=120, trust_env=False, follow_redirects=False,
        event_hooks={"request": [lambda request: request.extensions.update(iconpress_started=time.monotonic())],
                     "response": [bounded_response]})
    try:
        return genai.Client(api_key=key, vertexai=False, enterprise=False,
                            http_options=types.HttpOptions(base_url="https://generativelanguage.googleapis.com",
                                timeout=120_000, retry_options=types.HttpRetryOptions(attempts=1), httpx_client=transport))
    except Exception:
        transport.close()
        raise


class GoogleImageEditor:
    def __init__(self, config, key, client_factory=create_client):
        self.config, self._key, self._client_factory = config, key, client_factory

    def edit(self, image_bytes, prompt):
        client = None
        try:
            from google.genai import types
            prompt = bounded_text(prompt, 1000)
            if self._key in prompt or self._key in self.config.model:
                raise ValueError("Credential in prompt/model")
            # Decode only to identify MIME. The exact source bytes are sent unchanged.
            with decode_image(image_bytes) as image:
                pass
            mime = "image/png" if image_bytes.startswith(b"\x89PNG\r\n\x1a\n") else "image/jpeg"
            client = self._client_factory(self._key)
            response = client.models.generate_content(model=self.config.model,
                contents=[types.Content(role="user", parts=[types.Part.from_text(text=prompt),
                    types.Part.from_bytes(data=image_bytes, mime_type=mime)])],
                config=types.GenerateContentConfig(candidate_count=1, max_output_tokens=8192,
                    automatic_continuation=False,
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                    response_modalities=["TEXT", "IMAGE"],
                    image_config=types.ImageConfig(aspect_ratio="1:1", image_size="1K")))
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
        except Exception:
            raise ImageProviderError("Google image editing failed. Check model access, paid API billing, quota and connectivity. "
                                     "No image result was accepted and no alternate provider was called.") from None
        finally:
            if client is not None:
                try:
                    client.close()
                except Exception:
                    pass
