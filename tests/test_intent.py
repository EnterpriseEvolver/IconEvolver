"""Synthetic descriptions, keys and provider responses. No live model calls."""

import json
from unittest.mock import MagicMock

import pytest

from iconevolver.credentials.store import CredentialError, CredentialStore
from iconevolver.domain.intent import ReasoningConfig, SearchIntent
from iconevolver.services.intent import IntentError, IntentService

VALID = {"search_terms": "red panda", "edit_prompt": "make a square icon", "requested_use": "commercial"}


@pytest.mark.parametrize("value", [None, {}, {**VALID, "eligible": True}, {**VALID, "search_terms": ""},
    {**VALID, "search_terms": "a" * 201}, {**VALID, "search_terms": "cat\nscript"},
    {**VALID, "requested_use": "approved"}, {**VALID, "edit_prompt": []}])
def test_intent_validation_rejects_invalid_or_authoritative_output(value):
    with pytest.raises(ValueError): SearchIntent.from_mapping(value)


def test_key_storage_explicit_windows_vault_and_no_plaintext_fallback():
    backend = MagicMock()
    backend.get_password.return_value = None
    store = CredentialStore(backend=backend, environ={})
    store.set("google", "synthetic-key")
    assert store.get("google") == "synthetic-key"
    backend.set_password.assert_not_called()
    store.set("google", "synthetic-saved-key", remember=True)
    backend.set_password.assert_called_once_with("IconEvolver.reasoning", "google", "synthetic-saved-key")
    assert store.get("openai") is None
    backend.get_password.return_value = "synthetic-saved-key"
    store.forget("google")
    assert backend.delete_password.call_count == 2
    backend.delete_password.assert_any_call("IconEvolver.reasoning", "google")
    backend.delete_password.assert_any_call("IconPress.reasoning", "google")
    backend.set_password.side_effect = RuntimeError("synthetic-secret remote detail")
    with pytest.raises(CredentialError) as exc: store.set("openai", "synthetic-key", remember=True)
    assert "synthetic-secret" not in str(exc.value)
    assert "openai" not in store._session


def test_environment_keys_are_provider_scoped_and_session_takes_priority():
    store = CredentialStore(backend=MagicMock(), environ={"OPENAI_API_KEY": "synthetic-env"})
    assert store.get("openai") == "synthetic-env"
    store.set("openai", "synthetic-session")
    assert store.get("openai") == "synthetic-session"
    store.clear()
    assert store.get("openai") == "synthetic-env"


def test_missing_key_stops_before_provider_and_config_rejects_custom_endpoint():
    store = CredentialStore(backend=MagicMock(get_password=MagicMock(return_value=None)), environ={})
    factory = MagicMock()
    service = IntentService(store, factory)
    with pytest.raises(IntentError, match="No API key"):
        service.parse("find a cat", ReasoningConfig("google", "synthetic-model"))
    factory.assert_not_called()
    with pytest.raises(ValueError): ReasoningConfig("evil", "model")
    with pytest.raises(ValueError): ReasoningConfig("google", "https://evil.invalid/?key=secret")


def test_key_accidentally_pasted_into_description_is_never_transmitted():
    store = CredentialStore(environ={});store.set("openai", "synthetic-key")
    factory = MagicMock()
    with pytest.raises(IntentError, match="API key detected"):
        IntentService(store, factory).parse("find synthetic-key", ReasoningConfig("openai", "synthetic-model"))
    factory.assert_not_called()


@pytest.mark.parametrize("model", ["https://evil.invalid/model", "models/../other-endpoint", "models/./other"])
def test_model_ids_cannot_be_urls_or_traversal(model):
    with pytest.raises(ValueError): ReasoningConfig("google", model)


@pytest.mark.parametrize("provider", ["openai", "anthropic", "google"])
def test_same_real_langchain_workflow_for_injected_adapters(provider):
    from langchain_core.messages import AIMessage
    from langchain_core.runnables import RunnableLambda
    seen = []
    class Chat:
        def with_structured_output(self, schema, **kwargs):
            assert schema["additionalProperties"] is False
            assert kwargs == {"method": "function_calling", "include_raw": True}
            def run(prompt):
                seen.append(prompt.to_messages())
                return {"parsed": VALID, "raw": AIMessage(content="", response_metadata={"model_name": "reported-synthetic-model"}), "parsing_error": None}
            return RunnableLambda(run)
    factory = MagicMock(return_value=Chat())
    store = CredentialStore(environ={})
    store.set(provider, "synthetic-key")
    config = ReasoningConfig(provider, "requested-synthetic-model")
    result = IntentService(store, factory).parse("Find a red panda for my commercial app", config)
    assert result.intent.search_terms == "red panda" and result.intent.requested_use == "commercial"
    assert result.provider == provider and result.reported_model == "reported-synthetic-model"
    assert result.requested_model == "requested-synthetic-model"
    factory.assert_called_once_with(config, "synthetic-key")
    assert len(seen[0]) == 2 and all(isinstance(message.content, str) for message in seen[0])
    assert "synthetic-key" not in str(seen) and "synthetic-key" not in repr(result)


@pytest.mark.parametrize("bad", ["failure", "invalid", "echo"])
def test_failure_invalid_output_and_echo_do_not_leak_or_fallback(bad):
    from langchain_core.runnables import RunnableLambda
    class Chat:
        def with_structured_output(self, *args, **kwargs):
            def run(prompt):
                if bad == "failure": raise RuntimeError("synthetic-secret")
                return {"parsed": {**VALID, "search_terms": "synthetic-secret"} if bad == "echo" else {"eligible": True}}
            return RunnableLambda(run)
    store = CredentialStore(environ={}); store.set("openai", "synthetic-secret")
    factory = MagicMock(return_value=Chat())
    with pytest.raises(IntentError) as exc:
        IntentService(store, factory).parse("find a cat", ReasoningConfig("openai", "synthetic-model"))
    assert "synthetic-secret" not in str(exc.value)
    factory.assert_called_once()


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
def test_real_provider_sdk_wire_contract_with_mock_http(provider):
    import httpx
    if provider == "anthropic":
        import httpx2 as httpx
    seen = []
    def respond(request):
        payload = json.loads(request.content)
        seen.append((str(request.url), payload))
        tool = {"search_terms": "red panda", "edit_prompt": "", "requested_use": "unspecified"}
        if provider == "openai":
            body = {"id": "synthetic-completion", "object": "chat.completion", "created": 1, "model": "synthetic-reported",
                    "choices": [{"index": 0, "finish_reason": "tool_calls", "message": {"role": "assistant", "content": None,
                    "tool_calls": [{"id": "call_synthetic", "type": "function", "function": {"name": "SearchIntent", "arguments": json.dumps(tool)}}]}}],
                    "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
        else:
            body = {"id": "synthetic-message", "type": "message", "role": "assistant", "model": "synthetic-reported",
                    "content": [{"type": "tool_use", "id": "tool_synthetic", "name": "SearchIntent", "input": tool}],
                    "stop_reason": "tool_use", "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}
        return httpx.Response(200, json=body)
    client = httpx.Client(transport=httpx.MockTransport(respond))
    def factory(config, key):
        if provider == "openai":
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(model=config.model, api_key=key, max_retries=0, http_client=client)
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model=config.model, api_key=key, max_retries=0, http_client=client)
    store = CredentialStore(environ={});store.set(provider, "synthetic-key")
    result = IntentService(store, factory).parse("find a red panda", ReasoningConfig(provider, "synthetic-model"))
    assert result.intent.search_terms == "red panda" and result.reported_model == "synthetic-reported"
    assert len(seen) == 1 and seen[0][1]["model"] == "synthetic-model"
    assert "synthetic-key" not in json.dumps(seen)
    client.close()


def test_real_provider_constructors_bind_without_live_calls():
    from iconevolver.providers.reasoning import create_chat
    from iconevolver.orchestration.intent import SCHEMA
    for provider in ("openai", "anthropic", "google"):
        chat = create_chat(ReasoningConfig(provider, "synthetic-model"), "synthetic-key")
        assert chat.max_retries == 0
        assert chat.with_structured_output(SCHEMA, method="function_calling", include_raw=True) is not None


def test_real_google_sdk_response_contract(monkeypatch):
    from google.genai import types
    from iconevolver.providers.reasoning import create_chat
    config = ReasoningConfig("google", "synthetic-model")
    chat = create_chat(config, "synthetic-key")
    generate = MagicMock(return_value=types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(role="model", parts=[types.Part(
            function_call=types.FunctionCall(name="SearchIntent", args=VALID))]), finish_reason="STOP")],
        model_version="synthetic-reported"))
    monkeypatch.setattr(chat.client.models, "generate_content", generate)
    store = CredentialStore(environ={});store.set("google", "synthetic-key")
    result = IntentService(store, lambda *args: chat).parse("find a red panda", config)
    assert result.intent.search_terms == "red panda"
    generate.assert_called_once()


def test_tracing_disabled_even_when_enabled_in_environment(monkeypatch):
    from langchain_core.runnables import RunnableLambda
    from langsmith.run_helpers import get_tracing_context
    seen = []
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    class Chat:
        def with_structured_output(self, *args, **kwargs):
            def run(prompt):
                seen.append(get_tracing_context()["enabled"])
                return {"parsed": VALID}
            return RunnableLambda(run)
    store = CredentialStore(environ={});store.set("openai", "synthetic-key")
    IntentService(store, lambda *args: Chat()).parse("find a cat", ReasoningConfig("openai", "synthetic-model"))
    assert seen == [False]


def test_style_and_alternatives_are_bounded():
    intent = SearchIntent.from_mapping({**VALID, "style": "cartoon", "alternatives": ["lesser panda"]})
    assert intent.alternatives == ("lesser panda",) and intent.style == "cartoon"
    for invalid in (["a", "b", "c"], "string", ["a\nb"], [None]):
        with pytest.raises(ValueError):
            SearchIntent.from_mapping({**VALID, "alternatives": invalid})
