-- v3: complete backups, document indexing progress and reasoning mode
ALTER TABLE documents ADD COLUMN content_hash TEXT;
ALTER TABLE documents ADD COLUMN total_chunks INTEGER NOT NULL DEFAULT 0;
ALTER TABLE documents ADD COLUMN indexed_chunks INTEGER NOT NULL DEFAULT 0;
ALTER TABLE documents ADD COLUMN embedding_model TEXT;
CREATE INDEX idx_documents_hash ON documents(project_id, content_hash);

INSERT OR IGNORE INTO settings(key, value) VALUES ('backup_retention', '10');
INSERT OR IGNORE INTO settings(key, value) VALUES ('reasoning_mode', 'fast');
