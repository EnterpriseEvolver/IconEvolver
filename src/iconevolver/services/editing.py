"""Core-controlled editing and export. UI receives handles, never approval flags."""

from collections import OrderedDict
from contextlib import nullcontext
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import threading
from uuid import uuid4

from iconevolver.credentials.store import CredentialStore
from iconevolver.domain.assets import Asset
from iconevolver.domain.editing import EditedAsset, GeneratedImage, EditPreview, ImageEditConfig, ImageProviderError, ImageResult
from iconevolver.domain.intent import bounded_text
from iconevolver.domain.verification import fingerprint
from iconevolver.policy.engine import Policy, evaluate
from iconevolver.services import image_library
from iconevolver.services.export import bundle_files, write_new_bundle
from iconevolver.services.guard import AuthorizationError, GuardedEditor
from iconevolver.services.raster import RasterError, decode_image, preview_png
from iconevolver.services.diagnostics import masked_diagnostic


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

    def provider_editor(self, config, key):
        if self.editor_factory is not None:
            return self.editor_factory(config, key)
        if config.provider == "openai":
            from iconevolver.providers.openai_image import OpenAIImageEditor
            return OpenAIImageEditor(config, key)
        if config.provider == "google":
            from iconevolver.providers.google_image import GoogleImageEditor
            return GoogleImageEditor(config, key)
        raise EditingError("Choose a supported image provider.")

    def generate(self, record, preferences, prompt, config, *, context_valid=lambda: True):
        if record is None:
            raise EditingError("Select a verified image to edit.")
        return self._run(record, preferences, prompt, config, context_valid)

    def create(self, preferences, prompt, config, *, context_valid=lambda: True):
        return self._run(None, preferences, prompt, config, context_valid)

    def revise(self, draft, preferences, prompt, config, *, context_valid=lambda: True):
        current, metadata = image_library.load_for_edit(draft.key)
        if metadata is None or current.source != draft.source:
            raise EditingError("The saved image changed. Reopen My Images.")
        policy = self.policy_loader()
        asset, evidence, _, _ = self._library_source(current, metadata, policy)
        return self._run(None, preferences, prompt, config, context_valid,
                         saved=(current, asset, evidence, policy.digest))

    def _run(self, record, preferences, prompt, config, context_valid, *, saved=None):
        local = False
        key = None
        try:
            prompt = bounded_text(prompt, 1000)
            config = ImageEditConfig(config.provider, config.model)
            if not context_valid():
                raise EditingError("Editing context changed; reopen the editor.")
            policy = self.policy_loader()
            asset, evidence = (record.asset, record.evidence) if record is not None else (None, None)
            if saved is not None:
                draft, asset, evidence, saved_policy = saved
                if policy.digest != saved_policy:
                    raise EditingError("The license policy changed. Reopen My Images.")
            if asset is None:
                if ((config.provider == "local" and saved is None) or not policy.validated()
                        or preferences.intended_use == "brand"):
                    raise EditingError("New images require a paid provider, valid policy and non-brand use.")
            else:
                decision = evaluate(asset, evidence, preferences, policy)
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
            original = None
            if asset is not None:
                guard = GuardedEditor(self.verifier, None, self.policy_loader, self.media_fetch)
                original, evidence, decision = guard.prepare(
                    asset, evidence, preferences, context_valid=context_valid,
                    media_pin=record.media_pin if record is not None else None)
            input_image = draft.source if saved is not None else original
            if local:
                from iconevolver.services.raster import local_icon
            else:
                editor = self.provider_editor(config, key)
            current_policy = self.policy_loader()
            if (not context_valid() or current_policy.digest != policy.digest
                    or (asset is not None and evaluate(asset, evidence, preferences, current_policy).status != "eligible")):
                raise EditingError("Editing context changed before upload; no image was sent.")
            if local:
                result = ImageResult(local_icon(input_image, config.model), "image/png", "local", config.model)
            else:
                from iconevolver.orchestration.editing import invoke_image_editor
                result = invoke_image_editor(editor, input_image, prompt)
            if (not isinstance(result, ImageResult) or result.provider != config.provider
                    or result.requested_model != config.model or result.mime_type not in {"image/png", "image/jpeg"}):
                raise EditingError("Image provider returned an invalid result.")
            for value in (result.reported_model, result.request_id):
                if value is not None and key and (key in bounded_text(value, 200)):
                    raise EditingError("Invalid provider metadata.")
            with decode_image(result.data, result.mime_type):
                pass
            latest = self.verifier.verify(asset) if asset is not None else None
            if self.policy_loader().digest != policy.digest or not context_valid():
                raise EditingError("Policy/preferences/context changed while editing; result is not available for export.")
            now = datetime.now(timezone.utc).isoformat()
            previous_hash = sha256(input_image).hexdigest() if saved is not None else None
            result_hash = sha256(result.data).hexdigest()
            if asset is None:
                artifact = GeneratedImage(preferences, policy.digest, result, result_hash, prompt, now, previous_hash)
            else:
                GuardedEditor._check_source(asset, evidence, latest, preferences, policy)
                artifact = EditedAsset(asset, evidence, preferences, decision, original,
                    sha256(original).hexdigest(), result, result_hash, prompt, now, previous_hash)
            preview = EditPreview(uuid4().hex, preview_png(input_image) if input_image else b"",
                                  preview_png(result.data, result.mime_type), result.provider,
                                  result.requested_model, result.reported_model)
            with self._lock:
                if previous_hash is not None:
                    image_library.inherit_brand(previous_hash, result_hash)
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
        if isinstance(artifact, GeneratedImage):
            if (not policy.validated() or policy.digest != artifact.policy_sha256 or preferences.intended_use == "brand"
                    or sha256(artifact.result.data).hexdigest() != artifact.result_sha256):
                raise EditingError("Generated image or policy changed.")
            return None, None, policy
        if (policy.digest != artifact.decision.policy_sha256
                or sha256(artifact.original).hexdigest() != artifact.source_sha256
                or sha256(artifact.result.data).hexdigest() != artifact.result_sha256):
            raise EditingError("Policy or image identity changed; export refused.")
        latest = self.verifier.verify(artifact.asset)
        GuardedEditor._check_source(artifact.asset, artifact.evidence, latest, preferences, policy)
        if not context_valid() or self.policy_loader().digest != policy.digest:
            raise EditingError("Export context changed; export refused.")
        return latest, evaluate(artifact.asset, latest, preferences, policy), policy

    def _shareable_creation(self, handle, preferences, context_valid):
        with self._lock:
            artifact = self._edits.get(handle)
        if not isinstance(artifact, GeneratedImage):
            raise EditingError("Only a current Create from scratch result can be shared.")
        if image_library.is_brand(artifact.result_sha256):
            raise EditingError(image_library.BRAND_SHARING_BLOCKED)
        self._authorize_export(artifact, preferences, context_valid)
        return artifact

    def creation_license(self, handle, preferences, context_valid):
        from iconevolver.services.itch import CC0_NOTICE

        self._shareable_creation(handle, preferences, context_valid)
        return CC0_NOTICE

    def share_creation(self, handle, preferences, title, credit, consent, *, url="", exe="",
                         destination=None, context_valid=lambda: True, community_keywords=None):
        from iconevolver.services import community, itch

        def authorize():
            return self._shareable_creation(handle, preferences, context_valid)

        artifact = authorize()
        key = self.credentials.get(artifact.result.provider)
        if key and (key in title or key in credit or key in url or key in (community_keywords or "")):
            raise EditingError("Remove the API key from the sharing fields.")
        item = itch.Contribution.prepare(artifact, title, credit, consent)
        listing = None
        if community_keywords is not None:
            listing = community.prepare(item.title, item.credit, url, community_keywords)
        if destination is not None:
            authorize()
            with image_library.community_export(artifact.result_sha256):
                itch.pack(destination, [item.row()])
            message = "Saved one CC0 image and credits locally. No upload."
        else:
            count = itch.publish(item, url, exe, authorize)
            message = f"Butler accepted the upload ({count} images). Check processing and visibility on itch.io."
        if listing:
            try:
                community.save_local(listing)
                message += " Listed in Community on this PC only."
            except OSError:
                message += " Could not save local listing. Do not repeat the upload."
        return message

    def export(self, handle, preferences, destination, *, teams=None, context_valid=lambda: True):
        if not isinstance(handle, str):
            raise EditingError("A service-issued result handle is required.")
        with self._lock:
            artifact = self._edits.get(handle)
        if artifact is None:
            raise EditingError("No current service-issued image result. Generate an eligible edit first.")
        return self._publish(artifact, preferences, destination, teams, context_valid, False)

    def community_candidate(self, handle):
        with self._lock:
            return self._community_artifact(self._edits.get(handle))

    def brand_reserved(self, handle):
        with self._lock:
            artifact = self._edits.get(handle)
        return artifact is not None and image_library.is_brand(artifact.result_sha256)

    def _brand_check(self, handle, preferences, context_valid):
        from iconevolver.services.community_pack import source_receipt

        with self._lock:
            artifact = self._edits.get(handle)
        if artifact is None:
            raise EditingError("Generate or edit an image before saving a brand asset.")
        try:
            evidence, decision, policy = self._authorize_export(artifact, preferences, context_valid)
            if evidence is not None:
                source_receipt(artifact.asset, evidence, policy)
        except (ValueError, AuthorizationError) as exc:
            raise EditingError("Brand export requires a current, verified Wikimedia Commons CC0 1.0 source. "
                               + str(exc)) from None
        return artifact, evidence, decision, policy

    def check_brand_source(self, handle, preferences, *, context_valid=lambda: True):
        _, evidence, _, _ = self._brand_check(handle, preferences, context_valid)
        if evidence is None:
            return "Text-only creation. Review the output, provider terms and third-party rights before adopting the mark."
        return f"Verified Wikimedia Commons CC0 1.0 (file revision {evidence.revision}). The source permits commercial adaptation."

    def export_brand(self, handle, preferences, destination, *, owner, mark, add_tm=False, context_valid=lambda: True):
        try:
            brand = {"owner": bounded_text(owner, 120), "mark": bounded_text(mark, 90), "tm": add_tm is True}
        except ValueError:
            raise EditingError("Enter the brand name and owner.") from None
        artifact, evidence, decision, policy = self._brand_check(handle, preferences, context_valid)
        files = bundle_files(artifact, evidence, decision, policy, brand=brand)

        def authorize():
            if self._edits.get(handle) is not artifact or not context_valid() or self.policy_loader().digest != policy.digest:
                raise EditingError("The editing context changed before saving the brand asset.")

        try:
            with self._lock, image_library.brand_export(artifact.result_sha256):
                return write_new_bundle(destination, files, authorize=authorize)
        except (OSError, ValueError):
            raise EditingError("Choose a new folder in a writable location for the brand export.") from None

    @staticmethod
    def _community_artifact(artifact):
        from iconevolver.services.itch import CC0_URL

        return isinstance(artifact, GeneratedImage) or (isinstance(artifact, EditedAsset)
            and artifact.evidence.provider == "wikimedia_commons" and artifact.evidence.license_uri == CC0_URL)

    def save_community_image(self, handle, preferences, name, *, keywords=(), context_valid=lambda: True):
        """Save a service-issued image locally with provenance and without a CC0 dedication."""
        from PIL import Image
        from iconevolver.services.community_pack import source_receipt, suggested_keywords

        with self._lock:
            artifact = self._edits.get(handle)
        if not self._community_artifact(artifact):
            raise EditingError("Save a text-only creation or a verified Commons CC0 1.0 edit to My Images.")
        try:
            name = bounded_text(name, 120)
            latest, _, policy = self._authorize_export(artifact, preferences, context_valid)
            provenance = {"source": {"kind": "text-only"}, "policy": policy.digest,
                          "sha256": artifact.result_sha256, "mime": artifact.result.mime_type}
            tags = suggested_keywords(*keywords)
            if tags:
                provenance["community_keywords"] = tags
            if artifact.previous_image_sha256:
                provenance["previous_image_sha256"] = artifact.previous_image_sha256
            if latest is not None:
                provenance.update(source=source_receipt(artifact.asset, latest, policy),
                                  asset=asdict(artifact.asset), snapshot=latest.snapshot_sha256)
            metadata = json.dumps(provenance)
            if len(metadata) > 8192:
                raise EditingError("The source provenance is too large to store in My Images.")
            data = artifact.result.data
            with decode_image(data, artifact.result.mime_type) as image:
                image.thumbnail((88, 60), Image.Resampling.LANCZOS)
                image.info.clear()
                thumb = BytesIO()
                image.save(thumb, "PNG")
            with self._lock:
                if self._edits.get(handle) is not artifact or not context_valid():
                    raise EditingError("Editing context changed before the image was saved.")
                return image_library.save(image_library.Draft(name, data, "{}"), thumb.getvalue(), provenance=metadata)
        except (ValueError, AuthorizationError, RasterError) as exc:
            raise EditingError(str(exc)) from None

    def _library_source(self, draft, metadata, policy):
        from iconevolver.services.community_pack import source_receipt

        try:
            if not isinstance(metadata, str) or not 0 < len(metadata) <= 8192:
                raise ValueError
            saved = json.loads(metadata)
            if not policy.validated() or saved["policy"] != policy.digest:
                raise EditingError("The license policy changed. Save a newly verified result.")
            if saved["sha256"] != sha256(draft.source).hexdigest():
                raise EditingError("The saved image differs from its Community provenance.")
            source = saved["source"]
            asset = latest = None
            if source != {"kind": "text-only"}:
                asset = Asset(**saved["asset"])
                latest = self.verifier.verify(asset)
                if (source_receipt(asset, latest, policy) != source
                        or latest.snapshot_sha256 != saved["snapshot"]):
                    raise EditingError("The Commons source changed. Verify it again and save a new result.")
            with decode_image(draft.source, saved["mime"]):
                pass
            return asset, latest, source, saved["mime"]
        except (KeyError, TypeError, ValueError, RasterError, RecursionError):
            raise EditingError("Could not verify saved Community artwork. Check the source and try again.") from None

    @staticmethod
    def library_community_suggestions(key):
        from iconevolver.services.community_pack import draft_title, suggested_keywords

        item, metadata = image_library.load_community(key)
        try:
            tags = json.loads(metadata).get("community_keywords", [])
            if not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags):
                raise ValueError
        except (ValueError, AttributeError, RecursionError):
            raise EditingError("The saved Community provenance is damaged.") from None
        title = draft_title(item.name)
        return title, suggested_keywords(title, *tags[:8]) or ("artwork",)

    def export_library_community(self, key, destination, *, consent, details=None, context_valid=lambda: True):
        from iconevolver.services.community_pack import draft_filename_matches, make_pack

        if consent is not True or not context_valid():
            raise EditingError("Community export requires CC0 consent and an active window.")
        draft, metadata = image_library.load_community(key)
        policy = self.policy_loader()
        _, _, source, mime = self._library_source(draft, metadata, policy)
        try:
            result = ImageResult(draft.source, mime, "local", "Saved Community artwork")
            if details is not None and not draft_filename_matches(details["title"], Path(destination).name):
                raise EditingError("The ZIP filename must include the image title.")
            data = make_pack(result, source, draft=details)
            if not context_valid() or self.policy_loader().digest != policy.digest:
                raise EditingError("The export context or policy changed before the ZIP was saved.")
            with image_library.community_export(sha256(draft.source).hexdigest()):
                return self._write_community_zip(destination, data)
        except (KeyError, TypeError, ValueError, RasterError, RecursionError):
            raise EditingError("Could not verify saved Community artwork. Check the source and try again.") from None

    def export_community(self, handle, preferences, destination, *, consent, details=None, context_valid=lambda: True):
        from iconevolver.services.community_pack import draft_filename_matches, make_pack, source_receipt

        with self._lock:
            artifact = self._edits.get(handle)
        if consent is not True or not self._community_artifact(artifact):
            raise EditingError("Community sharing requires a current text-only creation or Commons CC0 1.0 remix and CC0 consent.")
        if image_library.is_brand(artifact.result_sha256):
            raise EditingError(image_library.BRAND_SHARING_BLOCKED)
        try:
            latest, _, policy = self._authorize_export(artifact, preferences, context_valid)
            source = ({"kind": "text-only"} if latest is None else source_receipt(artifact.asset, latest, policy))
            if details is not None and not draft_filename_matches(details["title"], Path(destination).name):
                raise EditingError("The ZIP filename must include the image title.")
            data = make_pack(artifact.result, source, draft=details)
            with self._lock:
                if self._edits.get(handle) is not artifact or not context_valid():
                    raise EditingError("Editing context changed before the Community ZIP was saved.")
                with image_library.community_export(artifact.result_sha256):
                    return self._write_community_zip(destination, data)
        except (ValueError, AuthorizationError) as exc:
            raise EditingError(str(exc)) from None

    @staticmethod
    def _write_community_zip(destination, data):
        path = Path(destination)
        try:
            stream = path.open("xb")
            try:
                with stream:
                    stream.write(data)
            except OSError:
                path.unlink(missing_ok=True)
                raise
        except OSError:
            raise EditingError("Choose a new ZIP filename in a writable folder.") from None
        return path

    def export_original(self, record, preferences, destination, *, teams="fit", context_valid=lambda: True):
        """Keep the verified source bytes intact and derive each format from them."""
        try:
            guard = GuardedEditor(self.verifier, None, self.policy_loader, self.media_fetch)
            data, evidence, decision = guard.prepare(
                record.asset, record.evidence, preferences, context_valid=context_valid, media_pin=record.media_pin)
            digest = sha256(data).hexdigest()
            result = ImageResult(data, evidence.media_type, "local", "Original")
            artifact = EditedAsset(record.asset, evidence, preferences, decision, data, digest,
                                   result, digest, "", datetime.now(timezone.utc).isoformat())
        except Exception:
            raise EditingError("Could not verify the original. Check eligibility and your connection.") from None
        return self._publish(artifact, preferences, destination, teams, context_valid, False)

    def export_saved(self, folder, preferences, destination, *, teams=None, context_valid=lambda: True):
        from iconevolver.services.saved_bundle import read_bundle
        try:
            artifact, brand = read_bundle(folder, include_brand=True)
        except Exception:
            raise EditingError("Choose a complete, unchanged IconEvolver export folder with its original and edited images.") from None
        saved = artifact.preferences
        if (saved.intended_use != preferences.intended_use or saved.accepts_credit != preferences.accepts_credit
                or saved.accepts_share_alike != preferences.accepts_share_alike
                or saved.software_license_label.casefold() != preferences.software_license_label.casefold()):
            raise EditingError("Match the use, software license and notice settings in the saved provenance.json first.")
        # Older builds recorded the default label with two different capitalizations.
        preferences = saved
        return self._publish(artifact, preferences, destination, teams, context_valid, True, brand=brand)

    def _publish(self, artifact, preferences, destination, teams, context_valid, imported, *, brand=None):
        try:
            evidence, decision, policy = self._authorize_export(artifact, preferences, context_valid)
            if brand is not None and evidence is not None:
                from iconevolver.services.community_pack import source_receipt
                source_receipt(artifact.asset, evidence, policy)
            files = bundle_files(artifact, evidence, decision, policy, teams=teams, imported=imported, brand=brand)
            with image_library.brand_export(artifact.result_sha256) if brand is not None else nullcontext():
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
