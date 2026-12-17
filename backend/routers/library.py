"""Arborescence (dossiers + programmes), CRUD des programmes, exemples."""
import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Folder, Program, utcnow
from backend.plc import fbd, ladder
from backend.plc.ir import AOI, Issue, ProgramContent, Vendor
from backend.plc.validate import validate
from backend.samples import SAMPLES

router = APIRouter()


def _prog_out(p: Program, full: bool = True) -> dict:
    base = {"id": p.id, "folder_id": p.folder_id, "name": p.name, "vendor": p.vendor, "description": p.description,
            "plc_model": p.plc_model, "plc_version": p.plc_version, "format_ref": p.format_ref, "updated_at": p.updated_at.isoformat() + "Z"}
    if full:
        base |= {"spec": p.spec, "content": ProgramContent.model_validate(json.loads(p.content)).model_dump(),  # complète les champs absents des anciens enregistrements
                  "chat": json.loads(p.chat),
                 "created_at": p.created_at.isoformat() + "Z"}
    return base


def _folder_out(f: Folder) -> dict:
    return {"id": f.id, "parent_id": f.parent_id, "name": f.name}


@router.get("/tree")
def tree(db: Session = Depends(get_db)):
    return {"folders": [_folder_out(f) for f in db.query(Folder).order_by(Folder.name).all()],
            "programs": [_prog_out(p, full=False) for p in db.query(Program).order_by(Program.name).all()]}


class FolderIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    parent_id: str | None = None


@router.post("/folders", status_code=201)
def create_folder(data: FolderIn, db: Session = Depends(get_db)):
    if data.parent_id and not db.get(Folder, data.parent_id):
        raise HTTPException(404, "Dossier parent introuvable")
    f = Folder(name=data.name.strip(), parent_id=data.parent_id)
    db.add(f)
    db.commit()
    return _folder_out(f)


class FolderPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    parent_id: str | None = None
    move: bool = False  # vrai = appliquer parent_id (même s'il est null = racine)


def _descendants(db: Session, folder_id: str) -> set[str]:
    out, stack = set(), [folder_id]
    while stack:
        cur = stack.pop()
        for (cid,) in db.query(Folder.id).filter(Folder.parent_id == cur):
            if cid not in out:
                out.add(cid)
                stack.append(cid)
    return out


@router.patch("/folders/{folder_id}")
def patch_folder(folder_id: str, data: FolderPatch, db: Session = Depends(get_db)):
    f = db.get(Folder, folder_id)
    if not f:
        raise HTTPException(404, "Dossier introuvable")
    if data.name:
        f.name = data.name.strip()
    if data.move:
        if data.parent_id and (data.parent_id == f.id or data.parent_id in _descendants(db, f.id)):
            raise HTTPException(400, "Impossible de déplacer un dossier dans lui-même.")
        if data.parent_id and not db.get(Folder, data.parent_id):
            raise HTTPException(404, "Dossier cible introuvable")
        f.parent_id = data.parent_id
    db.commit()
    return _folder_out(f)


@router.delete("/folders/{folder_id}", status_code=204)
def delete_folder(folder_id: str, db: Session = Depends(get_db)):
    f = db.get(Folder, folder_id)
    if not f:
        raise HTTPException(404, "Dossier introuvable")
    ids = {folder_id} | _descendants(db, folder_id)  # suppression explicite (ne pas dépendre des FK SQLite)
    db.query(Program).filter(Program.folder_id.in_(ids)).delete(synchronize_session=False)
    db.query(Folder).filter(Folder.id.in_(ids)).delete(synchronize_session=False)
    db.commit()


class ProgramIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    vendor: Vendor = "rockwell"
    folder_id: str | None = None
    description: str = ""
    spec: str = ""
    plc_model: str = Field(default="", max_length=60)
    plc_version: str = Field(default="", max_length=30)
    content: ProgramContent = ProgramContent()


@router.post("/programs", status_code=201)
def create_program(data: ProgramIn, db: Session = Depends(get_db)):
    if data.folder_id and not db.get(Folder, data.folder_id):
        raise HTTPException(404, "Dossier introuvable")
    p = Program(name=data.name.strip(), vendor=data.vendor, folder_id=data.folder_id, description=data.description,
                spec=data.spec, plc_model=data.plc_model.strip(), plc_version=data.plc_version.strip(), content=data.content.model_dump_json())
    db.add(p)
    db.commit()
    return _prog_out(p)


def _get(db: Session, pid: str) -> Program:
    p = db.get(Program, pid)
    if not p:
        raise HTTPException(404, "Programme introuvable")
    return p


@router.get("/programs/{pid}")
def get_program(pid: str, db: Session = Depends(get_db)):
    return _prog_out(_get(db, pid))


class ProgramPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    vendor: Vendor | None = None
    description: str | None = None
    spec: str | None = None
    plc_model: str | None = Field(default=None, max_length=60)
    plc_version: str | None = Field(default=None, max_length=30)
    format_ref: str | None = Field(default=None, max_length=32)
    content: ProgramContent | None = None
    chat: list[dict] | None = None
    folder_id: str | None = None
    move: bool = False


@router.patch("/programs/{pid}")
def patch_program(pid: str, data: ProgramPatch, db: Session = Depends(get_db)):
    p = _get(db, pid)
    for f in ("name", "vendor", "description", "spec", "plc_model", "plc_version", "format_ref"):
        v = getattr(data, f)
        if v is not None:
            setattr(p, f, v.strip() if f in ("name", "plc_model", "plc_version", "format_ref") else v)
    if data.content is not None:
        p.content = data.content.model_dump_json()
    if data.chat is not None:
        p.chat = json.dumps(data.chat[-60:], ensure_ascii=False)
    if data.move:
        if data.folder_id and not db.get(Folder, data.folder_id):
            raise HTTPException(404, "Dossier cible introuvable")
        p.folder_id = data.folder_id
    p.updated_at = utcnow()
    db.commit()
    return _prog_out(p)


@router.delete("/programs/{pid}", status_code=204)
def delete_program(pid: str, db: Session = Depends(get_db)):
    db.delete(_get(db, pid))
    db.commit()


@router.post("/programs/{pid}/duplicate", status_code=201)
def duplicate_program(pid: str, db: Session = Depends(get_db)):
    src = _get(db, pid)
    p = Program(name=f"{src.name} (copie)", vendor=src.vendor, folder_id=src.folder_id, description=src.description,
                spec=src.spec, plc_model=src.plc_model, plc_version=src.plc_version, format_ref=src.format_ref, content=src.content)
    db.add(p)
    db.commit()
    return _prog_out(p)


class ValidateIn(BaseModel):
    vendor: Vendor
    content: ProgramContent


@router.post("/validate")
def validate_content(data: ValidateIn) -> list[Issue]:
    return validate(data.vendor, data.content)


class LadderIn(BaseModel):
    code: str = Field(max_length=200_000)


@router.post("/ladder")
def parse_ladder(data: LadderIn):
    return {"rungs": ladder.parse_routine(data.code)}


class FbdIn(BaseModel):
    code: str = Field(max_length=200_000)
    aois: list[AOI] = []


@router.post("/fbd")
def parse_fbd(data: FbdIn):
    return fbd.parse(data.code, data.aois).dump()


@router.post("/samples", status_code=201)
def load_samples(db: Session = Depends(get_db)):
    folder = Folder(name="Exemples")
    db.add(folder)
    db.flush()
    for s in SAMPLES:
        db.add(Program(name=s["name"], vendor=s["vendor"], description=s["description"], folder_id=folder.id,
                       content=ProgramContent.model_validate(s["content"]).model_dump_json()))
    db.commit()
    return {"folder_id": folder.id}
