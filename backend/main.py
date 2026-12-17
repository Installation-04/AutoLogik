import logging
from contextlib import asynccontextmanager
from pathlib import Path
import sys

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend import backup, config
from backend.database import init_db
from backend.plc.ir import VENDORS
from backend.routers import ai, backups, exchange, library, references, settings, tools, update, versions

log = logging.getLogger("autologik")


def _dist() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))  # PyInstaller : dossier d'extraction
    return base / "frontend" / "dist"


DIST = _dist()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    try:
        backup.auto_backup_if_due()
    except Exception:  # noqa: BLE001 - une sauvegarde ratée ne doit jamais empêcher de démarrer
        log.exception("Sauvegarde automatique impossible")
    yield


app = FastAPI(title="AutoLogik", description="Programmation d'automates assistée par IA", version=config.VERSION, lifespan=lifespan)

# Application locale : pas de CORS ouvert, l'UI est servie par le même serveur (127.0.0.1).
app.include_router(library.router, prefix="/api", tags=["bibliothèque"])
app.include_router(exchange.router, prefix="/api", tags=["import/export"])
app.include_router(versions.router, prefix="/api", tags=["versions"])
app.include_router(references.router, prefix="/api", tags=["références"])
app.include_router(tools.router, prefix="/api", tags=["outils"])
app.include_router(ai.router, prefix="/api", tags=["ia"])
app.include_router(settings.router, prefix="/api/settings", tags=["paramètres"])
app.include_router(backups.router, prefix="/api/backups", tags=["sauvegardes"])
app.include_router(update.router, prefix="/api/update", tags=["mise à jour"])


@app.get("/health")
def health():
    return {"status": "ok", "version": config.VERSION}


@app.get("/api/meta")
def meta():
    return {"version": config.VERSION, "vendors": VENDORS, "data_dir": str(config.DATA_DIR)}


if DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            raise HTTPException(404, "Not found")
        target = (DIST / path).resolve()
        if path and target.is_file() and DIST.resolve() in target.parents:
            return FileResponse(target)
        return FileResponse(DIST / "index.html")
else:

    @app.get("/")
    def root():
        return {"message": "AutoLogik API", "version": config.VERSION, "docs": "/docs"}
