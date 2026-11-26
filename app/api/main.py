"""FastAPI application — document ingestion and query endpoints."""
from __future__ import annotations

import shutil
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import get_db, init_db
from app.core.logging import configure_logging, get_logger
from app.core.models import (
    DocumentCategory,
    DocumentInfo,
    DocumentRecord,
    DocumentStatus,
    DocumentUploadResponse,
    InvoiceExtraction,
    QueryRecord,
    QueryRequest,
    QueryResponse,
)
from app.guardrails.checks import GuardrailViolation
from app.ingestion.chunker import chunk_pages
from app.ingestion.extractor import extract_invoice
from app.ingestion.parser import parse_document
from app.ingestion.vector_store import delete_document, ensure_collection, ingest_chunks
from app.rag.pipeline import run_rag_query

configure_logging()
logger = get_logger(__name__)

app = FastAPI(
    title="Doc Intelligence Local",
    description="AI Document Intelligence & Knowledge Assistant",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

settings = get_settings()


@app.on_event("startup")
async def startup() -> None:
    await init_db()
    ensure_collection()
    logger.info("app.started")


# ── Documents ─────────────────────────────────────────────────────────────────

@app.post("/documents/upload", response_model=DocumentUploadResponse, tags=["Documents"])
async def upload_document(
    file: UploadFile = File(...),
    category: DocumentCategory = Form(DocumentCategory.OTHER),
    db: AsyncSession = Depends(get_db),
) -> DocumentUploadResponse:
    """Upload a document (PDF, DOCX, TXT, image) and trigger ingestion."""

    if file.size and file.size > settings.max_upload_bytes:
        raise HTTPException(413, f"File exceeds {settings.max_upload_mb} MB limit")

    allowed = {".pdf", ".docx", ".doc", ".txt", ".png", ".jpg", ".jpeg", ".tiff"}
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in allowed:
        raise HTTPException(415, f"File type {suffix!r} not supported")

    doc_id = str(uuid.uuid4())
    dest = settings.upload_dir / f"{doc_id}{suffix}"
    with dest.open("wb") as fh:
        shutil.copyfileobj(file.file, fh)

    record = DocumentRecord(
        id=doc_id,
        filename=dest.name,
        original_filename=file.filename or dest.name,
        category=category,
        status=DocumentStatus.PROCESSING,
    )
    db.add(record)
    await db.commit()

    # --- Synchronous processing (small files; for production use a task queue)
    try:
        parsed = parse_document(dest)
        if parsed.error:
            raise RuntimeError(parsed.error)

        chunks = chunk_pages(parsed.pages, doc_id, file.filename or dest.name)
        chunk_count = ingest_chunks(chunks)

        record.status = DocumentStatus.READY
        record.page_count = parsed.total_pages
        record.chunk_count = chunk_count
        record.ocr_used = parsed.ocr_used
        record.processed_at = datetime.utcnow()
    except Exception as exc:
        logger.exception("upload.processing_error", doc_id=doc_id, error=str(exc))
        record.status = DocumentStatus.FAILED
        record.error_message = str(exc)

    await db.commit()

    return DocumentUploadResponse(
        id=doc_id,
        filename=file.filename or dest.name,
        status=record.status,
        message="Document processed successfully" if record.status == DocumentStatus.READY else f"Error: {record.error_message}",
    )


@app.get("/documents", response_model=list[DocumentInfo], tags=["Documents"])
async def list_documents(db: AsyncSession = Depends(get_db)) -> list[DocumentInfo]:
    """List all uploaded documents."""
    result = await db.execute(select(DocumentRecord).order_by(DocumentRecord.uploaded_at.desc()))
    return [DocumentInfo.model_validate(r) for r in result.scalars().all()]


@app.delete("/documents/{doc_id}", tags=["Documents"])
async def delete_document_endpoint(doc_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    """Delete a document and its vectors from Qdrant."""
    result = await db.execute(select(DocumentRecord).where(DocumentRecord.id == doc_id))
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(404, "Document not found")

    delete_document(doc_id)

    dest = settings.upload_dir / record.filename
    if dest.exists():
        dest.unlink()

    await db.delete(record)
    await db.commit()
    return {"message": "Document deleted", "id": doc_id}


# ── Invoice extraction ────────────────────────────────────────────────────────

@app.post("/documents/{doc_id}/extract-invoice", response_model=InvoiceExtraction, tags=["Extraction"])
async def extract_invoice_endpoint(doc_id: str, db: AsyncSession = Depends(get_db)) -> InvoiceExtraction:
    """Run structured invoice extraction on an uploaded document."""
    result = await db.execute(select(DocumentRecord).where(DocumentRecord.id == doc_id))
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(404, "Document not found")

    dest = settings.upload_dir / record.filename
    if not dest.exists():
        raise HTTPException(404, "File not found on disk")

    parsed = parse_document(dest)
    if parsed.error:
        raise HTTPException(422, parsed.error)

    return extract_invoice(parsed.full_text)


# ── Query ─────────────────────────────────────────────────────────────────────

@app.post("/query", response_model=QueryResponse, tags=["Query"])
async def query_documents(req: QueryRequest, db: AsyncSession = Depends(get_db)) -> QueryResponse:
    """Ask a question against the knowledge base."""
    response = run_rag_query(
        question=req.question,
        document_ids=req.document_ids,
        category_filter=req.category_filter.value if req.category_filter else None,
    )

    # Persist query log
    import json
    record = QueryRecord(
        question=req.question,
        answer=response.answer,
        confidence=response.confidence,
        sources_json=json.dumps([s.model_dump() for s in response.sources]),
        refused=response.refused,
        refused_reason=response.refused_reason,
        latency_ms=response.latency_ms,
    )
    db.add(record)
    await db.commit()

    return response


# ── Stats ─────────────────────────────────────────────────────────────────────

@app.get("/stats", tags=["Analytics"])
async def get_stats(db: AsyncSession = Depends(get_db)) -> dict:
    """Return basic usage statistics."""
    from sqlalchemy import func

    doc_count = await db.scalar(select(func.count(DocumentRecord.id)))
    query_count = await db.scalar(select(func.count(QueryRecord.id)))
    refused_count = await db.scalar(
        select(func.count(QueryRecord.id)).where(QueryRecord.refused == True)  # noqa: E712
    )
    avg_confidence = await db.scalar(select(func.avg(QueryRecord.confidence)))
    avg_latency = await db.scalar(select(func.avg(QueryRecord.latency_ms)))

    return {
        "documents": doc_count or 0,
        "queries": query_count or 0,
        "refused": refused_count or 0,
        "avg_confidence": round(avg_confidence or 0, 3),
        "avg_latency_ms": round(avg_latency or 0),
    }


@app.get("/health", tags=["System"])
def health() -> dict:
    return {"status": "ok", "version": "0.1.0"}
