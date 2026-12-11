-- =============================================================
-- StudyMate AI — Initial Schema
-- Run this once against your Supabase project.
-- Prerequisites: pgvector extension must be enabled first.
-- =============================================================

-- Enable pgvector (safe to call multiple times)
CREATE EXTENSION IF NOT EXISTS vector;

-- ─────────────────────────────────────────────
-- documents
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS documents (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    filename    TEXT NOT NULL,
    file_size   BIGINT,
    page_count  INT,
    uploaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE documents ENABLE ROW LEVEL SECURITY;

CREATE POLICY "documents: owner access"
    ON documents FOR ALL
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

-- ─────────────────────────────────────────────
-- document_chunks  (pgvector)
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS document_chunks (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    user_id     UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    chunk_index INT NOT NULL,
    text        TEXT NOT NULL,
    embedding   vector(384),          -- all-MiniLM-L6-v2 output dimension
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE document_chunks ENABLE ROW LEVEL SECURITY;

CREATE POLICY "chunks: owner access"
    ON document_chunks FOR ALL
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

-- IVFFlat index for fast approximate cosine similarity search
-- (create after data is loaded for best results; safe to create now on empty table)
CREATE INDEX IF NOT EXISTS document_chunks_embedding_idx
    ON document_chunks USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);

-- ─────────────────────────────────────────────
-- timetable  (study planner tasks)
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS timetable (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    task        TEXT NOT NULL,
    subject     TEXT,
    description TEXT,
    due_date    TIMESTAMPTZ,
    priority    TEXT CHECK (priority IN ('low', 'medium', 'high')) DEFAULT 'medium',
    completed   BOOLEAN NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE timetable ENABLE ROW LEVEL SECURITY;

CREATE POLICY "timetable: owner access"
    ON timetable FOR ALL
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

-- ─────────────────────────────────────────────
-- quiz_history
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS quiz_history (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    subject     TEXT NOT NULL,
    topic       TEXT,
    score       NUMERIC(5,2),         -- percentage 0–100
    total_q     INT,
    correct_q   INT,
    taken_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE quiz_history ENABLE ROW LEVEL SECURITY;

CREATE POLICY "quiz_history: owner access"
    ON quiz_history FOR ALL
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

-- ─────────────────────────────────────────────
-- subject_progress
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS subject_progress (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    subject         TEXT NOT NULL,
    hours_studied   NUMERIC(6,2) NOT NULL DEFAULT 0,
    completion_pct  NUMERIC(5,2) NOT NULL DEFAULT 0,
    last_studied_at TIMESTAMPTZ,
    UNIQUE (user_id, subject)
);

ALTER TABLE subject_progress ENABLE ROW LEVEL SECURITY;

CREATE POLICY "subject_progress: owner access"
    ON subject_progress FOR ALL
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

-- ─────────────────────────────────────────────
-- notifications
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS notifications (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    message     TEXT NOT NULL,
    type        TEXT NOT NULL DEFAULT 'general',   -- deadline | missed_session | reminder | general
    is_read     BOOLEAN NOT NULL DEFAULT FALSE,
    ref_id      TEXT,                              -- optional: timetable row id that triggered this
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;

CREATE POLICY "notifications: owner access"
    ON notifications FOR ALL
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

-- ─────────────────────────────────────────────
-- study_sessions  (streak / daily time tracking)
-- ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS study_sessions (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id      UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    subject      TEXT,
    duration_min INT NOT NULL DEFAULT 0,
    session_date DATE NOT NULL DEFAULT CURRENT_DATE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE study_sessions ENABLE ROW LEVEL SECURITY;

CREATE POLICY "study_sessions: owner access"
    ON study_sessions FOR ALL
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);
