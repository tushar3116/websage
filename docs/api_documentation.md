# WebSage API Documentation

Base URL: `http://localhost:8000`

Interactive OpenAPI docs are available at `http://localhost:8000/docs`.

---

## Health Check

### `GET /health`
Returns service status and active backend configuration (provider, embedding model, vector database).

---

## Webpage & Knowledge Base Endpoints

### `POST /api/webpage/ingest`
Ingests extracted webpage content (from `content.js`) or fetches a URL server-side, splits it into chunks, generates embeddings, and indexes them in the vector store.

**Request Body:**
```json
{
  "url": "https://example.com/article",
  "title": "Example Article",
  "content": "Extracted main text...",
  "html": null,
  "headings": ["Introduction", "Architecture"],
  "collection_id": "default",
  "replace_existing": true
}
```

**Response:**
```json
{
  "status": "indexed",
  "url": "https://example.com/article",
  "title": "Example Article",
  "collection_id": "default",
  "chunks_created": 12,
  "characters_processed": 8420
}
```

### `GET /api/webpage/sources`
Lists indexed webpages in a collection (default `collection_id=default`).

### `DELETE /api/webpage/sources`
Removes a specific webpage (`?url=...&collection_id=default`) or clears an entire collection (`?collection_id=default`).

---

## Conversational RAG & Learning Assistant

### `POST /api/chat`
Answers a question against one webpage or the entire multi-document collection using similarity search and conversational history.

**Request Body:**
```json
{
  "question": "What are the main benefits described on this page?",
  "session_id": "tab-123",
  "collection_id": "default",
  "filter_url": "https://example.com/article",
  "top_k": 5
}
```

**Response:**
```json
{
  "answer": "...",
  "session_id": "tab-123",
  "sources": [
    {
      "title": "Example Article",
      "url": "https://example.com/article",
      "snippet": "...",
      "chunk_index": 2,
      "score": 0.87
    }
  ]
}
```

### `POST /api/chat/clear`
Clears conversation history for a given `session_id`.

### `POST /api/chat/learning-assistant`
Generates structured learning material from the indexed webpage(s).

**Request Body:**
```json
{
  "mode": "mcq",
  "topic": "optional focus topic",
  "count": 5,
  "collection_id": "default",
  "filter_url": "https://example.com/article"
}
```
Supported `mode` values: `mcq`, `interview`, `explain`, `notes`.

---

## Summarization

### `POST /api/summarize`
Generates a short or detailed summary, key bullet points, and core concepts.

**Request Body:**
```json
{
  "detail_level": "detailed",
  "collection_id": "default",
  "filter_url": "https://example.com/article"
}
```
Supported `detail_level` values: `short`, `detailed`.

**Response:**
```json
{
  "summary": "...",
  "key_points": ["..."],
  "key_concepts": ["..."],
  "sources": [...]
}
```
