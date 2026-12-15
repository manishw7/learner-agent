# Backup and restore

## What a backup contains

A backup is a consistent copy of the SQLite database: projects, curricula, lessons, sessions, messages, diagnostic history, mistakes, flashcards and their FSRS state, review logs, memories, embeddings, simulation attempts, XP and settings.

It does **not** contain the original uploaded files in `data/uploads`. The database holds their extracted text and metadata; keep a copy of `data/uploads` if you want the originals too:

```bash
tar -czf data/backups/uploads-$(date +%Y%m%d).tar.gz -C data uploads
```

## From the app (recommended)

Settings → **Backup & restore**:

1. **Back up now** creates `data/backups/learner-YYYYMMDD-HHMMSS.db`.
2. **Verify** runs `PRAGMA integrity_check` on the file and checks it looks like a Learner Agent database.
3. **Restore** asks for confirmation. It first creates `pre-restore-*.db`, copies the chosen backup into the live database and reloads the app.

Restoring replaces current data; anything learned after the backup exists only in the safety backup.

## From the terminal

With the app stopped (simplest and safest):

```bash
./stop.sh
cp data/learner.db "data/backups/manual-$(date +%Y%m%d-%H%M%S).db"
./start.sh
```

While running, use SQLite's backup command instead of a plain copy:

```bash
sqlite3 data/learner.db ".backup 'data/backups/manual-live.db'"
```

Verify any backup:

```bash
sqlite3 data/backups/manual-live.db "PRAGMA integrity_check;"
sqlite3 data/backups/manual-live.db "select count(*) from projects;"
```

## Restore manually

```bash
./stop.sh
cp data/learner.db data/backups/pre-manual-restore.db
cp data/backups/<chosen>.db data/learner.db
rm -f data/learner.db-wal data/learner.db-shm
./start.sh
```

## Good habits

- Back up before regenerating a roadmap, deleting a project, or restoring anything.
- Keep periodic backups outside the project folder (an external drive) if losing the machine is a concern.
- Backups are plain SQLite: inspect them with any SQLite tool without the app.
