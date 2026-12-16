"""Sauvegarde / restauration : archive .zip contenant un instantané SQLite cohérent + manifeste.

Les clés API ne sont jamais incluses dans une sauvegarde, et une restauration ne touche pas aux paramètres.
"""
import io
import json
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from backend import config

TABLES = ("folders", "programs")


def _snapshot(dest: Path) -> dict:
    src = sqlite3.connect(config.DB_PATH)
    dst = sqlite3.connect(dest)
    try:
        src.backup(dst)  # copie cohérente même pendant des écritures
        dst.execute("DELETE FROM settings")  # jamais de secrets dans une sauvegarde
        dst.commit()
        dst.execute("VACUUM")
        counts = {t: dst.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in TABLES}
    finally:
        src.close()
        dst.close()
    return counts


def create_backup(kind: str = "manual") -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = config.BACKUP_DIR / f"autologik-{kind}-{stamp}.zip"
    with tempfile.TemporaryDirectory() as tmp:
        db_copy = Path(tmp) / "autologik.db"
        counts = _snapshot(db_copy)
        manifest = {"app": "AutoLogik", "version": config.VERSION, "created": datetime.now(timezone.utc).isoformat(),
                    "kind": kind, "counts": counts}
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(db_copy, "autologik.db")
            z.writestr("manifest.json", json.dumps(manifest, indent=2))
    return out


def list_backups() -> list[dict]:
    items = []
    for f in sorted(config.BACKUP_DIR.glob("autologik-*.zip"), reverse=True):
        st = f.stat()
        items.append({"name": f.name, "size": st.st_size, "created": datetime.fromtimestamp(st.st_mtime).isoformat(),
                      "kind": "auto" if "-auto-" in f.name else "pre-restore" if "-pre-restore-" in f.name else "manual"})
    return items


def prune_auto(keep: int) -> None:
    for old in sorted(config.BACKUP_DIR.glob("autologik-auto-*.zip"), reverse=True)[keep:]:
        old.unlink(missing_ok=True)


def auto_backup_if_due(max_age_hours: float = 20) -> Path | None:
    recent = [f for f in config.BACKUP_DIR.glob("autologik-auto-*.zip")
              if datetime.now().timestamp() - f.stat().st_mtime < max_age_hours * 3600]
    if recent or not config.DB_PATH.exists():
        return None
    path = create_backup("auto")
    prune_auto(config.AUTO_BACKUP_KEEP)
    return path


def read_archive(data: bytes) -> tuple[dict, Path]:
    """Valide l'archive et retourne (manifeste, chemin d'une base temporaire). Lève ValueError si invalide."""
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        names = set(z.namelist())
        if names != {"autologik.db", "manifest.json"} and not {"autologik.db", "manifest.json"} <= names:
            raise ValueError("Archive invalide : ce n'est pas une sauvegarde AutoLogik.")
        manifest = json.loads(z.read("manifest.json"))
        if manifest.get("app") != "AutoLogik":
            raise ValueError("Archive invalide : manifeste inconnu.")
        info = z.getinfo("autologik.db")
        if info.file_size > 2_000_000_000:
            raise ValueError("Base trop volumineuse.")
        tmp = Path(tempfile.mkdtemp()) / "restore.db"
        with z.open("autologik.db") as src, open(tmp, "wb") as dst:
            shutil.copyfileobj(src, dst)
    except zipfile.BadZipFile as exc:
        raise ValueError("Fichier ZIP invalide.") from exc
    con = sqlite3.connect(tmp)
    try:
        if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("La base de la sauvegarde est corrompue.")
        have = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not set(TABLES) <= have:
            raise ValueError("La sauvegarde ne contient pas les tables attendues.")
    except sqlite3.DatabaseError as exc:
        raise ValueError("La base de la sauvegarde est illisible.") from exc
    finally:
        con.close()
    return manifest, tmp


def restore_from_db(db_file: Path) -> dict:
    """Remplace dossiers + programmes par ceux de la sauvegarde. Une copie « pre-restore » est faite avant."""
    safety = create_backup("pre-restore")
    src = sqlite3.connect(db_file)
    dst = sqlite3.connect(config.DB_PATH, timeout=10)
    try:
        dst.execute("PRAGMA foreign_keys=OFF")
        dst.execute("BEGIN")
        for t in ("program_versions", "programs", "folders"):
            dst.execute(f"DELETE FROM {t}")
        for t in TABLES:
            cols = [r[1] for r in dst.execute(f"PRAGMA table_info({t})")]
            have = {r[1] for r in src.execute(f"PRAGMA table_info({t})")}
            use = [c for c in cols if c in have]
            rows = src.execute(f"SELECT {','.join(use)} FROM {t}").fetchall()
            dst.executemany(f"INSERT INTO {t} ({','.join(use)}) VALUES ({','.join('?' * len(use))})", rows)
        if src.execute("SELECT 1 FROM sqlite_master WHERE name='program_versions'").fetchone():   # absent des sauvegardes d'avant l'historique
            cols = [r[1] for r in dst.execute("PRAGMA table_info(program_versions)")]
            have = {r[1] for r in src.execute("PRAGMA table_info(program_versions)")}
            use = [c for c in cols if c in have]
            rows = src.execute(f"SELECT {','.join(use)} FROM program_versions").fetchall()
            dst.executemany(f"INSERT INTO program_versions ({','.join(use)}) VALUES ({','.join('?' * len(use))})", rows)
        dst.commit()
        counts = {t: dst.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in TABLES}
    except Exception:
        dst.rollback()
        raise
    finally:
        src.close()
        dst.close()
    return {"restored": counts, "safety_backup": safety.name}
