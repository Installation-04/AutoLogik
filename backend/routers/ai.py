import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.ai import generate
from backend.ai.providers import AIError
from backend.database import get_db
from backend.models import Program
from backend.plc.ir import ProgramContent
from backend.routers.settings import ai_config, load

router = APIRouter()


class GenerateIn(BaseModel):
    prompt: str = Field(min_length=3, max_length=20_000)
    content: ProgramContent | None = None   # état courant de l'éditeur (peut contenir des modifications non sauvegardées)
    spec: str | None = None
    scope: Literal["program", "routine", "aoi"] = "program"   # ce que l'IA doit produire : tout le programme, une routine ou une AOI
    target: str = Field(default="", max_length=80)             # nom de la routine/AOI à réécrire (vide = en créer une nouvelle)


# endpoint synchrone : FastAPI l'exécute dans un thread, donc l'attente du modèle ne bloque pas le serveur
@router.post("/programs/{pid}/generate")
def generate_program(pid: str, data: GenerateIn, db: Session = Depends(get_db)):
    p = db.get(Program, pid)
    if not p:
        raise HTTPException(404, "Programme introuvable")
    settings = load(db)
    current = data.content or ProgramContent.model_validate(json.loads(p.content))
    history = [{"role": m["role"], "content": m["content"]} for m in json.loads(p.chat) if m.get("role") in ("user", "assistant") and m.get("content")]
    try:
        return generate.run(ai_config(db), p.vendor, current, history, data.prompt,
                            spec=data.spec if data.spec is not None else p.spec, conventions=settings["ai_conventions"], scope=data.scope, target=data.target,
                       platform=" ".join(x for x in (p.plc_model, p.plc_version) if x.strip()))
    except AIError as exc:
        raise HTTPException(502, str(exc)) from exc
