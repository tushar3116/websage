from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.dependencies import get_rag_pipeline
from app.services.rag_pipeline import RAGPipeline


router = APIRouter(prefix="/api/chat", tags=["chat"])


class SourceAttribution(BaseModel):
    title: str
    url: str
    snippet: str
    chunk_index: int = 0
    score: float = 0.0


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1)
    session_id: str = "default"
    collection_id: str = "default"
    filter_url: Optional[str] = None
    top_k: int = Field(default=5, ge=1, le=20)


class ChatResponse(BaseModel):
    answer: str
    session_id: str
    sources: list[SourceAttribution] = Field(default_factory=list)


class ClearSessionRequest(BaseModel):
    session_id: str = "default"


class LearningAssistantRequest(BaseModel):
    mode: Literal["mcq", "interview", "explain", "notes"]
    topic: Optional[str] = None
    count: int = Field(default=5, ge=1, le=15)
    collection_id: str = "default"
    filter_url: Optional[str] = None


class LearningAssistantResponse(BaseModel):
    mode: str
    content: str
    sources: list[SourceAttribution] = Field(default_factory=list)


@router.post("", response_model=ChatResponse)
@router.post("/", response_model=ChatResponse, include_in_schema=False)
async def chat_with_webpage(
    payload: ChatRequest,
    rag_pipeline: RAGPipeline = Depends(get_rag_pipeline),
) -> ChatResponse:
    """Answer a question using RAG over indexed webpage content."""
    try:
        result = rag_pipeline.answer_question(
            question=payload.question,
            session_id=payload.session_id,
            collection_id=payload.collection_id,
            filter_url=payload.filter_url,
            top_k=payload.top_k,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"RAG chat failed: {exc}") from exc

    return ChatResponse(**result)


@router.post("/clear")
async def clear_chat_session(
    payload: ClearSessionRequest,
    rag_pipeline: RAGPipeline = Depends(get_rag_pipeline),
) -> dict[str, str]:
    """Clear conversation history for a session."""
    rag_pipeline.clear_session(payload.session_id)
    return {"status": "cleared", "session_id": payload.session_id}


@router.post("/learning-assistant", response_model=LearningAssistantResponse)
async def run_learning_assistant(
    payload: LearningAssistantRequest,
    rag_pipeline: RAGPipeline = Depends(get_rag_pipeline),
) -> LearningAssistantResponse:
    """Generate MCQs, interview questions, explanations, or revision notes."""
    try:
        result = rag_pipeline.learning_assistant(
            mode=payload.mode,
            topic=payload.topic,
            count=payload.count,
            collection_id=payload.collection_id,
            filter_url=payload.filter_url,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail=f"Learning assistant failed: {exc}"
        ) from exc

    return LearningAssistantResponse(**result)
