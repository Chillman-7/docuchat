"""Offline tests: no API keys or network needed."""
from types import SimpleNamespace

import pytest
from langchain_core.language_models import FakeListChatModel

import rag


def test_txt_loads_and_chunks():
    docs = rag.load_document("a.txt", b"hello world. " * 300)
    chunks = rag.chunk_data(docs)
    assert len(chunks) > 1
    assert all(len(c.page_content) <= 1000 for c in chunks)


def test_rejects_unknown_type_and_empty():
    with pytest.raises(ValueError):
        rag.load_document("a.exe", b"x")
    with pytest.raises(ValueError):
        rag.load_document("a.txt", b"   ")


def test_rejects_huge_document():
    with pytest.raises(ValueError):
        rag.chunk_data(rag.load_document("a.txt", b"word " * 200_000))


def test_cleanup_only_removes_expired_namespaces(monkeypatch):
    monkeypatch.setattr(rag.time, "time", lambda: 1_000_000)
    removed = []
    names = {"100-old": 1, "999999-new": 1, "someone-elses": 1, "": 1}
    chat = object.__new__(rag.DocuChat)
    chat.index = SimpleNamespace(
        describe_index_stats=lambda: SimpleNamespace(namespaces=names),
        delete=lambda delete_all, namespace: removed.append(namespace))
    chat.remove_expired()
    assert removed == ["100-old"]


def test_follow_up_embeds_a_plain_string():
    seen = []
    chat = object.__new__(rag.DocuChat)
    chat.llm = FakeListChatModel(responses=["rewritten question", "the answer"])
    chat.embeddings = SimpleNamespace(embed_query=lambda q: seen.append(q) or [0.0])
    hit = SimpleNamespace(metadata={"text": "excerpt", "page": 2.0})
    chat.index = SimpleNamespace(query=lambda **kw: SimpleNamespace(matches=[hit]))
    answer, pages = chat.ask("ns", "and that?", [("human", "a"), ("ai", "b")])
    assert (answer, pages) == ("the answer", [2])
    assert seen == ["rewritten question"] and type(seen[0]) is str
