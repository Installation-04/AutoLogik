from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from backend import docs
from backend.plc import iolist, refactor
from backend.plc.ir import ProgramContent

router = APIRouter()


@router.post("/tags/import")
def import_io_list(file: UploadFile = File(...)):
    """Lit une liste d'E/S (CSV/XLSX) et renvoie les tags détectés ; le client choisit ensuite de les fusionner (rien n'est écrit ici)."""
    data = file.file.read(docs.MAX_BYTES + 1)
    try:
        return iolist.parse(file.filename or "io.csv", data)
    except docs.DocError as exc:
        raise HTTPException(422, str(exc)) from exc


class RenameIn(BaseModel):
    content: ProgramContent
    old: str = Field(min_length=1, max_length=80)
    new: str = Field(min_length=1, max_length=80)


@router.post("/refactor/rename-tag")
def rename_tag(data: RenameIn):
    """Renomme un tag partout (liste de tags + code des routines). Sans effet de bord : renvoie le contenu modifié."""
    try:
        content, info = refactor.rename_tag(data.content, data.old, data.new)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"content": content.model_dump(), **info}


class SimIn(BaseModel):
    content: ProgramContent
    state: dict | None = None
    forced: dict[str, bool | int | float] = Field(default_factory=dict)
    dt_ms: int = Field(default=100, ge=1, le=5000)
    scans: int = Field(default=1, ge=0, le=100)
    set: dict[str, bool | int | float] = Field(default_factory=dict)   # écritures ponctuelles (ex. entrée basculée)


@router.post("/simulate")
def simulate(data: SimIn):
    """Fait avancer le simulateur de ladder de `scans` balayages (sans état serveur : l'état est renvoyé au client)."""
    from backend.plc.sim import Simulator
    sim = Simulator(data.content, data.state, data.forced)
    for k, v in data.set.items():
        sim.state[k.lower()] = v
    for _ in range(data.scans):
        sim.scan(data.dt_ms)
    if data.scans == 0:
        sim.scan(0)
    return {"state": sim.state, "trace": sim.trace(), "watch": sim.watch(), "warnings": sim.warnings}


class ScenarioIn(BaseModel):
    content: ProgramContent
    script: str = Field(max_length=20000)
    step_ms: int = Field(default=50, ge=1, le=1000)


@router.post("/simulate/scenario")
def simulate_scenario(data: ScenarioIn):
    """Rejoue un scénario (set / wait / expect) sur le ladder et renvoie réussites, échecs et chronogramme."""
    from backend.plc import scenario
    return scenario.run(data.content, data.script, data.step_ms)
