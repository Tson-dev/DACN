import shutil
import sys
from datetime import datetime
from pathlib import Path


BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
DATA = BASE / "data"
DB = DATA / "app.db"


def backup(path: Path) -> None:
    if not path.exists():
        return
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = DATA / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, backup_dir / f"{path.name}.{stamp}.bak")
    for suffix in ("-wal", "-shm"):
        sidecar = Path(str(path) + suffix)
        if sidecar.exists():
            shutil.copy2(sidecar, backup_dir / f"{path.name}{suffix}.{stamp}.bak")


def main() -> None:
    backup(DB)
    for path in (DB, Path(str(DB) + "-wal"), Path(str(DB) + "-shm")):
        if path.exists():
            path.unlink()

    import backend.database
    from backend.database import init_db, SessionLocal
    from backend.seed import seed_data

    init_db()
    db = SessionLocal()
    try:
        seed_data(db)
    finally:
        db.close()


if __name__ == "__main__":
    main()
