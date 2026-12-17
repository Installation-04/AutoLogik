"""Chemins et configuration locale. Tout est stocké dans un dossier utilisateur (jamais dans le cloud)."""
import os
import sys
from pathlib import Path

VERSION = "3.1.0"


PORTABLE_MARKER = "portable.txt"


def portable_dir() -> Path | None:
    """Mode portable : si « portable.txt » est à côté de l'exe, les données vont dans le dossier « data » voisin (clé USB, poste partagé)."""
    if not getattr(sys, "frozen", False):
        return None
    here = Path(sys.executable).resolve().parent
    return here / "data" if (here / PORTABLE_MARKER).is_file() else None


def data_dir() -> Path:
    override = os.getenv("AUTOLOGIK_DATA_DIR")
    portable = portable_dir()
    if override:
        path = Path(override)
    elif portable:
        path = portable
    elif sys.platform == "win32":
        path = Path(os.getenv("APPDATA", str(Path.home()))) / "AutoLogik"
    else:
        path = Path(os.getenv("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))) / "autologik"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        if not portable or override:
            raise
        # dossier de l'exe en lecture seule : repli sur le dossier utilisateur
        path = Path(os.getenv("APPDATA", str(Path.home()))) / "AutoLogik"
        path.mkdir(parents=True, exist_ok=True)
    return path


DATA_DIR = data_dir()
DB_PATH = DATA_DIR / "autologik.db"
BACKUP_DIR = DATA_DIR / "backups"
BACKUP_DIR.mkdir(exist_ok=True)
DATABASE_URL = f"sqlite:///{DB_PATH.as_posix()}"
AUTO_BACKUP_KEEP = int(os.getenv("AUTOLOGIK_AUTO_BACKUPS", "10"))
