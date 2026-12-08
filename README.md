# ATLAS — Document Ingestion & Hybrid Vector/Graph Storage API

FastAPI microservice and hybrid database architecture (**PostgreSQL + pgvector + Neo4j**) for document ingestion, SHA-256 deduplication, asynchronous text extraction, and chunk storage.

## Architecture & Tech Stack

- **API Framework:** FastAPI + Uvicorn (Python 3.11+)
- **Relational & Vector Store:** PostgreSQL 16 with `pgvector` (`VECTOR(1024)`) and French full-text search (`GIN` index)
- **Knowledge Graph:** Neo4j 5 Community
- **Document Parsing:** `pypdf` (PDF), `python-docx` (DOCX), UTF-8 text files
- **Infrastructure:** Docker Compose

## Implemented Pipeline (`backend/app/main.py`)

1. **`GET /health`** — Verifies PostgreSQL connectivity (`SELECT 1`).
2. **`POST /api/documents` (`202 Accepted`)** — Validates file format (`.pdf`, `.docx`, `.txt`), computes **SHA-256** content hash for duplicate detection (`409 Conflict` if already indexed), registers document status (`queued`), and schedules asynchronous extraction via `BackgroundTasks`.
3. **Background Processing (`process_document`)** — Updates status to `processing`, extracts per-page text, writes normalized chunks to `chunks`, and marks the document `indexed` (or `failed` with error details).
4. **`GET /api/documents` & `GET /api/documents/{document_id}`** — Paginated listing and status/metadata lookup.

## Database Schema (`sql/001_init_schema.sql`)

- `documents` — Document metadata, MIME type, SHA-256 hash, status lifecycle (`queued`, `processing`, `indexed`, `failed`).
- `chunks` — Extracted text segments, page numbers, `VECTOR(1024)` embeddings, and French FTS index.
- `entities`, `relationships`, `citations`, `claims`, `claim_citations` — Provenance and traceability tables supporting the Neo4j graph.

## Quick Start

```powershell
# 1. Configure environment variables
Copy-Item .env.example .env

# 2. Start PostgreSQL (pgvector) & Neo4j
docker compose up -d

# 3. Run the FastAPI service
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:DATABASE_URL="postgresql://atlas:YOUR_PASSWORD@localhost:5432/atlas"
uvicorn app.main:app --reload
```

Interactive API documentation is available at `http://127.0.0.1:8000/docs`.
