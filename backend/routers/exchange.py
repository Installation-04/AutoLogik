"""Export vers les formats fabricants et import L5X."""
import json
import re
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Folder, FormatRef, Program
from backend.plc import refs as refs_mod, rockwell
from backend.plc.exporters import TARGETS
from backend.plc.ir import ProgramContent
from backend.plc.validate import validate
from backend.routers.settings import load

router = APIRouter()


@router.get("/export/targets")
def targets():
    return [{"id": t.id, "label": t.label, "hint": t.hint, "vendors": t.vendors, "ext": t.ext} for t in TARGETS.values()]


def _rockwell_rev(v: str) -> str:
    """« v32 » / « 32 » → « 32.00 » (format de SoftwareRevision) ; une valeur déjà complète est conservée."""
    v = v.strip().lstrip("vV").strip()
    return f"{v}.00" if v.isdigit() else v


def _safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", name).strip("_") or "programme"


def _ref_analysis(db: Session, p: Program) -> dict | None:
    r = db.get(FormatRef, p.format_ref) if p.format_ref else None
    return json.loads(r.analysis) if r else None


def _build(db: Session, p: Program, target: str, revision: str | None, controller: str | None, aoi: str | None) -> tuple[object, str]:
    t = TARGETS.get(target)
    if not t or p.vendor not in t.vendors:
        raise HTTPException(400, "Cible d'export non disponible pour ce fabricant.")
    content = ProgramContent.model_validate(json.loads(p.content))
    s = load(db)
    if target != "doc" and any(i.level == "error" for i in validate(p.vendor, content)):   # la documentation reste exportable avec des erreurs
        raise HTTPException(422, "Le programme contient des erreurs : corrige-les avant d'exporter (onglet Validation).")
    ref = _ref_analysis(db, p)
    over = refs_mod.root_overrides(ref)
    default_rev = over.get("SoftwareRevision") or (_rockwell_rev(p.plc_version) if p.vendor == "rockwell" and p.plc_version.strip() else s["rockwell_revision"])
    try:
        body = t.build(_safe(p.name), content, revision=revision or default_rev, root_overrides=over,
                       plc_model=p.plc_model, plc_version=p.plc_version, vendor=p.vendor, description=p.description, spec=p.spec, title=p.name, controller=controller or s["controller_name"], aoi=aoi)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return t, body


@router.get("/programs/{pid}/export/{target}")
def export(pid: str, target: str, revision: str | None = None, controller: str | None = None, aoi: str | None = None, db: Session = Depends(get_db)):
    p = db.get(Program, pid)
    if not p:
        raise HTTPException(404, "Programme introuvable")
    t, body = _build(db, p, target, revision, controller, aoi)
    filename = f"{_safe(p.name)}.{t.ext}"
    return Response(body.encode("utf-8"), media_type=f"{t.mime}; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename=\"{filename}\"; filename*=UTF-8\'\'{quote(filename)}"})


@router.get("/programs/{pid}/export-check/{target}")
def export_check(pid: str, target: str, revision: str | None = None, controller: str | None = None, aoi: str | None = None, db: Session = Depends(get_db)):
    """Compare le fichier que l'application générerait à la référence de format choisie pour ce programme."""
    p = db.get(Program, pid)
    if not p:
        raise HTTPException(404, "Programme introuvable")
    ref = _ref_analysis(db, p)
    if not ref:
        return {"available": False, "note": "Aucune référence de format choisie pour ce programme.", "items": []}
    _, body = _build(db, p, target, revision, controller, aoi)
    return refs_mod.compare(ref, body)


@router.post("/import/l5x", status_code=201)
async def import_l5x(file: UploadFile = File(...), folder_id: str | None = None, program: str | None = None, db: Session = Depends(get_db)):
    if folder_id and not db.get(Folder, folder_id):
        raise HTTPException(404, "Dossier introuvable")
    data = await file.read(30_000_001)
    try:
        name, content = rockwell.from_l5x(data, program)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    p = Program(name=name, vendor="rockwell", folder_id=folder_id, content=content.model_dump_json(),
                description=f"Importé de {file.filename}")
    db.add(p)
    db.commit()
    return {"id": p.id, "name": p.name, "tags": len(content.tags), "routines": len(content.routines)}
