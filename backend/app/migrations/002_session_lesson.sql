-- v2: tie a teaching session to a lesson (used by the teaching room)
ALTER TABLE sessions ADD COLUMN lesson_id INTEGER REFERENCES lessons(id) ON DELETE SET NULL;
CREATE INDEX idx_sessions_lesson ON sessions(lesson_id);
