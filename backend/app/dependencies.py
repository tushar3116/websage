from functools import lru_cache

from app.config.settings import get_settings
from app.services.document_processor import DocumentProcessor
from app.services.embedding import VectorStoreManager
from app.services.rag_pipeline import RAGPipeline


@lru_cache
def get_document_processor() -> DocumentProcessor:
    settings = get_settings()
    return DocumentProcessor(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )


@lru_cache
def get_vector_store() -> VectorStoreManager:
    settings = get_settings()
    return VectorStoreManager(settings=settings)


@lru_cache
def get_rag_pipeline() -> RAGPipeline:
    settings = get_settings()
    return RAGPipeline(
        vector_store=get_vector_store(),
        settings=settings,
    )
