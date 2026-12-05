# WebSage System Architecture

## Overview

WebSage combines a **Chrome Extension (Manifest V3)** frontend with a **FastAPI + LangChain** backend to convert any webpage (or set of webpages) into a queryable Retrieval-Augmented Generation (RAG) knowledge base.

## Data Flow

```text
Active Browser Tab
  └─ content.js (DOM extraction: title, URL, headings, cleaned main text)
       └─ Popup / App (React) -> REST API (src/services/api.js)
            └─ FastAPI Backend (/api/webpage/ingest)
                 ├─ extraction.py (HTML/URL cleaning via BeautifulSoup / WebBaseLoader)
                 ├─ document_processor.py (normalization + RecursiveCharacterTextSplitter)
                 ├─ embedding.py (HuggingFace Embeddings -> FAISS or ChromaDB)
                 └─ rag_pipeline.py (Retrieval + LLM prompt + source attribution)
```

## Components

### 1. Chrome Extension (`chrome-extension/`)
- **`manifest.json`**: Manifest V3 configuration requesting `activeTab`, `scripting`, `storage`, and `tabs` permissions.
- **`content.js`**: Extracts the active page's title, URL, meta description, headings (`h1`–`h4`), and main textual content while stripping scripts, styles, ads, and navigation boilerplate.
- **`background.js`**: Service worker managing tab extraction relays and extension state.
- **`src/App.jsx` & `src/popup/Popup.jsx`**: React UI featuring four modes:
  - **Chat**: Conversational RAG Q&A with session memory and expandable source citations.
  - **Summary**: Short summary, detailed summary, key takeaways, and core concepts.
  - **Learn**: AI Learning Assistant generating MCQs, interview questions, simple explanations, and revision notes.
  - **Sources**: Multi-document knowledge base manager allowing users to index multiple pages, scope queries to the current page or all indexed pages, and clear sources.

### 2. FastAPI Backend (`backend/app/`)
- **`config/settings.py`**: Centralized environment configuration (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `LLM_PROVIDER`, `EMBEDDING_MODEL`, `VECTOR_DATABASE`, `CHUNK_SIZE`, `CHUNK_OVERLAP`).
- **`services/extraction.py`**: Cleans raw HTML or extracted text, and supports server-side URL fetching via `WebBaseLoader` / `httpx` + `BeautifulSoup`.
- **`services/document_processor.py`**: Converts extracted webpage payloads into LangChain `Document` objects and splits them with `RecursiveCharacterTextSplitter`, attaching `url`, `title`, `headings`, and `chunk_index` metadata.
- **`services/embedding.py`**: Manages HuggingFace embeddings and vector storage (`FAISS` or `ChromaDB`) persisted under `app/vectorstore/`, keyed by `namespace` (page-level or shared multi-document knowledge base).
- **`services/rag_pipeline.py`**: Executes similarity search, builds context-aware prompts with conversation history, invokes Gemini or OpenAI LLMs, and returns answers with deduplicated source attributions.
