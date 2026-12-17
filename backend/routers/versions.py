import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Program, ProgramVersion
from backend.plc import diff
from backend.plc.ir import ProgramContent

router = APIRouter()
MAX_AUTO = 30   # au-delà, les plus anciens instantanés automatiques sont supprimés (les nommés par l'utilisateur sont gardés)


def _prog(db: Session, pid: str) -> Program:
    p = db.get(Program, pid)
    if not p:
        raise HTTPException(404, "Programme introuvable")
    return p


def _ver(db: Session, vid: str) -> ProgramVersion:
    v = db.get(ProgramVersion, vid)
    if not v:
        raise HTTPException(404, "Version introuvable")
    return v


def _snapshot(db: Session, p: Program, label: str, auto: bool, content: str | None = None) -> ProgramVersion:
    v = ProgramVersion(program_id=p.id, label=label.strip()[:120], auto=auto, content=content if content is not None else p.content)
    db.add(v)
    db.flush()
    autos = db.scalars(select(ProgramVersion).where(ProgramVersion.program_id == p.id, ProgramVersion.auto.is_(True)).order_by(ProgramVersion.created_at.desc(), ProgramVersion.id)).all()
    for old in autos[MAX_AUTO:]:
        db.delete(old)
    db.commit()
    return v


def _out(v: ProgramVersion) -> dict:
    c = json.loads(v.content)
    return {"id": v.id, "label": v.label, "auto": v.auto, "created_at": v.created_at.isoformat() + "Z",
            "tags": len(c.get("tags", [])), "routines": len(c.get("routines", [])), "aois": len(c.get("aois", []))}


class VersionIn(BaseModel):
    label: str = Field(default="", max_length=120)
    auto: bool = False
    content: ProgramContent | None = None   # état de l'éditeur (peut contenir des modifs non enregistrées) ; défaut : version enregistrée


@router.get("/programs/{pid}/versions")
def list_versions(pid: str, db: Session = Depends(get_db)):
    _prog(db, pid)
    rows = db.scalars(select(ProgramVersion).where(ProgramVersion.program_id == pid).order_by(ProgramVersion.created_at.desc(), ProgramVersion.id)).all()
    return [_out(v) for v in rows]


@router.post("/programs/{pid}/versions", status_code=201)
def create_version(pid: str, data: VersionIn, db: Session = Depends(get_db)):
    p = _prog(db, pid)
    content = data.content.model_dump_json() if data.content else None
    return _out(_snapshot(db, p, data.label or ("Instantané automatique" if data.auto else "Version"), data.auto, content))


@router.get("/versions/{vid}/diff")
def diff_version(vid: str, against: str = "current", db: Session = Depends(get_db)):
    """Compare la version à l'état actuel du programme (against=current) ou à une autre version (against=<id>)."""
    v = _ver(db, vid)
    other = db.get(Program, v.program_id).content if against == "current" else _ver(db, against).content
    return diff.compare(ProgramContent.model_validate(json.loads(v.content)), ProgramContent.model_validate(json.loads(other)))


@router.post("/versions/{vid}/restore")
def restore_version(vid: str, db: Session = Depends(get_db)):
    v = _ver(db, vid)
    p = _prog(db, v.program_id)
    if p.content != v.content:
        _snapshot(db, p, "Avant restauration", True)
    p.content = v.content
    db.commit()
    return {"content": json.loads(p.content)}


@router.delete("/versions/{vid}", status_code=204)
def delete_version(vid: str, db: Session = Depends(get_db)):
    db.delete(_ver(db, vid))
    db.commit()
