# AI Knowledge Assistant (RAG-based)

Upload PDFs, ask questions in natural language, and get answers **grounded in
your documents** with source citations — instead of a generic LLM guess.

```
PDF → text extraction → chunking → embeddings → FAISS vector search → LLM → cited answer
```

## Architecture

```
ai-knowledge-assistant/
├── backend/                     FastAPI service (Python)
│   ├── app/
│   │   ├── main.py              App entrypoint, CORS, router registration
│   │   ├── config.py            Settings (env-driven)
│   │   ├── database.py          SQLAlchemy engine/session (SQLite or Postgres)
│   │   ├── models.py            User, Document, Chunk, Conversation, Message
│   │   ├── schemas.py           Pydantic request/response models
│   │   ├── deps.py              JWT auth dependency + access-control helper
│   │   ├── routers/
│   │   │   ├── auth.py          /api/auth/register, /login, /me
│   │   │   ├── documents.py     /api/documents (upload, list, share, delete)
│   │   │   └── chat.py          /api/chat/ask, conversation history
│   │   ├── services/
│   │   │   ├── pdf_processor.py PDF → per-page text (pypdf)
│   │   │   ├── chunking.py      Sliding-window chunker with overlap
│   │   │   ├── embeddings.py    Sentence-Transformers wrapper
│   │   │   ├── vector_store.py  FAISS index build/search/persist per document
│   │   │   ├── llm.py           LLM call + graceful extractive fallback
│   │   │   └── rag.py           Orchestrates ingestion + retrieval + generation
│   │   └── utils/security.py    bcrypt hashing + JWT create/verify
│   └── requirements.txt
│
└── frontend/                    React (Vite) SPA
    └── src/
        ├── api/client.js        Axios instance with JWT interceptor
        ├── context/AuthContext.jsx
        ├── pages/
        │   ├── Login.jsx / Register.jsx
        │   ├── Documents.jsx    Upload + manage documents, live status polling
        │   └── Chat.jsx         Ask questions, scoped to selected docs, shows citations
        └── components/Navbar.jsx
```

**Why this stack maps to the brief:** FastAPI + Python implements the actual
RAG pipeline (extraction, chunking, embeddings, vector search, LLM
orchestration). SQLAlchemy models give you the relational schema
(users/documents/chunks/conversations) backed by SQLite for local dev or
Postgres/MySQL in production (just change `DATABASE_URL`). JWT auth and
document-level access control (`owner_id` + `is_shared` flag, enforced in
`deps.py`/`chat.py`) secure everything. React/Vite is the client.

> If you specifically need a **separate Node.js/Express API gateway** in
> front of FastAPI (e.g. to match the exact tech list), the FastAPI service
> already exposes a clean REST API — you can drop a thin Express layer in
> front of it that forwards `/api/*` and adds nothing but routing. Ask and
> I'll scaffold that too.

## How the RAG pipeline works

1. **Upload** — `POST /api/documents/upload` saves the PDF and kicks off
   ingestion as a background task so the request returns instantly.
2. **Ingestion** (`services/rag.py::ingest_document`)
   - Extract text per page (`pdf_processor.py`)
   - Split into overlapping word-window chunks (`chunking.py`)
   - Embed each chunk with `sentence-transformers/all-MiniLM-L6-v2`
     (`embeddings.py`)
   - Build a FAISS `IndexFlatIP` (cosine similarity via normalized vectors)
     and persist it to disk, one index file per document (`vector_store.py`)
   - Chunk text/page numbers are stored in the `chunks` SQL table so FAISS
     hits (vector row indices) can be mapped back to readable text + source
     page.
3. **Ask** — `POST /api/chat/ask`
   - Embeds the question
   - Searches the FAISS index(es) of every document the user is allowed to
     query (owned or shared), merges + globally reranks the top-k hits
   - Sends the retrieved chunks + question to the LLM with a strict
     "answer only from context" system prompt
   - Returns the answer **and** a `sources` array (filename, page, snippet,
     similarity score) for traceability
   - Persists both turns to `conversations`/`messages` for history
4. **Fallback** — if no LLM key is configured or the LLM call fails, the
   API doesn't 500 — it returns the most relevant retrieved excerpt directly
   (`fallback_used: true` in the response) so the app degrades gracefully.

## Setup

### 1. Backend

```bash
cd backend
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# edit .env: set OPENAI_API_KEY (or point OPENAI_BASE_URL at any OpenAI-compatible
# provider), and DATABASE_URL if you want Postgres instead of the SQLite default.
uvicorn app.main:app --reload --port 8000
```

The API is now at `http://localhost:8000`, docs at `http://localhost:8000/docs`.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. The Vite dev server proxies `/api` to
`http://localhost:8000` (see `vite.config.js`).

### 3. Try it

1. Register an account → you get a JWT stored in `localStorage`.
2. Go to **Documents**, upload a PDF (e.g. a placement brochure). Status
   flips `processing → ready` automatically once embedding finishes.
3. Go to **Chat**, optionally select which document(s) to scope the question
   to, and ask something like *"What are the eligibility criteria for this
   company?"*. The answer streams back with numbered source citations
   linking to the exact page/snippet used.

## Switching to Postgres/MySQL

Just set `DATABASE_URL` in `.env`, e.g.:
```
DATABASE_URL=postgresql://user:password@localhost:5432/ai_knowledge_assistant
```
SQLAlchemy + `Base.metadata.create_all()` will create the tables on startup.
For real migrations as the schema evolves, add Alembic.

## Key resume-relevant details already implemented

- ✅ PDF upload + text extraction + chunking + embeddings + FAISS semantic search
- ✅ Full RAG pipeline with source citations
- ✅ Conversation history (per-user, persisted, replayable)
- ✅ JWT authentication (register/login/me)
- ✅ Document-level access control (owner-only by default, explicit sharing flag)
- ✅ Response fallback/error handling (extractive fallback if LLM unavailable,
  structured error responses, background-task ingestion failure states)
- ✅ Relational schema (SQLAlchemy models: users, documents, chunks,
  conversations, messages) — works with SQLite, Postgres, or MySQL
