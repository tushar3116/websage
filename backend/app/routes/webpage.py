from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.dependencies import get_document_processor, get_vector_store
from app.services.document_processor import DocumentProcessor
from app.services.embedding import VectorStoreManager
from app.services.extraction import (
    fetch_and_extract_url,
    normalize_extracted_content,
)


router = APIRouter(prefix="/api/webpage", tags=["webpage"])


class WebpageIngestRequest(BaseModel):
    url: str = Field(..., min_length=1)
    title: Optional[str] = None
    content: Optional[str] = None
    html: Optional[str] = None
    headings: list[str] = Field(default_factory=list)
    collection_id: str = "default"
    replace_existing: bool = True
    fetch_if_empty: bool = True


class WebpageIngestResponse(BaseModel):
    status: str
    url: str
    title: str
    collection_id: str
    chunks_created: int
    characters_processed: int


class SourceItem(BaseModel):
    url: str
    title: str
    chunks: int
    headings: list[str] = Field(default_factory=list)
    indexed_at: Optional[str] = None


class SourcesListResponse(BaseModel):
    collection_id: str
    sources: list[SourceItem]


@router.post("/ingest", response_model=WebpageIngestResponse)
async def ingest_webpage(
    payload: WebpageIngestRequest,
    processor: DocumentProcessor = Depends(get_document_processor),
    vector_store: VectorStoreManager = Depends(get_vector_store),
) -> WebpageIngestResponse:
    """Extract, clean, chunk, embed, and store a webpage into the vector database."""
    if not (payload.content and payload.content.strip()) and not (
        payload.html and payload.html.strip()
    ):
        if not payload.fetch_if_empty:
            raise HTTPException(
                status_code=400,
                detail="Either webpage content, html, or fetch_if_empty=true must be provided.",
            )
        try:
            extracted = await fetch_and_extract_url(payload.url)
            if payload.title:
                extracted.title = payload.title.strip()
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Failed to fetch webpage URL: {exc}",
            ) from exc
    else:
        extracted = normalize_extracted_content(
            url=payload.url,
            title=payload.title,
            content=payload.content,
            html=payload.html,
            headings=payload.headings,
        )

    if not extracted.content.strip():
        raise HTTPException(
            status_code=422,
            detail="No readable textual content could be extracted from this webpage.",
        )

    chunks = processor.process(extracted)
    if not chunks:
        raise HTTPException(
            status_code=422,
            detail="Webpage content produced zero document chunks.",
        )

    try:
        chunks_created = vector_store.add_documents(
            collection_id=payload.collection_id,
            documents=chunks,
            url=extracted.url,
            title=extracted.title,
            headings=extracted.headings,
            replace_existing=payload.replace_existing,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to index webpage embeddings: {exc}",
        ) from exc

    return WebpageIngestResponse(
        status="indexed",
        url=extracted.url,
        title=extracted.title,
        collection_id=payload.collection_id,
        chunks_created=chunks_created,
        characters_processed=len(extracted.content),
    )


@router.get("/sources", response_model=SourcesListResponse)
async def list_sources(
    collection_id: str = Query(default="default"),
    vector_store: VectorStoreManager = Depends(get_vector_store),
) -> SourcesListResponse:
    """List all indexed webpages inside a collection."""
    items = vector_store.list_sources(collection_id=collection_id)
    return SourcesListResponse(
        collection_id=collection_id,
        sources=[SourceItem(**item) for item in items],
    )


@router.delete("/sources")
async def delete_sources(
    collection_id: str = Query(default="default"),
    url: Optional[str] = Query(default=None),
    vector_store: VectorStoreManager = Depends(get_vector_store),
) -> dict[str, object]:
    """Delete a specific webpage or clear an entire collection."""
    deleted = vector_store.delete_source(collection_id=collection_id, url=url)
    return {
        "deleted": deleted,
        "collection_id": collection_id,
        "url": url,
    }
