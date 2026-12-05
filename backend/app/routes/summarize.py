from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.dependencies import get_rag_pipeline
from app.routes.chat import SourceAttribution
from app.services.rag_pipeline import RAGPipeline


router = APIRouter(prefix="/api/summarize", tags=["summarize"])


class SummarizeRequest(BaseModel):
    detail_level: Literal["short", "detailed"] = "detailed"
    collection_id: str = "default"
    filter_url: Optional[str] = None


class SummarizeResponse(BaseModel):
    summary: str
    key_points: list[str] = Field(default_factory=list)
    key_concepts: list[str] = Field(default_factory=list)
    sources: list[SourceAttribution] = Field(default_factory=list)


@router.post("", response_model=SummarizeResponse)
@router.post("/", response_model=SummarizeResponse, include_in_schema=False)
async def summarize_webpage(
    payload: SummarizeRequest,
    rag_pipeline: RAGPipeline = Depends(get_rag_pipeline),
) -> SummarizeResponse:
    """Generate a structured summary, key points, and concepts from indexed content."""
    try:
        result = rag_pipeline.summarize(
            detail_level=payload.detail_level,
            collection_id=payload.collection_id,
            filter_url=payload.filter_url,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Summarization failed: {exc}") from exc

    return SummarizeResponse(**result)
