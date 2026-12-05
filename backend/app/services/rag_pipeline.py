from collections import defaultdict
import json
import re
from typing import Any, Optional

from langchain_core.documents import Document
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from app.config.settings import Settings, get_settings
from app.services.embedding import VectorStoreManager


PLACEHOLDER_KEYS = {"", "your_api_key", "your_gemini_api_key", "your_openai_api_key"}


def _extract_message_text(response: Any) -> str:
    """Normalize LangChain BaseMessage or string responses into plain text."""
    if isinstance(response, str):
        return response.strip()
    content = getattr(response, "content", "")
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]))
        return "\n".join(parts).strip()
    return str(content).strip()


def create_llm(settings: Settings) -> Any:
    """Create the configured Gemini or OpenAI LangChain chat model."""
    provider = settings.llm_provider.lower()
    if provider == "gemini":
        if settings.gemini_api_key.strip() in PLACEHOLDER_KEYS:
            raise ValueError(
                "GEMINI_API_KEY is not configured. Set it in backend/.env to use Gemini."
            )
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=settings.gemini_model,
            google_api_key=settings.gemini_api_key,
            temperature=0.3,
        )

    if provider == "openai":
        if settings.openai_api_key.strip() in PLACEHOLDER_KEYS:
            raise ValueError(
                "OPENAI_API_KEY is not configured. Set it in backend/.env to use OpenAI."
            )
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=settings.openai_model,
            api_key=settings.openai_api_key,
            temperature=0.3,
        )

    raise ValueError(f"Unsupported LLM_PROVIDER: {settings.llm_provider}")


def _format_context(results: list[tuple[Document, float]]) -> str:
    blocks: list[str] = []
    for idx, (doc, _score) in enumerate(results, start=1):
        title = doc.metadata.get("title", "Webpage")
        url = doc.metadata.get("url", "")
        chunk_idx = doc.metadata.get("chunk_index", 0)
        blocks.append(
            f"[Source {idx} | {title} | {url} | chunk {chunk_idx}]\n{doc.page_content}"
        )
    return "\n\n---\n\n".join(blocks)


def _build_source_attributions(results: list[tuple[Document, float]]) -> list[dict[str, Any]]:
    attributions: list[dict[str, Any]] = []
    for doc, score in results:
        snippet = doc.page_content.strip().replace("\n", " ")
        if len(snippet) > 220:
            snippet = snippet[:217].rstrip() + "..."
        attributions.append(
            {
                "title": doc.metadata.get("title", "Webpage"),
                "url": doc.metadata.get("url", ""),
                "snippet": snippet,
                "chunk_index": doc.metadata.get("chunk_index", 0),
                "score": round(float(score), 4),
            }
        )
    return attributions


def _parse_json_payload(raw_text: str) -> Optional[dict[str, Any]]:
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


class RAGPipeline:
    """Orchestrates retrieval, conversational memory, summarization, and learning tools."""

    def __init__(
        self,
        vector_store: VectorStoreManager,
        settings: Optional[Settings] = None,
        llm: Optional[Any] = None,
        max_history_turns: int = 10,
    ) -> None:
        self.vector_store = vector_store
        self.settings = settings or get_settings()
        self._llm = llm
        self.max_history_turns = max_history_turns
        self._sessions: dict[str, list[tuple[str, str]]] = defaultdict(list)

    def _get_llm(self) -> Any:
        if self._llm is None:
            self._llm = create_llm(self.settings)
        return self._llm

    def clear_session(self, session_id: str) -> None:
        """Clear conversational memory for a session."""
        self._sessions.pop(session_id, None)

    def answer_question(
        self,
        question: str,
        session_id: str = "default",
        collection_id: str = "default",
        filter_url: Optional[str] = None,
        top_k: int = 5,
    ) -> dict[str, Any]:
        """Answer a user question using retrieved webpage chunks and session history."""
        results = self.vector_store.similarity_search(
            collection_id=collection_id,
            query=question,
            k=top_k,
            filter_url=filter_url,
        )
        if not results:
            return {
                "answer": (
                    "No indexed webpage content was found for this scope. "
                    "Please index the current webpage first."
                ),
                "session_id": session_id,
                "sources": [],
            }

        context_text = _format_context(results)
        system_prompt = (
            "You are WebSage, an accurate AI web research assistant. "
            "Answer the user's question using ONLY the provided webpage context and conversation history. "
            "Cite sources inline using [Source N] when referencing specific facts. "
            "If the context does not contain the answer, state clearly what is missing rather than guessing."
        )

        messages: list[Any] = [SystemMessage(content=system_prompt)]
        for past_q, past_a in self._sessions[session_id][-self.max_history_turns :]:
            messages.append(HumanMessage(content=past_q))
            messages.append(AIMessage(content=past_a))

        messages.append(
            HumanMessage(
                content=(
                    f"Webpage Context:\n{context_text}\n\n"
                    f"Question: {question}"
                )
            )
        )

        llm = self._get_llm()
        response = llm.invoke(messages)
        answer_text = _extract_message_text(response)

        self._sessions[session_id].append((question, answer_text))
        if len(self._sessions[session_id]) > self.max_history_turns:
            self._sessions[session_id] = self._sessions[session_id][-self.max_history_turns :]

        return {
            "answer": answer_text,
            "session_id": session_id,
            "sources": _build_source_attributions(results),
        }

    def summarize(
        self,
        detail_level: str = "detailed",
        collection_id: str = "default",
        filter_url: Optional[str] = None,
    ) -> dict[str, Any]:
        """Generate a short or detailed summary, key points, and key concepts."""
        docs = self.vector_store.get_documents_for_summary(
            collection_id=collection_id,
            filter_url=filter_url,
        )
        if not docs:
            return {
                "summary": "No indexed webpage content available to summarize.",
                "key_points": [],
                "key_concepts": [],
                "sources": [],
            }

        doc_tuples = [(doc, 1.0) for doc in docs]
        context_text = _format_context(doc_tuples)
        length_instruction = (
            "Write a concise 2-3 sentence summary."
            if detail_level == "short"
            else "Write a comprehensive multi-paragraph summary covering the core arguments, evidence, and conclusions."
        )

        prompt = (
            "Analyze the provided webpage content and return valid JSON with the exact keys:\n"
            '{"summary": string, "key_points": string[], "key_concepts": string[]}\n\n'
            f"{length_instruction}\n"
            "Provide 4-7 concise bullet strings in key_points and 4-8 core topics/terms in key_concepts.\n"
            "Do not include any text outside the JSON object.\n\n"
            f"Content:\n{context_text}"
        )

        llm = self._get_llm()
        response = llm.invoke(
            [
                SystemMessage(content="You are WebSage, a precise summarization assistant."),
                HumanMessage(content=prompt),
            ]
        )
        raw_text = _extract_message_text(response)
        parsed = _parse_json_payload(raw_text)

        if parsed:
            summary_text = str(parsed.get("summary", "")).strip() or raw_text
            key_points = [str(p).strip() for p in parsed.get("key_points", []) if str(p).strip()]
            key_concepts = [str(c).strip() for c in parsed.get("key_concepts", []) if str(c).strip()]
        else:
            summary_text = raw_text
            key_points = []
            key_concepts = []

        unique_sources: dict[str, dict[str, Any]] = {}
        for attr in _build_source_attributions(doc_tuples):
            if attr["url"] not in unique_sources:
                unique_sources[attr["url"]] = attr

        return {
            "summary": summary_text,
            "key_points": key_points,
            "key_concepts": key_concepts,
            "sources": list(unique_sources.values()),
        }

    def learning_assistant(
        self,
        mode: str,
        topic: Optional[str] = None,
        count: int = 5,
        collection_id: str = "default",
        filter_url: Optional[str] = None,
    ) -> dict[str, Any]:
        """Generate MCQs, interview questions, simple explanations, or revision notes."""
        if topic and topic.strip():
            results = self.vector_store.similarity_search(
                collection_id=collection_id,
                query=topic.strip(),
                k=8,
                filter_url=filter_url,
            )
        else:
            docs = self.vector_store.get_documents_for_summary(
                collection_id=collection_id,
                filter_url=filter_url,
                max_chunks=14,
            )
            results = [(doc, 1.0) for doc in docs]

        if not results:
            return {
                "mode": mode,
                "content": "No indexed webpage content found. Please index a webpage first.",
                "sources": [],
            }

        context_text = _format_context(results)
        focus = f" Focus specifically on: {topic.strip()}." if topic and topic.strip() else ""

        mode_instructions = {
            "mcq": (
                f"Generate {count} multiple-choice questions (A, B, C, D) grounded in the webpage content. "
                "Include the correct answer and a one-sentence explanation after each question."
            ),
            "interview": (
                f"Generate {count} technical or conceptual interview questions based on the webpage content, "
                "each with a clear, high-signal model answer."
            ),
            "explain": (
                "Explain the key technical or complex concepts from the webpage in simple, beginner-friendly "
                "language using clear examples and analogies."
            ),
            "notes": (
                "Create structured markdown revision notes with headings, bullet points, definitions, "
                "and key takeaways based strictly on the webpage content."
            ),
        }
        instruction = mode_instructions.get(mode)
        if not instruction:
            raise ValueError(f"Unsupported learning assistant mode: {mode}")

        llm = self._get_llm()
        response = llm.invoke(
            [
                SystemMessage(
                    content="You are WebSage's AI Learning Assistant. Format output in clean Markdown."
                ),
                HumanMessage(
                    content=f"{instruction}{focus}\n\nWebpage Context:\n{context_text}"
                ),
            ]
        )

        return {
            "mode": mode,
            "content": _extract_message_text(response),
            "sources": _build_source_attributions(results),
        }
