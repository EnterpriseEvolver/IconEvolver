"""Lazy LangChain chat construction; one provider, no automatic fallback."""


def create_chat(config, key):
    common = dict(model=config.model, api_key=key, timeout=30, max_retries=0,
                  max_tokens=1024, cache=False, callbacks=[], verbose=False)
    if config.provider == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(**common, base_url="https://api.openai.com/v1")
    if config.provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(**common, base_url="https://api.anthropic.com")
    if config.provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(**common, vertexai=False, base_url="https://generativelanguage.googleapis.com",
                                      use_interactions_api=False)
    raise ValueError("Unsupported reasoning provider.")
