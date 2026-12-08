CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
    id VARCHAR(50) PRIMARY KEY,
    filename VARCHAR(255) NOT NULL,
    mime_type VARCHAR(100) NOT NULL,
    document_type VARCHAR(100),
    status VARCHAR(20) NOT NULL DEFAULT 'queued'
      CHECK (status IN ('queued','processing','indexed','failed')),
    uploaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    content_hash CHAR(64) NOT NULL,
    page_count INTEGER CHECK (page_count IS NULL OR page_count >= 0),
    supplier_id VARCHAR(100),
    error_message TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_documents_status ON documents(status);
CREATE INDEX IF NOT EXISTS idx_documents_type ON documents(document_type);
CREATE INDEX IF NOT EXISTS idx_documents_supplier ON documents(supplier_id);
CREATE INDEX IF NOT EXISTS idx_documents_hash ON documents(content_hash);

-- Les chunks/embeddings sont à valider avec M2.
CREATE TABLE IF NOT EXISTS chunks (
    id VARCHAR(80) PRIMARY KEY,
    document_id VARCHAR(50) NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    page INTEGER CHECK (page IS NULL OR page >= 1),
    chunk_index INTEGER NOT NULL CHECK (chunk_index >= 0),
    embedding VECTOR(1024),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(document_id, chunk_index)
);
CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks(document_id);
CREATE INDEX IF NOT EXISTS idx_chunks_content_fts
  ON chunks USING GIN (to_tsvector('french', content));

-- Tables relationnelles de support/provenance ; le graphe principal est dans Neo4j.
CREATE TABLE IF NOT EXISTS entities (
    id VARCHAR(80) PRIMARY KEY,
    type VARCHAR(80) NOT NULL,
    canonical_name TEXT NOT NULL,
    aliases JSONB NOT NULL DEFAULT '[]'::jsonb,
    properties JSONB NOT NULL DEFAULT '{}'::jsonb,
    confidence NUMERIC(4,3) CHECK (confidence IS NULL OR confidence BETWEEN 0 AND 1),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_entities_type ON entities(type);
CREATE INDEX IF NOT EXISTS idx_entities_properties ON entities USING GIN(properties);

CREATE TABLE IF NOT EXISTS relationships (
    id VARCHAR(80) PRIMARY KEY,
    source_id VARCHAR(80) NOT NULL,
    target_id VARCHAR(80) NOT NULL,
    type VARCHAR(80) NOT NULL,
    properties JSONB NOT NULL DEFAULT '{}'::jsonb,
    source_document_id VARCHAR(50) REFERENCES documents(id) ON DELETE SET NULL,
    source_chunk_id VARCHAR(80) REFERENCES chunks(id) ON DELETE SET NULL,
    source_page INTEGER CHECK (source_page IS NULL OR source_page >= 1),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_relationships_source ON relationships(source_id);
CREATE INDEX IF NOT EXISTS idx_relationships_target ON relationships(target_id);

CREATE TABLE IF NOT EXISTS citations (
    id BIGSERIAL PRIMARY KEY,
    document_id VARCHAR(50) NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_id VARCHAR(80) REFERENCES chunks(id) ON DELETE SET NULL,
    page INTEGER CHECK (page IS NULL OR page >= 1),
    exact_quote TEXT NOT NULL,
    source_url TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS claims (
    id VARCHAR(80) PRIMARY KEY,
    text TEXT NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS claim_citations (
    claim_id VARCHAR(80) NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
    citation_id BIGINT NOT NULL REFERENCES citations(id) ON DELETE CASCADE,
    PRIMARY KEY (claim_id, citation_id)
);
