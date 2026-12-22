CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS hr_rag (
    id BIGSERIAL PRIMARY KEY,
    section_title TEXT NOT NULL,
    content TEXT NOT NULL,
    page_number INTEGER NOT NULL CHECK (page_number > 0),
    embedding VECTOR(1536) NOT NULL
);
CREATE TABLE IF NOT EXISTS document_meta (
    id INTEGER PRIMARY KEY CHECK (id=1),
    filename TEXT NOT NULL,
    file_hash TEXT NOT NULL,
    embedding_model TEXT NOT NULL,
    indexed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
-- Eight short demo sections do not need an approximate nearest-neighbour index.

