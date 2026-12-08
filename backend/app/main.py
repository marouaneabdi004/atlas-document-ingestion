import os
import uuid
import hashlib
from pathlib import Path

import psycopg
from docx import Document as WordDocument
from fastapi import FastAPI, HTTPException, UploadFile, File, Form, BackgroundTasks
from pypdf import PdfReader
from io import BytesIO

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://atlas:change_me_before_use@localhost:5432/atlas"
)

app = FastAPI(title="ATLAS M4 API", version="0.2.0")


# --------------------------------------------------
# 1. HEALTH CHECK
# --------------------------------------------------

@app.get("/health")
def health():
    try:
        with psycopg.connect(DATABASE_URL) as conn:
            conn.execute("SELECT 1")
        return {"status": "ok", "database": "connected"}
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        ) from exc


# --------------------------------------------------
# 2. EXTRACTION DU TEXTE
# --------------------------------------------------

def extract_text(file_bytes: bytes, extension: str):
    """
    Retourne :
    - une liste de contenus (un contenu par page pour PDF)
    - le nombre de pages PDF, ou None pour DOCX/TXT
    """

    if extension == ".pdf":
        reader = PdfReader(BytesIO(file_bytes))

        if reader.is_encrypted:
            raise ValueError("Le PDF est protégé par un mot de passe.")

        pages = [page.extract_text() or "" for page in reader.pages]
        page_count = len(reader.pages)

    elif extension == ".docx":
        document = WordDocument(BytesIO(file_bytes))
        text = "\n".join(
            paragraph.text for paragraph in document.paragraphs
            if paragraph.text.strip()
        )
        pages = [text]
        page_count = None

    elif extension == ".txt":
        text = file_bytes.decode("utf-8-sig")
        pages = [text]
        page_count = None

    else:
        raise ValueError("Format de fichier non supporté.")

    if not any(content.strip() for content in pages):
        raise ValueError("Aucun texte exploitable trouvé dans le document.")

    return pages, page_count


# --------------------------------------------------
# 3. TRAITEMENT DU DOCUMENT EN ARRIÈRE-PLAN
# --------------------------------------------------

def process_document(
    document_id: str,
    file_bytes: bytes,
    extension: str
):
    try:
        # Le document passe à processing
        with psycopg.connect(DATABASE_URL) as conn:
            conn.execute(
                """
                UPDATE documents
                SET status = 'processing', updated_at = NOW()
                WHERE id = %s
                """,
                (document_id,)
            )

        # Extraction du contenu
        pages, page_count = extract_text(file_bytes, extension)

        # Enregistrement des contenus dans chunks
        with psycopg.connect(DATABASE_URL) as conn:
            for index, content in enumerate(pages):
                if not content.strip():
                    continue

                chunk_id = "chk_" + uuid.uuid4().hex

                page_number = index + 1 if extension == ".pdf" else None

                conn.execute(
                    """
                    INSERT INTO chunks
                    (id, document_id, content, page, chunk_index)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        chunk_id,
                        document_id,
                        content.strip(),
                        page_number,
                        index
                    )
                )

            conn.execute(
                """
                UPDATE documents
                SET status = 'indexed',
                    page_count = %s,
                    updated_at = NOW(),
                    error_message = NULL
                WHERE id = %s
                """,
                (page_count, document_id)
            )

    except Exception as exc:
        # En cas d'erreur, conserver le document et son message d'erreur
        with psycopg.connect(DATABASE_URL) as conn:
            conn.execute(
                """
                UPDATE documents
                SET status = 'failed',
                    error_message = %s,
                    updated_at = NOW()
                WHERE id = %s
                """,
                (str(exc)[:2000], document_id)
            )


# --------------------------------------------------
# 4. UPLOAD D'UN DOCUMENT
# --------------------------------------------------

@app.post("/api/documents", status_code=202)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    document_type: str | None = Form(default=None),
    supplier_id: str | None = Form(default=None)
):
    filename = Path(file.filename or "").name
    extension = Path(filename).suffix.lower()

    allowed_extensions = [".pdf", ".docx", ".txt"]

    if extension not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail="Formats acceptés : PDF, DOCX et TXT."
        )

    file_bytes = await file.read()

    if not file_bytes:
        raise HTTPException(
            status_code=400,
            detail="Le fichier est vide."
        )

    # Calcul du hash SHA-256
    content_hash = hashlib.sha256(file_bytes).hexdigest()

    # Détection des doublons
    with psycopg.connect(DATABASE_URL) as conn:
        existing = conn.execute(
            """
            SELECT id
            FROM documents
            WHERE content_hash = %s
            LIMIT 1
            """,
            (content_hash,)
        ).fetchone()

        if existing:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": "Ce document existe déjà.",
                    "document_id": existing[0]
                }
            )

        document_id = "doc_" + uuid.uuid4().hex

        mime_types = {
            ".pdf": "application/pdf",
            ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ".txt": "text/plain"
        }

        conn.execute(
            """
            INSERT INTO documents (
                id,
                filename,
                mime_type,
                document_type,
                status,
                content_hash,
                supplier_id
            )
            VALUES (%s, %s, %s, %s, 'queued', %s, %s)
            """,
            (
                document_id,
                filename,
                mime_types[extension],
                document_type,
                content_hash,
                supplier_id
            )
        )

    # L'extraction démarre après l'envoi de la réponse
    background_tasks.add_task(
        process_document,
        document_id,
        file_bytes,
        extension
    )

    return {
        "document_id": document_id,
        "filename": filename,
        "status": "queued",
        "hash": "sha256:" + content_hash,
        "message": "Document reçu et placé dans la file de traitement."
    }


# --------------------------------------------------
# 5. LISTE DES DOCUMENTS
# --------------------------------------------------

@app.get("/api/documents")
def list_documents(limit: int = 20, offset: int = 0):
    if not 1 <= limit <= 100 or offset < 0:
        raise HTTPException(
            status_code=400,
            detail="Pagination invalide."
        )

    with psycopg.connect(DATABASE_URL) as conn:
        rows = conn.execute(
            """
            SELECT id, filename, mime_type, document_type, status,
                   uploaded_at, content_hash, page_count, supplier_id
            FROM documents
            ORDER BY uploaded_at DESC
            LIMIT %s OFFSET %s
            """,
            (limit, offset)
        ).fetchall()

    keys = [
        "id", "filename", "mime_type", "document_type", "status",
        "uploaded_at", "content_hash", "page_count", "supplier_id"
    ]

    return [dict(zip(keys, row)) for row in rows]


# --------------------------------------------------
# 6. DÉTAIL D'UN DOCUMENT
# --------------------------------------------------

@app.get("/api/documents/{document_id}")
def get_document(document_id: str):
    with psycopg.connect(DATABASE_URL) as conn:
        row = conn.execute(
            """
            SELECT id, filename, mime_type, document_type, status,
                   uploaded_at, content_hash, page_count, supplier_id,
                   error_message, updated_at
            FROM documents
            WHERE id = %s
            """,
            (document_id,)
        ).fetchone()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Document introuvable."
        )

    keys = [
        "id", "filename", "mime_type", "document_type", "status",
        "uploaded_at", "content_hash", "page_count", "supplier_id",
        "error_message", "updated_at"
    ]

    return dict(zip(keys, row))