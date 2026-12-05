# WebSage – AI-Powered Web Research Assistant

An AI-powered Chrome Extension (Manifest V3) that transforms any webpage into an interactive knowledge base using Retrieval-Augmented Generation (RAG), LangChain, HuggingFace Embeddings, FAISS / ChromaDB, and Gemini / OpenAI LLMs.

---

## Project Structure

```text
WebSage/
├── chrome-extension/
│   ├── public/icons/
│   ├── src/
│   │   ├── components/
│   │   │   ├── ChatWindow.jsx
│   │   │   ├── Message.jsx
│   │   │   ├── InputBox.jsx
│   │   │   └── Summary.jsx
│   │   ├── services/api.js
│   │   ├── popup/Popup.jsx
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── background.js
│   ├── content.js
│   ├── index.html
│   ├── manifest.json
│   ├── package.json
│   └── vite.config.js
├── backend/
│   ├── app/
│   │   ├── routes/
│   │   │   ├── chat.py
│   │   │   ├── summarize.py
│   │   │   └── webpage.py
│   │   ├── services/
│   │   │   ├── extraction.py
│   │   │   ├── document_processor.py
│   │   │   ├── embedding.py
│   │   │   └── rag_pipeline.py
│   │   ├── vectorstore/
│   │   ├── config/settings.py
│   │   └── main.py
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
├── docs/
│   ├── architecture.md
│   └── api_documentation.md
├── .gitignore
└── README.md
```

---

## Quick Start

### 1. Backend Setup

```bash
cd backend
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/Mac:
# source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
# Add your GEMINI_API_KEY (or OPENAI_API_KEY) in backend/.env

uvicorn app.main:app --reload
```

The FastAPI server starts at `http://localhost:8000` (Swagger UI at `http://localhost:8000/docs`).

### 2. Chrome Extension Setup

```bash
cd chrome-extension
npm install
npm run build
```

### 3. Load Extension in Chrome

1. Open Chrome and navigate to `chrome://extensions/`.
2. Enable **Developer mode**.
3. Click **Load unpacked** and select `chrome-extension/dist`.
4. Open any webpage and click the **WebSage** extension icon.

---

## Documentation

- [System Architecture](docs/architecture.md)
- [API Documentation](docs/api_documentation.md)

## Author

Tushar Kumar Gupta
