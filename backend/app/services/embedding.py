from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
from typing import Any, Optional

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from app.config.settings import Settings, get_settings


def _sanitize_collection_id(collection_id: str) -> str:
    """Restrict collection_id to safe directory characters."""
    cleaned = re.sub(r"[^a-zA-Z0-9_-]", "_", (collection_id or "default").strip())
    return cleaned or "default"


def _url_id_prefix(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]


def create_embeddings(model_name: str) -> Embeddings:
    """Instantiate HuggingFace embeddings model."""
    try:
        from langchain_huggingface import HuggingFaceEmbeddings
    except ImportError:  # pragma: no cover
        from langchain_community.embeddings import HuggingFaceEmbeddings

    return HuggingFaceEmbeddings(
        model_name=model_name,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )


class VectorStoreManager:
    """Manages FAISS and ChromaDB vector stores and source metadata per collection."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        embeddings: Optional[Embeddings] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._embeddings = embeddings
        self._stores: dict[str, Any] = {}

    @property
    def embeddings(self) -> Embeddings:
        if self._embeddings is None:
            self._embeddings = create_embeddings(self.settings.embedding_model)
        return self._embeddings

    def _collection_dir(self, collection_id: str) -> Path:
        safe_id = _sanitize_collection_id(collection_id)
        path = self.settings.vectorstore_dir / safe_id
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _sources_path(self, collection_id: str) -> Path:
        return self._collection_dir(collection_id) / "sources.json"

    def _load_sources_manifest(self, collection_id: str) -> dict[str, dict[str, Any]]:
        path = self._sources_path(collection_id)
        if not path.exists():
            return {}
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _save_sources_manifest(
        self, collection_id: str, manifest: dict[str, dict[str, Any]]
    ) -> None:
        path = self._sources_path(collection_id)
        path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    def _faiss_dir(self, collection_id: str) -> Path:
        return self._collection_dir(collection_id) / "faiss_index"

    def _chroma_dir(self, collection_id: str) -> Path:
        return self._collection_dir(collection_id) / "chroma_index"

    def _load_store(self, collection_id: str) -> Optional[Any]:
        safe_id = _sanitize_collection_id(collection_id)
        if safe_id in self._stores:
            return self._stores[safe_id]

        db_type = self.settings.vector_database.lower()
        if db_type == "faiss":
            from langchain_community.vectorstores import FAISS

            faiss_path = self._faiss_dir(safe_id)
            if not (faiss_path / "index.faiss").exists():
                return None
            store = FAISS.load_local(
                str(faiss_path),
                self.embeddings,
                allow_dangerous_deserialization=True,
            )
            self._stores[safe_id] = store
            return store

        if db_type == "chroma":
            try:
                from langchain_chroma import Chroma
            except ImportError:
                from langchain_community.vectorstores import Chroma

            chroma_path = self._chroma_dir(safe_id)
            if not chroma_path.exists():
                return None
            store = Chroma(
                collection_name=f"websage_{safe_id}",
                embedding_function=self.embeddings,
                persist_directory=str(chroma_path),
            )
            self._stores[safe_id] = store
            return store

        raise ValueError(f"Unsupported vector database: {self.settings.vector_database}")

    def _persist_faiss(self, safe_id: str, store: Any) -> None:
        faiss_path = self._faiss_dir(safe_id)
        faiss_path.mkdir(parents=True, exist_ok=True)
        store.save_local(str(faiss_path))

    def add_documents(
        self,
        collection_id: str,
        documents: list[Document],
        url: str,
        title: str,
        headings: list[str],
        replace_existing: bool = True,
    ) -> int:
        """Index chunked documents for a webpage into the configured vector database."""
        if not documents:
            return 0

        safe_id = _sanitize_collection_id(collection_id)
        if replace_existing:
            self.delete_source(safe_id, url)

        prefix = _url_id_prefix(url)
        ids = [f"{prefix}_{idx}" for idx in range(len(documents))]

        db_type = self.settings.vector_database.lower()
        store = self._load_store(safe_id)

        if db_type == "faiss":
            from langchain_community.vectorstores import FAISS

            if store is None:
                store = FAISS.from_documents(documents, self.embeddings, ids=ids)
                self._stores[safe_id] = store
            else:
                store.add_documents(documents, ids=ids)
            self._persist_faiss(safe_id, store)
        elif db_type == "chroma":
            try:
                from langchain_chroma import Chroma
            except ImportError:
                from langchain_community.vectorstores import Chroma

            chroma_path = self._chroma_dir(safe_id)
            chroma_path.mkdir(parents=True, exist_ok=True)
            if store is None:
                store = Chroma.from_documents(
                    documents=documents,
                    embedding=self.embeddings,
                    ids=ids,
                    collection_name=f"websage_{safe_id}",
                    persist_directory=str(chroma_path),
                )
                self._stores[safe_id] = store
            else:
                store.add_documents(documents, ids=ids)
        else:
            raise ValueError(f"Unsupported vector database: {self.settings.vector_database}")

        manifest = self._load_sources_manifest(safe_id)
        manifest[url] = {
            "url": url,
            "title": title,
            "chunks": len(documents),
            "headings": headings[:15],
            "indexed_at": datetime.now(timezone.utc).isoformat(),
            "chunk_texts": [doc.page_content for doc in documents],
        }
        self._save_sources_manifest(safe_id, manifest)
        return len(documents)

    def list_sources(self, collection_id: str = "default") -> list[dict[str, Any]]:
        """Return metadata for all indexed webpages in a collection."""
        safe_id = _sanitize_collection_id(collection_id)
        manifest = self._load_sources_manifest(safe_id)
        sources: list[dict[str, Any]] = []
        for entry in manifest.values():
            sources.append(
                {
                    "url": entry["url"],
                    "title": entry["title"],
                    "chunks": entry["chunks"],
                    "headings": entry.get("headings", []),
                    "indexed_at": entry.get("indexed_at"),
                }
            )
        return sources

    def _clear_collection_files(self, safe_id: str) -> None:
        """Delete vector store collection data and manifest files safely (including Windows)."""
        store = self._stores.pop(safe_id, None)
        if store is not None and self.settings.vector_database.lower() == "chroma":
            try:
                store.delete_collection()
            except Exception:
                pass

        self._sources_path(safe_id).unlink(missing_ok=True)
        col_dir = self.settings.vectorstore_dir / safe_id
        if col_dir.exists():
            shutil.rmtree(col_dir, ignore_errors=True)

    def delete_source(self, collection_id: str = "default", url: Optional[str] = None) -> bool:
        """Delete a single webpage by URL or clear the entire collection."""
        safe_id = _sanitize_collection_id(collection_id)
        if url is None:
            self._clear_collection_files(safe_id)
            return True

        manifest = self._load_sources_manifest(safe_id)
        if url not in manifest:
            return False

        chunk_count = manifest[url].get("chunks", 0)
        prefix = _url_id_prefix(url)
        ids_to_delete = [f"{prefix}_{idx}" for idx in range(chunk_count)]
        manifest.pop(url, None)

        store = self._load_store(safe_id)
        if not manifest:
            if store is not None and ids_to_delete and self.settings.vector_database.lower() == "chroma":
                try:
                    store.delete(ids=ids_to_delete)
                except Exception:
                    pass
            self._clear_collection_files(safe_id)
            return True

        if store is not None and ids_to_delete:
            try:
                store.delete(ids=ids_to_delete)
            except TypeError:
                store.delete(ids_to_delete)
            if self.settings.vector_database.lower() == "faiss":
                self._persist_faiss(safe_id, store)

        self._save_sources_manifest(safe_id, manifest)
        return True

    def similarity_search(
        self,
        collection_id: str,
        query: str,
        k: int = 5,
        filter_url: Optional[str] = None,
    ) -> list[tuple[Document, float]]:
        """Retrieve relevant documents with similarity scores, optionally filtered by URL."""
        safe_id = _sanitize_collection_id(collection_id)
        store = self._load_store(safe_id)
        if store is None:
            return []

        fetch_k = k * 3 if filter_url else k
        results = store.similarity_search_with_score(query, k=fetch_k)

        if filter_url:
            results = [
                (doc, score)
                for doc, score in results
                if doc.metadata.get("url") == filter_url
            ]

        return results[:k]

    def get_documents_for_summary(
        self,
        collection_id: str = "default",
        filter_url: Optional[str] = None,
        max_chunks: int = 18,
    ) -> list[Document]:
        """Return ordered chunks from the sources manifest for summarization and study tasks."""
        safe_id = _sanitize_collection_id(collection_id)
        manifest = self._load_sources_manifest(safe_id)
        if not manifest:
            return []

        entries = (
            [manifest[filter_url]]
            if filter_url and filter_url in manifest
            else list(manifest.values())
        )
        if not entries:
            return []

        docs: list[Document] = []
        per_source_limit = max(1, max_chunks // len(entries))
        for entry in entries:
            texts = entry.get("chunk_texts", [])
            for idx, text in enumerate(texts[:per_source_limit]):
                docs.append(
                    Document(
                        page_content=text,
                        metadata={
                            "url": entry["url"],
                            "title": entry["title"],
                            "chunk_index": idx,
                        },
                    )
                )
        return docs[:max_chunks]
