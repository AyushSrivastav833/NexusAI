# NexusAI — Enterprise Knowledge Intelligence Platform

NexusAI is an AI-powered knowledge assistant that allows users to upload documents and ask natural-language questions. It uses Retrieval-Augmented Generation (RAG) with hybrid search to retrieve relevant information and generate context-grounded answers with source citations.

## Key Features

- **Document ingestion:** Upload PDF, DOCX and TXT files.
- **Text extraction and chunking:** Extract document text and split it into manageable chunks.
- **Dense retrieval:** Semantic embeddings using Sentence Transformers (`all-MiniLM-L6-v2`).
- **Sparse retrieval:** BM25-based sparse vectors using FastEmbed.
- **Hybrid search:** Combines dense and sparse retrieval using Reciprocal Rank Fusion (RRF).
- **Vector database:** Stores and retrieves document chunks using Qdrant.
- **AI answer generation:** Uses Google's Gemini API to generate answers from retrieved context.
- **Source citations:** Displays source document names and page numbers.
- **Authentication:** JWT-based authentication.
- **Organization-scoped retrieval:** Filters document retrieval by organization ID.

## Architecture

```text
                 User
                  |
                  v
          React + Vite Frontend
                  |
                  v
             FastAPI Backend
                  |
          Document Upload / Chat
                  |
          +-------+--------+
          |                |
          v                v
     Document          User Query
     Processing            |
          |                |
          v                v
    Text Extraction    Query Embeddings
          |             /        \
          v            v          v
      Chunking       Dense       Sparse
          |          Search      BM25
          v            \          /
    Dense + Sparse      \        /
      Embeddings          v
          |          Qdrant Hybrid
          v             Search
        Qdrant             |
          |                v
          +----------> RRF Ranking
                           |
                           v
                    Retrieved Context
                           |
                           v
                     Gemini API
                           |
                           v
                  Answer + Citations
```

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React.js, Vite, Tailwind CSS |
| Backend | Python, FastAPI |
| Relational Database | PostgreSQL |
| Vector Database | Qdrant |
| Dense Embeddings | Sentence Transformers |
| Sparse Embeddings | FastEmbed, BM25 |
| Retrieval | Hybrid Search, Reciprocal Rank Fusion |
| LLM | Google Gemini |
| Authentication | JWT |
| Infrastructure | Docker Compose |

## Project Structure

```text
NexusAI/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── db/
│   │   ├── services/
│   │   │   ├── rag.py
│   │   │   ├── vector_store.py
│   │   │   └── llm.py
│   │   ├── main.py
│   │   └── schemas.py
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── src/
│   ├── package.json
│   └── vite.config.js
├── .env.example
├── .gitignore
├── docker-compose.yml
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.12
- Node.js 20+
- Docker Desktop
- Google Gemini API key

### 1. Clone the Repository

```bash
git clone https://github.com/AyushSrivastav833/NexusAI.git
cd NexusAI
```

### 2. Configure Environment Variables

Create your local environment file from the example.

**Windows PowerShell:**

```powershell
Copy-Item .env.example .env
```

Add your Gemini API key to `.env`:

```env
GEMINI_API_KEY=your_gemini_api_key
QDRANT_COLLECTION=nexus_chunks_hybrid
```

Also replace the development secret with a strong random secret.

Never commit your `.env` file or expose API keys.

### 3. Start PostgreSQL and Qdrant

```bash
docker compose up -d
```

### 4. Set Up the Backend

```bash
cd backend
py -3.12 -m venv .venv
```

Activate the environment on Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Start FastAPI:

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Backend API documentation:

http://127.0.0.1:8000/docs

### 5. Set Up the Frontend

Open another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open:

http://localhost:5173

## How Hybrid Retrieval Works

NexusAI uses two retrieval approaches:

**1. Dense Retrieval**

Sentence Transformers converts document chunks and user queries into semantic embeddings. This helps retrieve information based on meaning, even when the wording differs.

**2. Sparse Retrieval (BM25)**

FastEmbed generates sparse BM25 representations. This helps match exact keywords, technical terms, identifiers and API names.

**3. Reciprocal Rank Fusion**

Qdrant combines the rankings from dense and sparse retrieval using Reciprocal Rank Fusion (RRF), producing a unified ranked result set.

**4. Context-Grounded Generation**

The retrieved document chunks are passed to Gemini, which generates an answer using the available context and provides source references.

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/auth/register` | Register a user |
| POST | `/api/v1/auth/login` | Authenticate a user |
| GET | `/api/v1/documents` | List documents |
| POST | `/api/v1/documents/upload` | Upload a document |
| DELETE | `/api/v1/documents/{document_id}` | Delete a document |
| POST | `/api/v1/chat` | Ask questions |
| GET | `/api/v1/chat/history` | Retrieve chat history |
| GET | `/health` | Health check |

## Current Limitations and Future Improvements

The current version is a functional MVP, not a production-certified enterprise platform.

Potential future improvements:

- Cross-encoder reranking
- LangGraph-based agentic workflows
- RAG evaluation using RAGAS
- Background document-processing workers
- Advanced access control and multi-tenant administration
- Hybrid retrieval optimization
- Production deployment, monitoring and observability

## Testing

Run backend tests:

```bash
cd backend
python -m pytest
```

## Author

**Ayush Srivastav**

B.Tech  
NIT Jamshedpur

GitHub: https://github.com/AyushSrivastav833

---

If you find this project interesting, consider giving the repository a star.