# Database Reset Backup

Back up SQLite and sidecars before recreating the application database.

## What Happened

The V2 reset script backed up `app.db`, `app.db-wal`, `app.db-shm`, and the model artifact before replacing runtime state.

## Takeaway

Use `scripts/reset_database_v2.py` for V2 schema reset. It writes timestamped backups under `data/backups/` and never silently deletes the original database.

## History
- 2026-12-06 (DACN/V2): initial reset and backup policy
