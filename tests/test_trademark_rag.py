from types import SimpleNamespace

from iconevolver.providers.pinecone_trademark import TrademarkIndex
from iconevolver.services.trademark_corpus import SOURCE_URLS, chunk_page
from iconevolver.services.trademark_advisor import answer_question
from iconevolver.clients.windows.trademark_format import answer_lines, format_passage


def test_chunking_preserves_source_and_ignores_navigation():
    html = "<nav>ignore me</nav><main><h1>Trademark basics</h1><p>" + "guidance " * 600 + "</p><script>ignore me</script></main>"
    chunks = chunk_page(SOURCE_URLS[0], html, retrieved_at="test")
    assert len(chunks) == 3
    assert all(c["source_url"] == SOURCE_URLS[0] and "ignore me" not in c["chunk_text"] for c in chunks)
    assert len({c["_id"] for c in chunks}) == 3


def test_index_query_uses_integrated_embeddings():
    calls = []

    def transport(host, path, key, payload=None):
        calls.append((host, path, payload))
        if payload is None:
            return {"status": {"ready": True}, "host": "test.svc.pinecone.io"}
        return {"matches": []}

    assert TrademarkIndex("test-key", transport).retrieve("filing") == []
    assert calls[-1][2]["score_by"] == [{"type": "embed", "fields": ["chunk_text"], "query": "filing"}]


def test_index_check_and_ingestion():
    def transport(host, path, key, payload=None):
        if path == "/indexes":
            return {"indexes": []}
        if payload is None:
            return {"status": {"ready": True}, "host": "test.svc.pinecone.io"}
        assert path.endswith("/documents/upsert")
        return {"upserted_count": len(payload["documents"])}

    index = TrademarkIndex("test-key", transport)
    assert index.check() is None
    assert index.upsert([{"_id": str(n), "chunk_text": "Synthetic text"} for n in range(51)]) == 51


def test_answer_requires_valid_source_citations():
    index = SimpleNamespace(retrieve=lambda _: [{"source_url": SOURCE_URLS[0], "chunk_text": "Synthetic test passage."}])
    chat = SimpleNamespace(invoke=lambda messages: SimpleNamespace(content="Guidance [1]"))
    answer, sources = answer_question("How do I file?", index, chat)
    assert answer == "Guidance [1]" and len(sources) == 1
    chat.invoke = lambda messages: SimpleNamespace(content="Unsupported [9]")
    assert "lacked valid source citations" in answer_question("How do I file?", index, chat)[0]


def test_google_text_blocks_and_grouped_citations():
    index = SimpleNamespace(retrieve=lambda _: [{"source_url": url, "chunk_text": "Synthetic test passage."} for url in SOURCE_URLS[:2]])
    chat = SimpleNamespace(invoke=lambda messages: SimpleNamespace(content=[
        {"type": "thinking", "thinking": "private intermediate text"},
        {"type": "text", "text": "Guidance [1, 2]", "extras": {"signature": "opaque"}},
    ]))
    answer, sources = answer_question("How do I file?", index, chat)
    assert answer == "Guidance [1, 2]" and len(sources) == 2


def test_passage_formatting_restores_steps_and_keeps_citations():
    source = "Introduction [3]. Step 1 Anchor Step 1: Select the mark [2]. Step 2: Gather evidence [1, 2]."
    assert format_passage(source) == [
        "Introduction [3].", "• Step 1: Select the mark [2].", "• Step 2: Gather evidence [1, 2]."
    ]
    assert format_passage("Use the U.S. trademark system. Refer to section 2.89 [4].") == [
        "Use the U.S. trademark system. Refer to section 2.89 [4]."
    ]


def test_answer_formatting_preserves_numbered_references():
    assert list(answer_lines("## Filing steps\n* **Choose a mark** [3].\n- Search records [1, 2].")) == [
        ("Filing steps", "heading"), ("• **Choose a mark** [3].", "bullet"), ("• Search records [1, 2].", "bullet")
    ]
