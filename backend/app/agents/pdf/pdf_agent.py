"""
PDF Agent — Phase 4

Responsibilities:
- ingest_pdf(file_bytes, document_id, user_id): extract → chunk → embed → store
- search_chunks(query, user_id, document_id=None, top_k=5): cosine similarity search via pgvector
- Both functions are importable by other agents (Study, Q&A).
"""

from __future__ import annotations

import logging
import os
import uuid
from typing import Any, Dict, List, Optional

# Must be set BEFORE importing transformers/torch to prevent hanging on
# network calls on Windows (Python 3.14 + torch 2.x has a known deadlock
# when the Hub check stalls instead of timing out).
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("HF_DATASETS_OFFLINE", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import pymupdf as fitz  # PyMuPDF
import numpy as np
from sentence_transformers import SentenceTransformer

from app.core.config import get_settings
from app.db.supabase_client import get_supabase_admin

logger = logging.getLogger(__name__)

_embedder: Optional[SentenceTransformer] = None


def _get_embedder() -> SentenceTransformer:
    global _embedder
    if _embedder is None:
        settings = get_settings()
        logger.info("Loading embedding model: %s", settings.embedding_model)
        _embedder = SentenceTransformer(settings.embedding_model, device="cpu")
        logger.info("Embedding model loaded successfully")
    return _embedder


# ─────────────────────────────────────────────
# Text extraction
# ─────────────────────────────────────────────

def extract_text_from_pdf(file_bytes: bytes) -> tuple[str, int]:
    """
    Extract all text from a PDF. Returns (full_text, page_count).
    Raises ValueError for non-PDF or unreadable files.
    Raises ValueError with a user-friendly message for image-only PDFs.
    """
    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        raise ValueError(f"Cannot open file as PDF: {exc}") from exc

    page_count = len(doc)
    pages_text: List[str] = []

    for page in doc:
        pages_text.append(page.get_text())

    full_text = "\n".join(pages_text).strip()
    doc.close()

    if not full_text:
        raise ValueError(
            "No extractable text found. This PDF appears to be image-only (scanned). "
            "OCR is not currently supported — please use a text-based PDF."
        )

    return full_text, page_count


# ─────────────────────────────────────────────
# Chunking
# ─────────────────────────────────────────────

def chunk_text(text: str, chunk_size: int = 300, overlap: int = 50) -> List[str]:
    """
    Split text into overlapping word-based chunks.
    chunk_size and overlap are in words.
    """
    words = text.split()
    if not words:
        return []

    chunks: List[str] = []
    start = 0
    while start < len(words):
        end = min(start + chunk_size, len(words))
        chunk = " ".join(words[start:end])
        chunks.append(chunk)
        if end == len(words):
            break
        start += chunk_size - overlap  # slide forward by (chunk_size - overlap)

    return chunks


# ─────────────────────────────────────────────
# Embedding
# ─────────────────────────────────────────────

def embed_texts(texts: List[str]) -> List[List[float]]:
    """Return a list of embedding vectors (as Python float lists)."""
    embedder = _get_embedder()
    embeddings = embedder.encode(texts, show_progress_bar=False, convert_to_numpy=True)
    return embeddings.tolist()


# ─────────────────────────────────────────────
# Ingest
# ─────────────────────────────────────────────

def ingest_pdf(file_bytes: bytes, document_id: str, user_id: str) -> Dict[str, Any]:
    """
    Full ingest pipeline:
    1. Extract text from PDF
    2. Chunk the text
    3. Embed each chunk
    4. Store chunks + embeddings in document_chunks (Supabase)

    Returns summary dict with chunk_count, page_count.
    Raises ValueError for bad input.
    """
    settings = get_settings()

    # 1. Extract
    full_text, page_count = extract_text_from_pdf(file_bytes)
    logger.info("Extracted %d chars from %d pages (doc %s)", len(full_text), page_count, document_id)

    # 2. Chunk
    chunks = chunk_text(full_text, settings.chunk_size_words, settings.chunk_overlap_words)
    logger.info("Created %d chunks for document %s", len(chunks), document_id)

    if not chunks:
        raise ValueError("No text chunks could be created from this document")

    # 3. Embed
    embeddings = embed_texts(chunks)

    # 4. Store
    client = get_supabase_admin()
    rows = [
        {
            "id": str(uuid.uuid4()),
            "document_id": document_id,
            "user_id": user_id,
            "chunk_index": i,
            "text": chunk,
            "embedding": embedding,
        }
        for i, (chunk, embedding) in enumerate(zip(chunks, embeddings))
    ]

    # Insert in batches of 50 to avoid request size limits
    batch_size = 50
    for batch_start in range(0, len(rows), batch_size):
        batch = rows[batch_start : batch_start + batch_size]
        result = client.table("document_chunks").insert(batch).execute()
        if hasattr(result, "error") and result.error:
            raise RuntimeError(f"Supabase insert error: {result.error}")

    logger.info("Stored %d chunks for document %s", len(rows), document_id)
    return {"chunk_count": len(rows), "page_count": page_count}


# ─────────────────────────────────────────────
# Retrieval
# ─────────────────────────────────────────────

def search_chunks(
    query: str,
    user_id: str,
    document_id: Optional[str] = None,
    top_k: int = 5,
) -> List[Dict[str, Any]]:
    """
    Semantic search over document_chunks for a given user.
    Uses pgvector cosine similarity via a Supabase RPC call.

    Returns list of dicts: {id, document_id, chunk_index, text, similarity}
    Returns [] when no matches found.
    """
    if not query.strip():
        return []

    # Embed the query
    query_embedding = embed_texts([query])[0]

    client = get_supabase_admin()

    try:
        # Call the pgvector similarity search RPC function
        params: Dict[str, Any] = {
            "query_embedding": query_embedding,
            "match_user_id": user_id,
            "match_count": top_k,
        }
        if document_id:
            params["match_document_id"] = document_id

        func_name = "match_document_chunks" if not document_id else "match_document_chunks_by_doc"
        result = client.rpc(func_name, params).execute()

        if hasattr(result, "error") and result.error:
            logger.error("pgvector search error: %s", result.error)
            return []

        return result.data or []

    except Exception as exc:
        logger.error("search_chunks error: %s", exc)
        return []
