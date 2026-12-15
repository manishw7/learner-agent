# Backup and restore

## What a backup contains

A backup is one `.zip` archive in `data/backups/`:

```
manifest.json       format version, app/schema version, timestamp, counts, SHA-256 checksums
learner.db          consistent SQLite snapshot (taken with SQLite's online backup API, WAL-safe)
uploads/<file>      every original uploaded document
```

Included: projects, curricula, lessons, sessions and messages, diagnostics, mistakes, flashcards and FSRS state, review logs, memories and embeddings, notes, simulations, attempts, XP, settings, and the raw uploaded files.

Excluded by design (reproducible installation artifacts): `.venv`, `node_modules`, the built frontend, Ollama model weights, logs, and Playwright artifacts.

A backup contains personal learning data. Treat it as private; files are written with `0600` permissions.

## From the app (recommended)

Settings → **Backup & restore**:

1. **Back up now** creates `learner-YYYYMMDD-HHMMSS-mmm-xxxxxx.zip`. The number of kept `learner-*` backups is controlled by the retention field (default 10). `pre-restore-*` backups are never rotated automatically.
2. **Verify** checks the manifest, every SHA-256 checksum, the SQLite integrity, and that the archive contains a Learner Agent database.
3. **Restore** asks for confirmation. Before restoring it:
   - re-verifies the archive;
   - refuses archives with unsafe paths, symlinks, unexpected files, bad checksums, a damaged database, or a newer schema;
   - writes a `pre-restore-*.zip` safety backup of the current state;
   - restores the database and replaces `data/uploads` with the archived files;
   - migrates the restored database forward if it is older;
   - reloads the app.

Anything learned after the chosen backup exists only in the safety backup. Do restores while the app is idle.

## From the terminal

With the app stopped:

```bash
./stop.sh
sqlite3 data/learner.db ".backup 'data/backups/manual.db'"
# keep a copy of uploads too
tar -czf data/backups/manual-uploads.tar.gz -C data uploads
./start.sh
```

Verify a database backup:

```bash
sqlite3 data/backups/manual.db "PRAGMA integrity_check;"
sqlite3 data/backups/manual.db "select count(*) from projects;"
```

Manual restore:

```bash
./stop.sh
cp data/learner.db data/backups/pre-manual-restore.db
cp data/backups/manual.db data/learner.db
rm -f data/learner.db-wal data/learner.db-shm
./start.sh
```

## Legacy backups

Backups made by the first iteration are plain `.db` files. They are still listed, verifiable and restorable (database only; they contain no uploads).

## Rotation and deletion

- Automatic rotation applies to `learner-*.zip` only, keeping the newest N (setting `backup_retention`, default 10).
- Individual backups can be deleted from Settings (with confirmation) or with `DELETE /api/settings/backups/{filename}?confirm=true`.
- Keep occasional copies outside this machine if loss of the laptop is a concern.
