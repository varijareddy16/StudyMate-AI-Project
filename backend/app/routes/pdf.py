"""
PDF routes — Phase 4

POST /pdf/upload     — upload and ingest a PDF
GET  /pdf/documents  — list user's documents
DELETE /pdf/documents/{id} — delete a document and its chunks
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.agents.pdf.pdf_agent import ingest_pdf
from app.db.supabase_client import get_supabase_admin
from app.middleware.auth import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/pdf", tags=["pdf"])

MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_pdf(
    file: UploadFile = File(...),
    user_id: str = Depends(get_current_user),
) -> Dict[str, Any]:
    """Upload and ingest a PDF document."""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are accepted",
        )

    file_bytes = await file.read()

    if len(file_bytes) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty file uploaded")

    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the {MAX_FILE_SIZE // (1024*1024)} MB limit",
        )

    # Create document record first
    client = get_supabase_admin()
    document_id = str(uuid.uuid4())

    doc_row = {
        "id": document_id,
        "user_id": user_id,
        "filename": file.filename,
        "file_size": len(file_bytes),
    }

    doc_result = client.table("documents").insert(doc_row).execute()
    if hasattr(doc_result, "error") and doc_result.error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Could not create document record: {doc_result.error}",
        )

    # Ingest (extract, chunk, embed, store)
    try:
        ingest_result = ingest_pdf(file_bytes, document_id, user_id)
    except ValueError as exc:
        # Clean up the document record since ingest failed
        client.table("documents").delete().eq("id", document_id).execute()
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    except Exception as exc:
        client.table("documents").delete().eq("id", document_id).execute()
        logger.error("Ingest error for %s: %s", file.filename, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process PDF: {exc}",
        )

    # Update page count
    client.table("documents").update({"page_count": ingest_result["page_count"]}).eq("id", document_id).execute()

    return {
        "document_id": document_id,
        "filename": file.filename,
        "chunk_count": ingest_result["chunk_count"],
        "page_count": ingest_result["page_count"],
        "message": f"Successfully ingested {ingest_result['chunk_count']} chunks from {ingest_result['page_count']} page(s).",
    }


@router.get("/documents")
async def list_documents(user_id: str = Depends(get_current_user)) -> Dict[str, Any]:
    """List all documents for the authenticated user."""
    client = get_supabase_admin()
    result = (
        client.table("documents")
        .select("id, filename, file_size, page_count, uploaded_at")
        .eq("user_id", user_id)
        .order("uploaded_at", desc=True)
        .execute()
    )
    return {"documents": result.data or []}


@router.delete("/documents/{document_id}", status_code=status.HTTP_200_OK)
async def delete_document(
    document_id: str,
    user_id: str = Depends(get_current_user),
) -> Dict[str, Any]:
    """Delete a document and all its chunks."""
    client = get_supabase_admin()

    # Verify ownership
    check = (
        client.table("documents")
        .select("id")
        .eq("id", document_id)
        .eq("user_id", user_id)
        .execute()
    )
    if not check.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    # Delete chunks first (FK constraint), then document
    client.table("document_chunks").delete().eq("document_id", document_id).execute()
    client.table("documents").delete().eq("id", document_id).eq("user_id", user_id).execute()

    return {"message": "Document deleted successfully"}
