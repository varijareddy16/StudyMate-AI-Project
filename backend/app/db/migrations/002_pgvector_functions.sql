-- =============================================================
-- pgvector Similarity Search Functions
-- Run after 001_initial_schema.sql
-- =============================================================

-- Search across all of a user's document chunks
CREATE OR REPLACE FUNCTION match_document_chunks(
    query_embedding vector(384),
    match_user_id   uuid,
    match_count     int DEFAULT 5
)
RETURNS TABLE (
    id           uuid,
    document_id  uuid,
    chunk_index  int,
    text         text,
    similarity   float
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    SELECT
        dc.id,
        dc.document_id,
        dc.chunk_index,
        dc.text,
        1 - (dc.embedding <=> query_embedding) AS similarity
    FROM document_chunks dc
    WHERE dc.user_id = match_user_id
    ORDER BY dc.embedding <=> query_embedding
    LIMIT match_count;
END;
$$;

-- Search within a specific document
CREATE OR REPLACE FUNCTION match_document_chunks_by_doc(
    query_embedding    vector(384),
    match_user_id      uuid,
    match_document_id  uuid,
    match_count        int DEFAULT 5
)
RETURNS TABLE (
    id           uuid,
    document_id  uuid,
    chunk_index  int,
    text         text,
    similarity   float
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    SELECT
        dc.id,
        dc.document_id,
        dc.chunk_index,
        dc.text,
        1 - (dc.embedding <=> query_embedding) AS similarity
    FROM document_chunks dc
    WHERE dc.user_id      = match_user_id
      AND dc.document_id  = match_document_id
    ORDER BY dc.embedding <=> query_embedding
    LIMIT match_count;
END;
$$;

-- Grant execute to anon and authenticated roles
GRANT EXECUTE ON FUNCTION match_document_chunks TO anon, authenticated;
GRANT EXECUTE ON FUNCTION match_document_chunks_by_doc TO anon, authenticated;
