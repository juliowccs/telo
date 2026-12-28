import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Optional

import paths

BACKUP_FILES = (
    ("promos.db", paths.DB_PATH),
    (".env", paths.ENV_FILE),
    ("monitor_session.session", paths.SESSION_FILE),
    ("rules.json", paths.DATA_DIR / "rules.json"),
)


def export_backup(dest_path: Optional[Path] = None) -> Path:
    """Create a zip backup containing promos.db (safe hot backup), .env and session."""
    if dest_path is None:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        dest_path = paths.DATA_DIR / f"telo-backup-{stamp}.zip"
    else:
        dest_path = Path(dest_path)

    dest_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_db = Path(tmpdir) / "promos.db"
        with zipfile.ZipFile(dest_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            if paths.DB_PATH.exists():
                src = sqlite3.connect(paths.DB_PATH)
                dst = sqlite3.connect(tmp_db)
                try:
                    src.backup(dst)
                finally:
                    dst.close()
                    src.close()
                zf.write(tmp_db, arcname="promos.db")

            for arcname, file_path in BACKUP_FILES[1:]:
                if file_path.exists():
                    zf.write(file_path, arcname=arcname)

    return dest_path


def import_backup(zip_path: Path) -> list[str]:
    """Restore Telo data files from a backup zip into DATA_DIR.

    Stop the monitor before calling this to avoid SQLite/Telethon locks.
    Returns the list of restored filenames.
    """
    zip_path = Path(zip_path)
    if not zip_path.exists():
        raise FileNotFoundError(f"Backup não encontrado: {zip_path}")

    allowed = {arcname: target for arcname, target in BACKUP_FILES}
    restored: list[str] = []

    with tempfile.TemporaryDirectory() as tmpdir:
        with zipfile.ZipFile(zip_path, "r") as zf:
            for member in zf.namelist():
                if member not in allowed:
                    continue
                target = allowed[member]
                target.parent.mkdir(parents=True, exist_ok=True)
                extracted = Path(zf.extract(member, path=tmpdir))
                shutil.copy2(extracted, target)
                restored.append(member)

    return restored
