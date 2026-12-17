import json
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend import docs
from backend.ai import generate, review
from backend.ai.providers import AIError
from backend.database import get_db
from backend.models import FormatRef, Program
from backend.plc import analysis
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
                       platform=_platform(p, db))
    except AIError as exc:
        raise HTTPException(502, str(exc)) from exc


def _platform(p: Program, db: Session | None = None) -> str:
    base = " ".join(x for x in (p.plc_model, p.plc_version) if x.strip())
    r = db.get(FormatRef, p.format_ref) if db is not None and p.format_ref else None
    if r:
        base += "\nRéférence de format (extraite d'un fichier réel exporté par le logiciel cible ; sers-t'en pour les conventions de noms et de types, sans recopier de XML) :\n" + json.loads(r.analysis).get("summary", "")
    return base


class AnalyzeIn(BaseModel):
    content: ProgramContent | None = None     # état courant de l'éditeur
    spec: str | None = None
    ai: bool = False                          # ajoute la revue par IA (envoie le programme au fournisseur configuré)
    focus: Literal["general", "explain", "safety", "optimize"] = "general"


@router.post("/programs/{pid}/analyze")
def analyze_program(pid: str, data: AnalyzeIn, db: Session = Depends(get_db)):
    """Analyse statique (références croisées, constats, statistiques) + revue IA optionnelle."""
    p = db.get(Program, pid)
    if not p:
        raise HTTPException(404, "Programme introuvable")
    content = data.content or ProgramContent.model_validate(json.loads(p.content))
    out = analysis.analyze(p.vendor, content)
    out["review"] = None
    if data.ai:
        try:
            out["review"] = review.review(ai_config(db), p.vendor, content, data.spec if data.spec is not None else p.spec, _platform(p, db), data.focus, out)
        except AIError as exc:
            raise HTTPException(502, str(exc)) from exc
    return out


@router.post("/documents/extract")
def extract_document(file: UploadFile = File(...)):
    """Extrait le texte d'un devis / cahier des charges (PDF, DOCX, XLSX, TXT…). Rien n'est conservé sur le serveur."""
    data = file.file.read(docs.MAX_BYTES + 1)
    try:
        return docs.extract(file.filename or "document", data)
    except docs.DocError as exc:
        raise HTTPException(422, str(exc)) from exc


class QuoteIn(BaseModel):
    text: str | None = Field(default=None, max_length=300_000)   # défaut : le cahier des charges enregistré


@router.post("/programs/{pid}/quote/analyze")
def analyze_quote(pid: str, data: QuoteIn, db: Session = Depends(get_db)):
    p = db.get(Program, pid)
    if not p:
        raise HTTPException(404, "Programme introuvable")
    try:
        return review.analyze_quote(ai_config(db), p.vendor, data.text if data.text is not None else p.spec, _platform(p, db))
    except AIError as exc:
        raise HTTPException(502, str(exc)) from exc


class AttachmentIn(BaseModel):
    name: str = Field(default="document", max_length=200)
    text: str = Field(default="", max_length=300_000)


class BriefIn(BaseModel):
    prompt: str = Field(default="", max_length=20_000)
    scope: str = "program"
    target: str = ""
    content: ProgramContent | None = None
    spec: str | None = None
    attachments: list[AttachmentIn] = Field(default_factory=list, max_length=8)


@router.post("/programs/{pid}/brief")
def structure_request(pid: str, data: BriefIn, db: Session = Depends(get_db)):
    """Met la demande en forme (sections claires : objectif, plateforme, portée, documents, contraintes, livrable, points à confirmer). Sans appel à l'IA."""
    from backend.ai import brief
    p = db.get(Program, pid)
    if not p:
        raise HTTPException(404, "Programme introuvable")
    r = db.get(FormatRef, p.format_ref) if p.format_ref else None
    return brief.build(p.vendor, data.prompt, platform=" ".join(x for x in (p.plc_model, p.plc_version) if x.strip()), scope=data.scope, target=data.target,
                       spec=data.spec if data.spec is not None else p.spec, conventions=load(db)["ai_conventions"],
                       content=data.content or ProgramContent.model_validate(json.loads(p.content)),
                       attachments=[a.model_dump() for a in data.attachments], reference=json.loads(r.analysis).get("summary", "") if r else "")
