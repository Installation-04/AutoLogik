import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend import config
from backend.database import init_db
from backend.deps import current_user
from backend.engine.executor import STEP_TYPES
from backend.routers import auth, executions, hooks, stats, templates, variables, workflows
from backend.scheduler import scheduler
from backend.service import runner

log = logging.getLogger("autologik")
DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    recovered = runner.recover_interrupted()
    if recovered:
        log.warning("Marked %d interrupted execution(s) as failed", recovered)
    if config.SCHEDULER_ENABLED:
        scheduler.start()
    yield
    scheduler.stop()
    runner.shutdown()


app = FastAPI(title="AutoLogik", description="Workflow Automation Platform", version=config.VERSION, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

protected = [Depends(current_user)]
app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(workflows.router, prefix="/api/workflows", tags=["workflows"], dependencies=protected)
app.include_router(executions.router, prefix="/api/executions", tags=["executions"], dependencies=protected)
app.include_router(variables.router, prefix="/api/variables", tags=["variables"], dependencies=protected)
app.include_router(stats.router, prefix="/api/stats", tags=["stats"], dependencies=protected)
app.include_router(templates.router, prefix="/api/templates", tags=["templates"], dependencies=protected)
app.include_router(hooks.router, prefix="/api/hooks", tags=["hooks"])  # public, token-protected


@app.get("/health")
def health():
    return {"status": "ok", "version": config.VERSION}


@app.get("/api/meta", dependencies=protected)
def meta():
    return {"version": config.VERSION, "step_types": list(STEP_TYPES), "smtp_configured": bool(config.SMTP_HOST)}


if DIST.is_dir():  # single-process deployment: serve the built SPA
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            from fastapi import HTTPException

            raise HTTPException(404, "Not found")
        target = (DIST / path).resolve()
        if path and target.is_file() and DIST in target.parents:
            return FileResponse(target)
        return FileResponse(DIST / "index.html")
else:

    @app.get("/")
    def root():
        return {"message": "AutoLogik API", "version": config.VERSION, "docs": "/docs"}
