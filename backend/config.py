"""Chemins et configuration locale. Tout est stocké dans un dossier utilisateur (jamais dans le cloud)."""
import os
import sys
from pathlib import Path

VERSION = "3.0.0"


def data_dir() -> Path:
    override = os.getenv("AUTOLOGIK_DATA_DIR")
    if override:
        path = Path(override)
    elif sys.platform == "win32":
        path = Path(os.getenv("APPDATA", str(Path.home()))) / "AutoLogik"
    else:
        path = Path(os.getenv("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))) / "autologik"
    path.mkdir(parents=True, exist_ok=True)
    return path


DATA_DIR = data_dir()
DB_PATH = DATA_DIR / "autologik.db"
BACKUP_DIR = DATA_DIR / "backups"
BACKUP_DIR.mkdir(exist_ok=True)
DATABASE_URL = f"sqlite:///{DB_PATH.as_posix()}"
AUTO_BACKUP_KEEP = int(os.getenv("AUTOLOGIK_AUTO_BACKUPS", "10"))
