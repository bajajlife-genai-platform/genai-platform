-- ============================================================
-- Enterprise GenAI Platform - Database Initialization
-- ============================================================

-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ============================================================
-- Vector Store: Document Embeddings
-- ============================================================
CREATE TABLE IF NOT EXISTS document_embeddings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    document_id UUID NOT NULL,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    embedding vector(384),  -- Matches all-MiniLM-L6-v2 dimension
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create an IVFFlat index for approximate nearest neighbor search
CREATE INDEX IF NOT EXISTS idx_document_embeddings_vector
    ON document_embeddings
    USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);

CREATE INDEX IF NOT EXISTS idx_document_embeddings_document_id
    ON document_embeddings (document_id);

-- ============================================================
-- Metadata Store: Documents
-- ============================================================
CREATE TABLE IF NOT EXISTS documents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    filename VARCHAR(512) NOT NULL,
    file_type VARCHAR(64),
    file_size_bytes BIGINT,
    chunk_count INTEGER DEFAULT 0,
    status VARCHAR(32) DEFAULT 'pending',  -- pending, processing, completed, failed
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_documents_status ON documents (status);

-- ============================================================
-- Metadata Store: Chat Sessions
-- ============================================================
CREATE TABLE IF NOT EXISTS chat_sessions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id VARCHAR(256),
    title VARCHAR(512) DEFAULT 'New Chat',
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_chat_sessions_user_id ON chat_sessions (user_id);

-- ============================================================
-- Metadata Store: Chat Messages
-- ============================================================
CREATE TABLE IF NOT EXISTS chat_messages (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    session_id UUID NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
    role VARCHAR(32) NOT NULL,  -- 'user', 'assistant', 'system'
    content TEXT NOT NULL,
    model_used VARCHAR(128),
    latency_ms INTEGER,
    tokens_used INTEGER,
    rag_context TEXT,
    guardrails_applied BOOLEAN DEFAULT FALSE,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_chat_messages_session_id ON chat_messages (session_id);

-- ============================================================
-- Metadata Store: Guardrail Violations Log
-- ============================================================
CREATE TABLE IF NOT EXISTS guardrail_violations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    session_id UUID REFERENCES chat_sessions(id) ON DELETE SET NULL,
    direction VARCHAR(16) NOT NULL,  -- 'input' or 'output'
    rule_name VARCHAR(256) NOT NULL,
    original_content TEXT,
    violation_details JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_guardrail_violations_session_id ON guardrail_violations (session_id);

-- ============================================================
-- Metadata Store: Users (for JWT auth)
-- ============================================================
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    username VARCHAR(128) UNIQUE NOT NULL,
    hashed_password VARCHAR(512) NOT NULL,
    role VARCHAR(32) DEFAULT 'user',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Insert a default admin user (password: admin123 — CHANGE IN PRODUCTION)
-- bcrypt hash of 'admin123'
INSERT INTO users (username, hashed_password, role)
VALUES ('admin', '$2b$12$LJ3m4ys3Lk0TSwHjfM.t4e8MBnVJfIuzPODL3RfTtN.jZfv0dKq.e', 'admin')
ON CONFLICT (username) DO NOTHING;

GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO genai_admin;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO genai_admin;
