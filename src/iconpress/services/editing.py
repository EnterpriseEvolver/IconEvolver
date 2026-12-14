"""Core-controlled editing and export. UI receives handles, never approval flags."""

from collections import OrderedDict
from datetime import datetime, timezone
from hashlib import sha256
import threading
from uuid import uuid4

from iconpress.credentials.store import CredentialStore
from iconpress.domain.editing import EditedAsset, EditPreview, ImageEditConfig, ImageProviderError, ImageResult
from iconpress.domain.intent import bounded_text
from iconpress.domain.verification import fingerprint
from iconpress.policy.engine import Policy, evaluate
from iconpress.services.export import bundle_files, write_new_bundle
from iconpress.services.guard import AuthorizationError, GuardedEditor
from iconpress.services.raster import decode_image, preview_png
from iconpress.services.diagnostics import masked_diagnostic


class EditingError(Exception):
    """Sanitized application-facing edit/export failure."""

    def __init__(self, message, diagnostic=None):
        super().__init__(message)
        self.diagnostic = diagnostic


class EditingService:
    def __init__(self, verifier, media_fetch, credentials=None, policy_loader=Policy.load, editor_factory=None):
        self.verifier, self.media_fetch, self.policy_loader = verifier, media_fetch, policy_loader
        self.credentials = credentials if credentials is not None else CredentialStore()
        self.editor_factory = editor_factory
        self._edits = OrderedDict()
        self._lock = threading.Lock()

    def generate(self, record, preferences, prompt, config, *, context_valid=lambda: True):
        local = False
        try:
            prompt = bounded_text(prompt, 1000)
            config = ImageEditConfig(config.provider, config.model)
            if not context_valid():
                raise EditingError("Editing context changed; reopen the editor.")
            decision = evaluate(record.asset, record.evidence, preferences, self.policy_loader())
            if decision.status != "eligible":
                raise EditingError("Editing blocked: " + ", ".join(decision.reason_codes))
            local = config.provider == "local"
            if local:
                prompt = f"Center crop to 1024 x 1024. Style: {config.model}."
            key = None if local else self.credentials.get(config.provider)
            if not local and not key:
                name = "Google" if config.provider == "google" else "OpenAI"
                raise EditingError(f"Use Set up key to add your {name} API key. Paid image access is required.")
            if key and (key in prompt or key in config.model):
                raise EditingError("Remove the API key from the prompt/model and use only the masked key field.")
            guard = GuardedEditor(self.verifier, None, self.policy_loader, self.media_fetch)
            original, evidence, decision = guard.prepare(record.asset, record.evidence, preferences, context_valid=context_valid)
            if local:
                from iconpress.services.raster import local_icon
            elif self.editor_factory is not None:
                editor = self.editor_factory(config, key)
            elif config.provider == "openai":
                from iconpress.providers.openai_image import OpenAIImageEditor
                editor = OpenAIImageEditor(config, key)
            else:
                from iconpress.providers.google_image import GoogleImageEditor
                editor = GoogleImageEditor(config, key)
            current_policy = self.policy_loader()
            if (not context_valid() or current_policy.digest != decision.policy_sha256
                    or evaluate(record.asset, evidence, preferences, current_policy).status != "eligible"):
                raise EditingError("Editing context changed before upload; no image was sent.")
            if local:
                result = ImageResult(local_icon(original, config.model), "image/png", "local", config.model)
            else:
                from iconpress.orchestration.editing import invoke_image_editor
                result = invoke_image_editor(editor, original, prompt)
            if (not isinstance(result, ImageResult) or result.provider != config.provider
                    or result.requested_model != config.model or result.mime_type not in {"image/png", "image/jpeg"}):
                raise EditingError("Image provider returned an invalid result.")
            for value in (result.reported_model, result.request_id):
                if value is not None and key and (key in bounded_text(value, 200)):
                    raise EditingError("Invalid provider metadata.")
            with decode_image(result.data, result.mime_type):
                pass
            latest = self.verifier.verify(record.asset)
            policy = self.policy_loader()
            if policy.digest != decision.policy_sha256 or not context_valid():
                raise EditingError("Policy/preferences/context changed while editing; result is not available for export.")
            GuardedEditor._check_source(record.asset, evidence, latest, preferences, policy)
            artifact = EditedAsset(record.asset, evidence, preferences, decision, original,
                sha256(original).hexdigest(), result, sha256(result.data).hexdigest(), prompt,
                datetime.now(timezone.utc).isoformat())
            preview = EditPreview(uuid4().hex, preview_png(original, evidence.media_type),
                                  preview_png(result.data, result.mime_type), result.provider,
                                  result.requested_model, result.reported_model)
            with self._lock:
                self._edits[preview.handle] = artifact
                while len(self._edits) > 4:
                    self._edits.popitem(last=False)
            return preview
        except EditingError:
            raise
        except ImageProviderError as exc:
            secrets = (key, prompt)
            message = masked_diagnostic(str(exc), secrets)
            diagnostic = masked_diagnostic(exc.diagnostic, secrets) if exc.diagnostic else None
            raise EditingError(message, diagnostic) from None
        except AuthorizationError as exc:
            raise EditingError("Source authorization failed: " + str(exc)) from None
        except ImportError:
            raise EditingError("Image editing dependencies unavailable. Install the ai extra; no image result was accepted.") from None
        except Exception:
            if local:
                raise EditingError("Could not apply the local style. Check the original and try another image.") from None
            raise EditingError("Image editing failed. Check model access, paid billing, quota and connectivity. "
                               "No successful image result was accepted.") from None

    def _authorize_export(self, artifact, preferences, context_valid):
        if not context_valid() or fingerprint(preferences) != fingerprint(artifact.preferences):
            raise EditingError("Preferences or editing context changed; reopen the editor.")
        policy = self.policy_loader()
        if (policy.digest != artifact.decision.policy_sha256
                or sha256(artifact.original).hexdigest() != artifact.source_sha256
                or sha256(artifact.result.data).hexdigest() != artifact.result_sha256):
            raise EditingError("Policy or image identity changed; export refused.")
        latest = self.verifier.verify(artifact.asset)
        GuardedEditor._check_source(artifact.asset, artifact.evidence, latest, preferences, policy)
        if not context_valid() or self.policy_loader().digest != policy.digest:
            raise EditingError("Export context changed; export refused.")
        return latest, evaluate(artifact.asset, latest, preferences, policy), policy

    def export(self, handle, preferences, destination, *, teams=None, context_valid=lambda: True):
        if not isinstance(handle, str):
            raise EditingError("A service-issued result handle is required.")
        with self._lock:
            artifact = self._edits.get(handle)
        if artifact is None:
            raise EditingError("No current service-issued image result. Generate an eligible edit first.")
        return self._publish(artifact, preferences, destination, teams, context_valid, False)

    def export_saved(self, folder, preferences, destination, *, teams=None, context_valid=lambda: True):
        from iconpress.services.saved_bundle import read_bundle
        try:
            artifact = read_bundle(folder)
        except Exception:
            raise EditingError("Choose a complete, unchanged IconPress export folder with its original and edited images.") from None
        saved = artifact.preferences
        if (saved.intended_use != preferences.intended_use or saved.accepts_credit != preferences.accepts_credit
                or saved.accepts_share_alike != preferences.accepts_share_alike
                or saved.software_license_label.casefold() != preferences.software_license_label.casefold()):
            raise EditingError("Match the use, software license and notice settings in the saved provenance.json first.")
        # Older builds recorded the default label with two different capitalizations.
        preferences = saved
        return self._publish(artifact, preferences, destination, teams, context_valid, True)

    def _publish(self, artifact, preferences, destination, teams, context_valid, imported):
        try:
            evidence, decision, policy = self._authorize_export(artifact, preferences, context_valid)
            files = bundle_files(artifact, evidence, decision, policy, teams=teams, imported=imported)
            return write_new_bundle(destination, files,
                authorize=lambda: self._authorize_export(artifact, preferences, context_valid))
        except EditingError:
            raise
        except Exception:
            raise EditingError("Export did not complete. Check source eligibility, destination permissions and existing folders. "
                               "No new complete bundle was published.") from None

    def discard(self, handle):
        with self._lock:
            self._edits.pop(handle, None)

    def clear(self):
        with self._lock:
            self._edits.clear()
