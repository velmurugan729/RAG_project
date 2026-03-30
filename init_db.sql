-- Run automatically by Docker on first container start
CREATE EXTENSION IF NOT EXISTS vector;

-- Legal document chunks (from PDFs / data directory)
CREATE TABLE IF NOT EXISTS legal_chunks (
    id        SERIAL PRIMARY KEY,
    text      TEXT NOT NULL,
    embedding vector(384)
);
CREATE INDEX IF NOT EXISTS legal_chunks_emb_idx
    ON legal_chunks USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);

-- Court cases / judgments
CREATE TABLE IF NOT EXISTS cases (
    id              SERIAL PRIMARY KEY,
    case_name       TEXT,
    year            TEXT,
    court           TEXT,
    section         TEXT,
    legal_principle TEXT,
    decision        TEXT,
    url             TEXT DEFAULT '',
    citation        TEXT DEFAULT '',
    embedding       vector(384)
);
CREATE INDEX IF NOT EXISTS cases_emb_idx
    ON cases USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 50);

-- ── User accounts ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    username      TEXT PRIMARY KEY,
    password_hash TEXT NOT NULL,
    created_at    TIMESTAMPTZ DEFAULT NOW()
);

-- ── Chat sessions (one row per conversation) ──────────────────────────────────
CREATE TABLE IF NOT EXISTS chat_sessions (
    session_id TEXT PRIMARY KEY,
    username   TEXT NOT NULL REFERENCES users(username) ON DELETE CASCADE,
    title      TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS chat_sessions_user_idx ON chat_sessions(username);

-- ── Chat messages (one row per message) ───────────────────────────────────────
CREATE TABLE IF NOT EXISTS chat_messages (
    id         SERIAL PRIMARY KEY,
    session_id TEXT        NOT NULL REFERENCES chat_sessions(session_id) ON DELETE CASCADE,
    role       TEXT        NOT NULL,   -- 'user' or 'assistant'
    content    TEXT        NOT NULL,
    metadata   JSONB       DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS chat_messages_session_idx ON chat_messages(session_id);
