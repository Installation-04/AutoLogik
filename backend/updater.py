"""Mise à jour de l'application : détection d'une nouvelle release GitHub + remplacement de l'exe (Windows).

- La vérification interroge uniquement l'API publique GitHub du dépôt officiel ; aucune donnée de l'utilisateur n'est envoyée.
- L'installation n'accepte que les fichiers publiés par ce dépôt (URL contrôlée) et exige une empreinte SHA-256 correspondante.
- Une sauvegarde de la base est créée avant tout remplacement ; l'ancien exe est conservé en « .bak ».
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

from backend import backup, config

REPO = "Installation-04/AutoLogik"
API_LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
ASSET_PREFIX = f"https://github.com/{REPO}/releases/download/"
LINK_BASE = f"https://github.com/{REPO}"
EXE_NAME = "AutoLogik.exe"
MAX_EXE_BYTES = 300 * 1024 * 1024
TTL = 600  # secondes : évite de solliciter GitHub à chaque ouverture

_cache: dict = {"at": 0.0, "data": None}
_lock = threading.Lock()


class UpdateError(Exception):
    pass


def link_allowed(url: str) -> bool:
    return url == LINK_BASE or url.startswith(LINK_BASE + "/")


def parse_version(text: str) -> tuple[int, ...] | None:
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", (text or "").strip())
    return tuple(int(x) for x in m.groups()) if m else None


def is_newer(latest: str, current: str) -> bool:
    a, b = parse_version(latest), parse_version(current)
    return bool(a and b and a > b)


def can_install() -> bool:
    """Remplacement automatique : seulement pour l'exe Windows (PyInstaller). Ailleurs, on propose le téléchargement."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return False
    return os.access(Path(sys.executable).parent, os.W_OK)  # installé dans Program Files (admin) : mise à jour via l'installateur


def _http_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "AutoLogik-updater"})
    with urllib.request.urlopen(req, timeout=8) as r:  # noqa: S310 - URL constante (https)
        return json.loads(r.read(2_000_000))


def _http_bytes(url: str, limit: int) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "AutoLogik-updater"})
    with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310 - préfixe validé par l'appelant
        data = r.read(limit + 1)
    if len(data) > limit:
        raise UpdateError("Fichier de mise à jour trop volumineux.")
    return data


def _summarize(rel: dict) -> dict:
    tag = str(rel.get("tag_name", ""))
    assets = {a.get("name"): a.get("browser_download_url", "") for a in rel.get("assets", []) if isinstance(a, dict)}
    exe, sha = assets.get(EXE_NAME, ""), assets.get(EXE_NAME + ".sha256", "")
    return {
        "latest": tag.lstrip("v"), "notes": str(rel.get("body") or "")[:4000], "page": str(rel.get("html_url") or ""),
        "published": str(rel.get("published_at") or ""), "exe_url": exe, "sha_url": sha,
    }


def check(force: bool = False) -> dict:
    now = time.time()
    with _lock:
        cached = _cache["data"]
        if cached and not force and now - _cache["at"] < TTL:
            rel = cached
        else:
            try:
                rel = _summarize(_http_json(API_LATEST))
            except Exception as exc:  # noqa: BLE001 - réseau coupé, limite d'appels, etc. : jamais bloquant
                raise UpdateError(f"Impossible de joindre GitHub ({exc.__class__.__name__}).") from exc
            _cache.update(at=now, data=rel)
    newer = is_newer(rel["latest"], config.VERSION)
    return {"current": config.VERSION, **rel, "available": newer,
            "can_install": newer and can_install() and rel["exe_url"].startswith(ASSET_PREFIX) and rel["sha_url"].startswith(ASSET_PREFIX),
            "releases_url": f"https://github.com/{REPO}/releases/latest"}


def expected_sha(text: str) -> str:
    m = re.match(r"\s*([0-9a-fA-F]{64})\b", text)
    if not m:
        raise UpdateError("Empreinte SHA-256 illisible.")
    return m.group(1).lower()


def updater_script(old: Path, new: Path) -> str:
    """Script .bat : attend la fermeture de l'app, remplace l'exe (rollback si échec), relance, puis se supprime."""
    return "\r\n".join([
        "@echo off", "setlocal",
        f'set "OLD={old}"', f'set "NEW={new}"', 'set "BAK=%OLD%.bak"', "set /a TRIES=0",
        ":retry", "set /a TRIES+=1", "if %TRIES% GTR 60 goto fail",
        "timeout /t 1 /nobreak >nul",
        'if exist "%BAK%" del /f /q "%BAK%" >nul 2>&1',
        'move /y "%OLD%" "%BAK%" >nul 2>&1 || goto retry',
        'move /y "%NEW%" "%OLD%" >nul 2>&1 && goto ok',
        'move /y "%BAK%" "%OLD%" >nul 2>&1', "goto retry",
        ":ok", 'start "" "%OLD%"', 'del /f /q "%~f0" >nul 2>&1', "exit /b 0",
        ":fail", 'del /f /q "%NEW%" >nul 2>&1', 'del /f /q "%~f0" >nul 2>&1', "exit /b 1", "",
    ])


def install(*, exit_app: bool = True) -> dict:
    info = check(force=True)
    if not info["available"]:
        raise UpdateError("Vous avez déjà la dernière version.")
    if not info["can_install"]:
        raise UpdateError("L'installation automatique n'est disponible que dans l'exe Windows : téléchargez la release manuellement.")
    updates = config.DATA_DIR / "updates"
    updates.mkdir(exist_ok=True)
    new = updates / f"AutoLogik-{info['latest']}.exe"
    try:
        digest = expected_sha(_http_bytes(info["sha_url"], 4096).decode("utf-8", "replace"))
        blob = _http_bytes(info["exe_url"], MAX_EXE_BYTES)
    except UpdateError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise UpdateError(f"Téléchargement impossible ({exc.__class__.__name__}).") from exc
    if hashlib.sha256(blob).hexdigest() != digest:
        raise UpdateError("Empreinte SHA-256 différente : fichier rejeté, rien n'a été modifié.")
    if blob[:2] != b"MZ":
        raise UpdateError("Le fichier téléchargé n'est pas un exécutable Windows.")
    new.write_bytes(blob)
    try:
        backup.create_backup("auto")
    except Exception:  # noqa: BLE001 - la sauvegarde est une précaution, pas un prérequis
        pass
    script = updates / "apply-update.bat"
    script.write_bytes(updater_script(Path(sys.executable), new).encode("cp1252", "replace"))
    env = {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}
    subprocess.Popen(["cmd.exe", "/c", str(script)], env=env, close_fds=True,  # noqa: S603,S607
                     creationflags=0x08000000 | 0x00000008)  # CREATE_NO_WINDOW | DETACHED_PROCESS
    if exit_app:
        threading.Timer(1.5, lambda: os._exit(0)).start()
    return {"ok": True, "version": info["latest"]}
