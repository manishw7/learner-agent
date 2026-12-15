-- Learner Agent initial schema (fresh, project-owned database)
-- Timestamps are ISO-8601 UTC strings.

CREATE TABLE settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE learner_profile (
    id           INTEGER PRIMARY KEY CHECK (id = 1),
    display_name TEXT NOT NULL DEFAULT 'Learner',
    preferences  TEXT NOT NULL DEFAULT '{}',
    goals        TEXT NOT NULL DEFAULT '[]',
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL
);

CREATE TABLE projects (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    name           TEXT NOT NULL,
    description    TEXT NOT NULL DEFAULT '',
    objective      TEXT NOT NULL DEFAULT '',
    start_level    TEXT NOT NULL DEFAULT '',
    target_level   TEXT NOT NULL DEFAULT '',
    deadline       TEXT,
    weekly_minutes INTEGER NOT NULL DEFAULT 300,
    status         TEXT NOT NULL DEFAULT 'active'
                   CHECK (status IN ('active', 'archived', 'completed')),
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL
);

-- Explicit, user-approved links between projects. Retrieval stays isolated
-- unless a link exists and the caller opts in.
CREATE TABLE project_links (
    project_id        INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    linked_project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    note              TEXT NOT NULL DEFAULT '',
    created_at        TEXT NOT NULL,
    PRIMARY KEY (project_id, linked_project_id)
);

CREATE TABLE curricula (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title      TEXT NOT NULL,
    summary    TEXT NOT NULL DEFAULT '',
    rationale  TEXT NOT NULL DEFAULT '',
    source     TEXT NOT NULL DEFAULT 'objective',
    version    INTEGER NOT NULL DEFAULT 1,
    active     INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE modules (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    curriculum_id INTEGER NOT NULL REFERENCES curricula(id) ON DELETE CASCADE,
    project_id    INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title         TEXT NOT NULL,
    description   TEXT NOT NULL DEFAULT '',
    objectives    TEXT NOT NULL DEFAULT '[]',
    prerequisites TEXT NOT NULL DEFAULT '[]',
    order_index   INTEGER NOT NULL DEFAULT 0,
    status        TEXT NOT NULL DEFAULT 'not_started'
                  CHECK (status IN ('not_started', 'in_progress', 'completed')),
    mastery       REAL NOT NULL DEFAULT 0,
    mastery_source TEXT NOT NULL DEFAULT 'not_assessed',
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);

CREATE TABLE lessons (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    module_id    INTEGER NOT NULL REFERENCES modules(id) ON DELETE CASCADE,
    project_id   INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title        TEXT NOT NULL,
    summary      TEXT NOT NULL DEFAULT '',
    content      TEXT NOT NULL DEFAULT '',
    objectives   TEXT NOT NULL DEFAULT '[]',
    kind         TEXT NOT NULL DEFAULT 'lesson'
                 CHECK (kind IN ('lesson', 'practice', 'assessment')),
    status       TEXT NOT NULL DEFAULT 'not_started'
                 CHECK (status IN ('not_started', 'in_progress', 'completed')),
    order_index  INTEGER NOT NULL DEFAULT 0,
    completed_at TEXT,
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL
);

CREATE TABLE sessions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    mode       TEXT NOT NULL DEFAULT 'socratic',
    title      TEXT NOT NULL DEFAULT 'Teaching session',
    started_at TEXT NOT NULL,
    ended_at   TEXT,
    summary    TEXT
);

CREATE TABLE messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    role       TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system', 'tool')),
    content    TEXT NOT NULL,
    meta       TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE diagnostic_runs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id      INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    status          TEXT NOT NULL DEFAULT 'in_progress'
                    CHECK (status IN ('in_progress', 'completed', 'abandoned')),
    objective_snapshot TEXT NOT NULL DEFAULT '',
    summary         TEXT,
    weaknesses      TEXT NOT NULL DEFAULT '[]',
    strengths       TEXT NOT NULL DEFAULT '[]',
    created_at      TEXT NOT NULL,
    completed_at    TEXT
);

CREATE TABLE diagnostic_items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id          INTEGER NOT NULL REFERENCES diagnostic_runs(id) ON DELETE CASCADE,
    project_id      INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    question        TEXT NOT NULL,
    expected_answer TEXT NOT NULL DEFAULT '',
    answer          TEXT,
    confidence      REAL,
    outcome         TEXT CHECK (outcome IN ('independent', 'with_hint', 'unsolved', NULL)),
    hint_level      INTEGER NOT NULL DEFAULT 0,
    feedback        TEXT,
    misconception   TEXT,
    order_index     INTEGER NOT NULL DEFAULT 0,
    answered_at     TEXT,
    created_at      TEXT NOT NULL
);

CREATE TABLE exercises (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id      INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    kind            TEXT NOT NULL,
    difficulty      TEXT NOT NULL DEFAULT 'medium',
    prompt          TEXT NOT NULL,
    expected_answer TEXT NOT NULL DEFAULT '',
    rubric          TEXT NOT NULL DEFAULT '',
    verification    TEXT NOT NULL DEFAULT '{}',
    source          TEXT NOT NULL DEFAULT 'ai',
    status          TEXT NOT NULL DEFAULT 'open',
    created_at      TEXT NOT NULL
);

CREATE TABLE attempts (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    exercise_id    INTEGER NOT NULL REFERENCES exercises(id) ON DELETE CASCADE,
    project_id     INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    answer         TEXT NOT NULL,
    score          REAL NOT NULL DEFAULT 0,
    feedback       TEXT NOT NULL DEFAULT '',
    error_category TEXT,
    misconception  TEXT,
    hint_level     INTEGER NOT NULL DEFAULT 0,
    independent    INTEGER NOT NULL DEFAULT 1,
    created_at     TEXT NOT NULL
);

CREATE TABLE mistakes (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id          INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    task                TEXT NOT NULL,
    learner_answer      TEXT NOT NULL DEFAULT '',
    confidence          REAL,
    reasoning           TEXT NOT NULL DEFAULT '',
    correct_explanation TEXT NOT NULL DEFAULT '',
    hint_level          INTEGER NOT NULL DEFAULT 0,
    error_category      TEXT NOT NULL DEFAULT 'conceptual',
    related_concepts    TEXT NOT NULL DEFAULT '[]',
    retest_question     TEXT NOT NULL DEFAULT '',
    review_date         TEXT,
    resolved            INTEGER NOT NULL DEFAULT 0,
    resolution_note     TEXT,
    source              TEXT NOT NULL DEFAULT 'teaching',
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL
);

CREATE TABLE flashcards (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id  INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    front       TEXT NOT NULL,
    back        TEXT NOT NULL,
    card_type   TEXT NOT NULL DEFAULT 'basic',
    source      TEXT NOT NULL DEFAULT 'manual',
    source_id   INTEGER,
    tags        TEXT NOT NULL DEFAULT '[]',
    fsrs        TEXT NOT NULL DEFAULT '{}',
    due         TEXT NOT NULL,
    state       TEXT NOT NULL DEFAULT 'learning',
    reps        INTEGER NOT NULL DEFAULT 0,
    lapses      INTEGER NOT NULL DEFAULT 0,
    stability   REAL,
    difficulty  REAL,
    last_review TEXT,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

CREATE TABLE reviews (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    card_id       INTEGER NOT NULL REFERENCES flashcards(id) ON DELETE CASCADE,
    project_id    INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    rating        INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 4),
    reviewed_at   TEXT NOT NULL,
    state_before  TEXT,
    state_after   TEXT,
    interval_days REAL,
    stability     REAL,
    difficulty    REAL
);

CREATE TABLE documents (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id  INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title       TEXT NOT NULL,
    filename    TEXT NOT NULL,
    stored_path TEXT NOT NULL,
    mime        TEXT NOT NULL DEFAULT '',
    ext         TEXT NOT NULL DEFAULT '',
    size_bytes  INTEGER NOT NULL DEFAULT 0,
    pages       INTEGER,
    status      TEXT NOT NULL DEFAULT 'pending',
    error       TEXT,
    created_at  TEXT NOT NULL,
    indexed_at  TEXT
);

CREATE TABLE chunks (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id    INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    project_id     INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    content        TEXT NOT NULL,
    page           INTEGER,
    section        TEXT,
    order_index    INTEGER NOT NULL DEFAULT 0,
    token_estimate INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE memories (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id  INTEGER REFERENCES projects(id) ON DELETE CASCADE,
    layer       TEXT NOT NULL DEFAULT 'episodic'
                CHECK (layer IN ('learner', 'project', 'episodic', 'semantic', 'mistake', 'procedural')),
    content     TEXT NOT NULL,
    importance  REAL NOT NULL DEFAULT 0.5,
    source      TEXT NOT NULL DEFAULT 'system',
    meta        TEXT NOT NULL DEFAULT '{}',
    created_at  TEXT NOT NULL,
    last_used_at TEXT
);

CREATE TABLE embeddings (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_type TEXT NOT NULL,
    owner_id   INTEGER NOT NULL,
    project_id INTEGER,
    model      TEXT NOT NULL,
    dim        INTEGER NOT NULL,
    vector     BLOB NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (owner_type, owner_id)
);

CREATE TABLE simulations (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id          INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title               TEXT NOT NULL,
    setting             TEXT NOT NULL DEFAULT '',
    briefing            TEXT NOT NULL DEFAULT '',
    decision_prompt     TEXT NOT NULL DEFAULT '',
    hidden_outcome      TEXT NOT NULL DEFAULT '',
    evaluation_criteria TEXT NOT NULL DEFAULT '[]',
    basis               TEXT NOT NULL DEFAULT 'fictional',
    difficulty          TEXT NOT NULL DEFAULT 'medium',
    status              TEXT NOT NULL DEFAULT 'open',
    created_at          TEXT NOT NULL
);

CREATE TABLE simulation_attempts (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    simulation_id   INTEGER NOT NULL REFERENCES simulations(id) ON DELETE CASCADE,
    project_id      INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    prediction      TEXT NOT NULL,
    expected_outcome TEXT NOT NULL DEFAULT '',
    risks           TEXT NOT NULL DEFAULT '',
    missing_info    TEXT NOT NULL DEFAULT '',
    revealed_outcome TEXT NOT NULL DEFAULT '',
    score           REAL,
    feedback        TEXT NOT NULL DEFAULT '',
    created_at      TEXT NOT NULL
);

CREATE TABLE assessments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id  INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    module_id   INTEGER REFERENCES modules(id) ON DELETE SET NULL,
    title       TEXT NOT NULL,
    kind        TEXT NOT NULL DEFAULT 'independent',
    score       REAL NOT NULL DEFAULT 0,
    max_score   REAL NOT NULL DEFAULT 1,
    summary     TEXT NOT NULL DEFAULT '',
    independent INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT NOT NULL
);

CREATE TABLE xp_events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE,
    kind       TEXT NOT NULL,
    amount     INTEGER NOT NULL,
    reason     TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE activity_days (
    day      TEXT PRIMARY KEY,
    reviews  INTEGER NOT NULL DEFAULT 0,
    practice INTEGER NOT NULL DEFAULT 0,
    minutes  INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE notes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id  INTEGER REFERENCES projects(id) ON DELETE CASCADE,
    document_id INTEGER REFERENCES documents(id) ON DELETE SET NULL,
    title       TEXT NOT NULL,
    content     TEXT NOT NULL DEFAULT '',
    kind        TEXT NOT NULL DEFAULT 'note',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

CREATE TABLE tool_logs (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id     INTEGER,
    tool_name      TEXT NOT NULL,
    args           TEXT NOT NULL DEFAULT '{}',
    status         TEXT NOT NULL DEFAULT 'ok',
    result_summary TEXT NOT NULL DEFAULT '',
    duration_ms    INTEGER NOT NULL DEFAULT 0,
    error          TEXT,
    created_at     TEXT NOT NULL
);

-- Full-text indexes (kept in sync by triggers where applicable)
CREATE VIRTUAL TABLE memory_fts USING fts5(content, tokenize='porter unicode61');
CREATE VIRTUAL TABLE chunk_fts USING fts5(content, tokenize='porter unicode61');

CREATE TRIGGER memories_ai AFTER INSERT ON memories BEGIN
    INSERT INTO memory_fts(rowid, content) VALUES (new.id, new.content);
END;
CREATE TRIGGER memories_ad AFTER DELETE ON memories BEGIN
    DELETE FROM memory_fts WHERE rowid = old.id;
END;
CREATE TRIGGER memories_au AFTER UPDATE OF content ON memories BEGIN
    UPDATE memory_fts SET content = new.content WHERE rowid = old.id;
END;

CREATE TRIGGER chunks_ai AFTER INSERT ON chunks BEGIN
    INSERT INTO chunk_fts(rowid, content) VALUES (new.id, new.content);
END;
CREATE TRIGGER chunks_ad AFTER DELETE ON chunks BEGIN
    DELETE FROM chunk_fts WHERE rowid = old.id;
END;

CREATE INDEX idx_modules_project ON modules(project_id);
CREATE INDEX idx_lessons_module ON lessons(module_id);
CREATE INDEX idx_lessons_project ON lessons(project_id);
CREATE INDEX idx_messages_session ON messages(session_id);
CREATE INDEX idx_memories_project ON memories(project_id, layer);
CREATE INDEX idx_flashcards_due ON flashcards(project_id, due);
CREATE INDEX idx_reviews_project ON reviews(project_id, reviewed_at);
CREATE INDEX idx_chunks_document ON chunks(document_id);
CREATE INDEX idx_documents_project ON documents(project_id);
CREATE INDEX idx_mistakes_project ON mistakes(project_id, resolved);
CREATE INDEX idx_attempts_project ON attempts(project_id, created_at);
CREATE INDEX idx_sim_project ON simulations(project_id);
CREATE INDEX idx_xp_project ON xp_events(project_id, created_at);
CREATE INDEX idx_tool_logs_project ON tool_logs(project_id, created_at);

INSERT INTO learner_profile(id, display_name, created_at, updated_at)
VALUES (1, 'Learner', datetime('now'), datetime('now'));

INSERT INTO settings(key, value) VALUES
    ('chat_model', 'qwen3.5:9b'),
    ('embedding_model', 'embeddinggemma:latest'),
    ('context_window', '8192'),
    ('temperature', '0.6'),
    ('max_tool_iterations', '4'),
    ('retrieval_top_k', '6'),
    ('embeddings_enabled', 'true'),
    ('python_sandbox', 'enabled');
