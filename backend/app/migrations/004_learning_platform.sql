-- v4: capabilities, mastery paths, books, immersive reading, question bank,
-- skills and subject frameworks (IELTS). Additive only.

-- --------------------------------------------------------------------------
-- Capability runs (audit + persistence for multi-stage workflows)
-- --------------------------------------------------------------------------
CREATE TABLE capability_runs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id  INTEGER REFERENCES projects(id) ON DELETE CASCADE,
    capability  TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'running'
                CHECK (status IN ('running', 'completed', 'failed', 'cancelled')),
    input       TEXT NOT NULL DEFAULT '{}',
    output      TEXT NOT NULL DEFAULT '{}',
    stages      TEXT NOT NULL DEFAULT '[]',
    error       TEXT,
    duration_ms INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL,
    completed_at TEXT
);
CREATE INDEX idx_capability_runs_project ON capability_runs(project_id, created_at);

-- --------------------------------------------------------------------------
-- Mastery Paths
-- --------------------------------------------------------------------------
CREATE TABLE mastery_paths (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title      TEXT NOT NULL,
    objective  TEXT NOT NULL DEFAULT '',
    status     TEXT NOT NULL DEFAULT 'active'
               CHECK (status IN ('active', 'archived', 'completed')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX idx_mastery_paths_project ON mastery_paths(project_id);

CREATE TABLE mastery_nodes (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    path_id            INTEGER NOT NULL REFERENCES mastery_paths(id) ON DELETE CASCADE,
    project_id         INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name               TEXT NOT NULL,
    explanation        TEXT NOT NULL DEFAULT '',
    kind               TEXT NOT NULL DEFAULT 'concept'
                       CHECK (kind IN ('memory', 'concept', 'procedure', 'design')),
    objectives         TEXT NOT NULL DEFAULT '[]',
    related            TEXT NOT NULL DEFAULT '[]',
    resources          TEXT NOT NULL DEFAULT '[]',
    diagnostic_question TEXT NOT NULL DEFAULT '',
    status             TEXT NOT NULL DEFAULT 'not_started'
                       CHECK (status IN ('not_started', 'learning', 'needs_revision', 'demonstrated', 'verified')),
    mastery_estimate   REAL NOT NULL DEFAULT 0,
    verified           INTEGER NOT NULL DEFAULT 0,
    learner_override   INTEGER NOT NULL DEFAULT 0,
    order_index        INTEGER NOT NULL DEFAULT 0,
    created_at         TEXT NOT NULL,
    updated_at         TEXT NOT NULL
);
CREATE INDEX idx_mastery_nodes_path ON mastery_nodes(path_id, order_index);

CREATE TABLE mastery_edges (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    path_id      INTEGER NOT NULL REFERENCES mastery_paths(id) ON DELETE CASCADE,
    from_node_id INTEGER NOT NULL REFERENCES mastery_nodes(id) ON DELETE CASCADE,
    to_node_id   INTEGER NOT NULL REFERENCES mastery_nodes(id) ON DELETE CASCADE,
    UNIQUE (from_node_id, to_node_id)
);
CREATE INDEX idx_mastery_edges_path ON mastery_edges(path_id);

CREATE TABLE mastery_evidence (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    node_id     INTEGER NOT NULL REFERENCES mastery_nodes(id) ON DELETE CASCADE,
    project_id  INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    kind        TEXT NOT NULL,
    score       REAL NOT NULL DEFAULT 0,
    independent INTEGER NOT NULL DEFAULT 0,
    source_type TEXT NOT NULL DEFAULT 'manual',
    source_id   INTEGER,
    note        TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL
);
CREATE INDEX idx_mastery_evidence_node ON mastery_evidence(node_id, created_at);

-- --------------------------------------------------------------------------
-- Books (structured, incremental study books from local documents)
-- --------------------------------------------------------------------------
CREATE TABLE books (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id          INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title               TEXT NOT NULL,
    description         TEXT NOT NULL DEFAULT '',
    status              TEXT NOT NULL DEFAULT 'outline'
                        CHECK (status IN ('outline', 'generating', 'ready')),
    source_document_ids TEXT NOT NULL DEFAULT '[]',
    toc                 TEXT NOT NULL DEFAULT '[]',
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL
);
CREATE INDEX idx_books_project ON books(project_id);

CREATE TABLE book_chapters (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id     INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
    project_id  INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title       TEXT NOT NULL,
    summary     TEXT NOT NULL DEFAULT '',
    order_index INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);
CREATE INDEX idx_book_chapters_book ON book_chapters(book_id, order_index);

CREATE TABLE book_sections (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    chapter_id  INTEGER NOT NULL REFERENCES book_chapters(id) ON DELETE CASCADE,
    book_id     INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
    project_id  INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title       TEXT NOT NULL,
    content     TEXT NOT NULL DEFAULT '',
    citations   TEXT NOT NULL DEFAULT '[]',
    status      TEXT NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'generating', 'ready', 'error')),
    order_index INTEGER NOT NULL DEFAULT 0,
    updated_at  TEXT NOT NULL
);
CREATE INDEX idx_book_sections_chapter ON book_sections(chapter_id, order_index);

CREATE TABLE book_progress (
    book_id         INTEGER PRIMARY KEY REFERENCES books(id) ON DELETE CASCADE,
    last_section_id INTEGER,
    sections_read   INTEGER NOT NULL DEFAULT 0,
    updated_at      TEXT NOT NULL
);

-- --------------------------------------------------------------------------
-- Immersive reading
-- --------------------------------------------------------------------------
CREATE TABLE reading_sessions (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id    INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    document_id   INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    last_page     INTEGER,
    last_chunk_id INTEGER,
    progress      REAL NOT NULL DEFAULT 0,
    updated_at    TEXT NOT NULL,
    UNIQUE (project_id, document_id)
);

CREATE TABLE reading_highlights (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id    INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    document_id   INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_id      INTEGER REFERENCES chunks(id) ON DELETE SET NULL,
    page          INTEGER,
    selected_text TEXT NOT NULL,
    note          TEXT NOT NULL DEFAULT '',
    created_at    TEXT NOT NULL
);
CREATE INDEX idx_reading_highlights_doc ON reading_highlights(document_id);

-- --------------------------------------------------------------------------
-- Question Bank (complex questions, distinct from flashcards)
-- --------------------------------------------------------------------------
CREATE TABLE questions (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id         INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    question           TEXT NOT NULL,
    question_type      TEXT NOT NULL DEFAULT 'short_answer',
    difficulty         TEXT NOT NULL DEFAULT 'medium',
    subject            TEXT NOT NULL DEFAULT '',
    topic              TEXT NOT NULL DEFAULT '',
    reference_answer   TEXT NOT NULL DEFAULT '',
    explanation        TEXT NOT NULL DEFAULT '',
    tags               TEXT NOT NULL DEFAULT '[]',
    source_kind        TEXT NOT NULL DEFAULT 'manual',
    source_id          INTEGER,
    source_document_id INTEGER REFERENCES documents(id) ON DELETE SET NULL,
    review_status      TEXT NOT NULL DEFAULT 'new'
                       CHECK (review_status IN ('new', 'learning', 'review', 'mastered')),
    fingerprint        TEXT NOT NULL,
    created_at         TEXT NOT NULL,
    updated_at         TEXT NOT NULL,
    UNIQUE (project_id, fingerprint)
);
CREATE INDEX idx_questions_project ON questions(project_id, created_at);

CREATE TABLE question_attempts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    project_id  INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    answer      TEXT NOT NULL,
    score       REAL NOT NULL DEFAULT 0,
    correctness INTEGER,
    confidence  REAL,
    feedback    TEXT NOT NULL DEFAULT '',
    hint_level  INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);
CREATE INDEX idx_question_attempts_question ON question_attempts(question_id, created_at);

-- --------------------------------------------------------------------------
-- Skills and personas (local Markdown, explicitly approved)
-- --------------------------------------------------------------------------
CREATE TABLE skills (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    content     TEXT NOT NULL DEFAULT '',
    persona     INTEGER NOT NULL DEFAULT 0,
    approved    INTEGER NOT NULL DEFAULT 0,
    enabled     INTEGER NOT NULL DEFAULT 1,
    builtin     INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

-- --------------------------------------------------------------------------
-- Subject frameworks (IELTS first) and their attempts
-- --------------------------------------------------------------------------
CREATE TABLE project_frameworks (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    framework  TEXT NOT NULL,
    config     TEXT NOT NULL DEFAULT '{}',
    baseline   TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (project_id, framework)
);

CREATE TABLE framework_attempts (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id         INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    framework          TEXT NOT NULL,
    kind               TEXT NOT NULL,
    prompt             TEXT NOT NULL DEFAULT '',
    response           TEXT NOT NULL DEFAULT '',
    scores             TEXT NOT NULL DEFAULT '{}',
    feedback           TEXT NOT NULL DEFAULT '{}',
    source_document_id INTEGER REFERENCES documents(id) ON DELETE SET NULL,
    created_at         TEXT NOT NULL
);
CREATE INDEX idx_framework_attempts_project ON framework_attempts(project_id, framework, created_at);

-- Teaching sessions may carry extra context (reading selection, skill, IELTS)
ALTER TABLE sessions ADD COLUMN context TEXT NOT NULL DEFAULT '{}';
