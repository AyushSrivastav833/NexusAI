# NexusAI — Enterprise Knowledge Assistant

A production-oriented starter application for organization-scoped document Q&A using RAG.

## Included
- React + Vite + Tailwind frontend
- FastAPI backend
- PostgreSQL metadata, users, conversations and messages
- Qdrant vector search
- Gemini answer generation (optional; falls back to a clear setup message)
- PDF, DOCX and TXT ingestion
- Chunking, embeddings, citations and organization-scoped retrieval
- JWT authentication and basic roles
- Docker Compose for PostgreSQL and Qdrant
- Evaluation starter script and API tests

## Requirements
- Python 3.11+
- Node.js 20+
- Docker Desktop
- Gemini API key (optional for local setup; required for generated answers)

## Quick start

### 1. Environment
Copy `.env.example` to `.env` and set `SECRET_KEY` and optionally `GEMINI_API_KEY`.

### 2. Start infrastructure
```bash
docker compose up -d
```

### 3. Backend
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
API docs: http://localhost:8000/docs

### 4. Frontend
In another terminal:
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173.

## First use
1. Register an account. The first registered account in an organization is an admin.
2. Upload a PDF, DOCX or TXT file in Knowledge Base.
3. Wait for ingestion to complete.
4. Ask a question in Chat. Answers include source filenames and page numbers where available.

## Notes and limitations
- This is a complete runnable MVP foundation, not a certified enterprise deployment.
- For production, add managed secrets, malware scanning, object storage, refresh-token rotation, SSO, audit retention policies, rate limiting, background workers, backups, observability and security review.
- The initial implementation uses local filesystem uploads and synchronous ingestion to keep setup simple.
- Embeddings use `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions). Qdrant collection is created automatically.
- Set `GEMINI_API_KEY` to enable Gemini responses. Without it, the API returns retrieved passages with a setup notice.
- All vector searches are filtered by the authenticated user's organization ID.

## Main API
- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `GET /api/v1/documents`
- `POST /api/v1/documents/upload`
- `DELETE /api/v1/documents/{document_id}`
- `POST /api/v1/chat`
- `GET /api/v1/chat/history`
- `GET /health`

## Evaluation
Run:
```bash
cd backend
python -m pytest
```
