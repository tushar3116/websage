import hashlib
import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from langchain_core.embeddings import Embeddings
from langchain_core.messages import AIMessage
import pytest

from app.config.settings import Settings
from app.dependencies import (
    get_document_processor,
    get_rag_pipeline,
    get_vector_store,
)
from app.main import create_app
from app.services.document_processor import DocumentProcessor
from app.services.embedding import VectorStoreManager
from app.services.extraction import extract_from_html
from app.services.rag_pipeline import RAGPipeline


class DeterministicFakeEmbeddings(Embeddings):
    """Lightweight deterministic embeddings for offline unit/integration tests."""

    dim: int = 32

    def _embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for token in text.lower().split():
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            idx = digest[0] % self.dim
            vec[idx] += 1.0
        norm = sum(v * v for v in vec) ** 0.5 or 1.0
        return [v / norm for v in vec]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


class FakeLLM:
    """Fake LangChain chat model recording invoked messages."""

    def __init__(self) -> None:
        self.calls: list[list[Any]] = []

    def invoke(self, messages: list[Any]) -> AIMessage:
        self.calls.append(messages)
        last_msg = messages[-1].content
        if "return valid JSON" in last_msg:
            return AIMessage(
                content=json.dumps(
                    {
                        "summary": "WebSage turns webpages into a searchable RAG knowledge base.",
                        "key_points": [
                            "Extracts clean main content from webpages",
                            "Chunks text and indexes vector embeddings",
                            "Generates grounded answers with citations",
                        ],
                        "key_concepts": ["RAG", "Embeddings", "Vector Store", "FastAPI"],
                    }
                )
            )
        if "multiple-choice questions" in last_msg:
            return AIMessage(content="Q1. What does WebSage use for retrieval?\nA) Vector similarity search")
        return AIMessage(
            content=f"Answer based on retrieved webpage context ({len(messages)} messages in turn)."
        )


def test_extract_from_html_strips_boilerplate() -> None:
    html = """
    <html>
      <head><title>LangChain RAG Guide</title><style>.hidden{display:none}</style></head>
      <body>
        <nav><a href="/">Home</a></nav>
        <main>
          <h1>Introduction to RAG</h1>
          <p>Retrieval-Augmented Generation combines search with LLMs.</p>
          <script>console.log('ignore me');</script>
          <h2>Chunking</h2>
          <p>Documents are split into overlapping chunks for retrieval.</p>
        </main>
        <footer>Copyright 2026</footer>
      </body>
    </html>
    """
    extracted = extract_from_html(html=html, url="https://example.com/rag")
    assert extracted.title == "LangChain RAG Guide"
    assert extracted.headings == ["Introduction to RAG", "Chunking"]
    assert "Retrieval-Augmented Generation combines search with LLMs." in extracted.content
    assert "ignore me" not in extracted.content
    assert "Copyright 2026" not in extracted.content


def test_document_processor_splits_with_metadata() -> None:
    html = "<main><h1>Title</h1><p>" + ("Sentence about vector databases. " * 60) + "</p></main>"
    extracted = extract_from_html(html=html, url="https://example.com/vectors", title="Vectors")
    processor = DocumentProcessor(chunk_size=300, chunk_overlap=50)
    chunks = processor.process(extracted)

    assert len(chunks) >= 2
    for idx, chunk in enumerate(chunks):
        assert chunk.metadata["url"] == "https://example.com/vectors"
        assert chunk.metadata["title"] == "Vectors"
        assert chunk.metadata["chunk_index"] == idx
        assert chunk.metadata["total_chunks"] == len(chunks)


@pytest.fixture()
def test_client(tmp_path: Path):
    settings = Settings(
        vector_database="chroma",
        vectorstore_dir=tmp_path / "vectorstore",
        chunk_size=300,
        chunk_overlap=50,
    )
    processor = DocumentProcessor(chunk_size=300, chunk_overlap=50)
    vector_store = VectorStoreManager(
        settings=settings,
        embeddings=DeterministicFakeEmbeddings(),
    )
    fake_llm = FakeLLM()
    rag = RAGPipeline(vector_store=vector_store, settings=settings, llm=fake_llm)

    app = create_app()
    app.dependency_overrides[get_document_processor] = lambda: processor
    app.dependency_overrides[get_vector_store] = lambda: vector_store
    app.dependency_overrides[get_rag_pipeline] = lambda: rag

    with TestClient(app) as client:
        yield client, fake_llm


def test_end_to_end_rag_flow(test_client) -> None:
    client, fake_llm = test_client

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    # Ingest two webpages (multi-document RAG)
    r1 = client.post(
        "/api/webpage/ingest",
        json={
            "url": "https://example.com/rag",
            "title": "RAG Overview",
            "content": "Retrieval-Augmented Generation uses embeddings and vector databases to ground LLM answers.",
            "headings": ["RAG Overview"],
            "collection_id": "test-col",
        },
    )
    assert r1.status_code == 200
    assert r1.json()["chunks_created"] == 1

    r2 = client.post(
        "/api/webpage/ingest",
        json={
            "url": "https://example.com/fastapi",
            "title": "FastAPI Guide",
            "content": "FastAPI is a high-performance Python web framework built on Starlette and Pydantic.",
            "headings": ["FastAPI Guide"],
            "collection_id": "test-col",
        },
    )
    assert r2.status_code == 200

    # List sources
    sources_res = client.get("/api/webpage/sources", params={"collection_id": "test-col"})
    assert sources_res.status_code == 200
    assert len(sources_res.json()["sources"]) == 2

    # Chat scoped to one URL + conversational follow-up
    chat1 = client.post(
        "/api/chat",
        json={
            "question": "How does RAG ground answers?",
            "session_id": "s1",
            "collection_id": "test-col",
            "filter_url": "https://example.com/rag",
        },
    )
    assert chat1.status_code == 200
    assert chat1.json()["sources"][0]["url"] == "https://example.com/rag"

    chat2 = client.post(
        "/api/chat",
        json={
            "question": "What framework did the second page cover?",
            "session_id": "s1",
            "collection_id": "test-col",
        },
    )
    assert chat2.status_code == 200
    # Turn 2 includes System + previous Human + previous AI + current Human = 4 messages
    assert len(fake_llm.calls[-1]) == 4

    # Clear session resets history
    clear_res = client.post("/api/chat/clear", json={"session_id": "s1"})
    assert clear_res.status_code == 200

    # Summarize
    sum_res = client.post(
        "/api/summarize",
        json={"detail_level": "detailed", "collection_id": "test-col"},
    )
    assert sum_res.status_code == 200
    assert "RAG" in sum_res.json()["key_concepts"]

    # Learning assistant
    learn_res = client.post(
        "/api/chat/learning-assistant",
        json={"mode": "mcq", "count": 3, "collection_id": "test-col"},
    )
    assert learn_res.status_code == 200
    assert "Q1." in learn_res.json()["content"]

    # Delete single source
    del_one = client.delete(
        "/api/webpage/sources",
        params={"collection_id": "test-col", "url": "https://example.com/rag"},
    )
    assert del_one.status_code == 200
    assert del_one.json()["deleted"] is True

    remaining = client.get("/api/webpage/sources", params={"collection_id": "test-col"})
    assert len(remaining.json()["sources"]) == 1
    assert remaining.json()["sources"][0]["url"] == "https://example.com/fastapi"

    # Clear collection
    del_all = client.delete("/api/webpage/sources", params={"collection_id": "test-col"})
    assert del_all.status_code == 200
    assert client.get("/api/webpage/sources", params={"collection_id": "test-col"}).json()["sources"] == []
