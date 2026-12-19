"""Controlled LangChain execution of a supplied, already guarded image operation."""


def invoke_image_editor(editor, source_bytes, prompt):
    from langchain_core.runnables import RunnableLambda
    from langsmith import tracing_context
    # No agent, other tools, callback payloads or tracing/image logging.
    with tracing_context(enabled=False):
        operation = RunnableLambda(lambda _: editor.create(prompt) if source_bytes is None else editor.edit(source_bytes, prompt))
        return operation.invoke(None, config={"callbacks": [], "max_concurrency": 1})
