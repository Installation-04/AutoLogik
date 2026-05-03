from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.database import engine, Base
from backend.routers import workflows, executions

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="AutoLogik",
    description="Workflow Automation Platform",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000", "http://localhost:4173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(workflows.router, prefix="/api/workflows", tags=["workflows"])
app.include_router(executions.router, prefix="/api/executions", tags=["executions"])


@app.get("/")
def root():
    return {"message": "AutoLogik API", "version": "1.0.0"}


@app.get("/health")
def health():
    return {"status": "ok"}
