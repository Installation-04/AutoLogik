"""Références de format : import d'un export réel, liste, détail, suppression, comparaison avec l'export généré."""
import json

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import FormatRef, Program
from backend.plc import refs

router = APIRouter()


def _out(r: FormatRef, full: bool = False) -> dict:
    a = json.loads(r.analysis)
    meta = a.get("meta", {})
    out = {"id": r.id, "vendor": r.vendor, "name": r.name, "kind": r.kind, "filename": r.filename, "created_at": r.created_at.isoformat() + "Z",
           "software_revision": meta.get("SoftwareRevision", ""), "schema_revision": meta.get("SchemaRevision", ""), "elements": len(a.get("paths", {}))}
    if full:
        out |= {"meta": meta, "samples": a.get("samples", {}), "paths": a.get("paths", {})}
    return out


@router.get("/references")
def list_refs(vendor: str | None = None, db: Session = Depends(get_db)):
    q = db.query(FormatRef)
    if vendor:
        q = q.filter(FormatRef.vendor == vendor)
    return [_out(r) for r in q.order_by(FormatRef.created_at.desc())]


@router.post("/references", status_code=201)
def add_ref(vendor: str = "rockwell", name: str = "", file: UploadFile = File(...), db: Session = Depends(get_db)):
    if vendor not in ("rockwell", "siemens", "schneider"):
        raise HTTPException(400, "Fabricant inconnu.")
    data = file.file.read(refs.MAX_BYTES + 1)
    try:
        a = refs.analyze(file.filename or "reference", data)
    except refs.RefError as exc:
        raise HTTPException(422, str(exc)) from exc
    label = name.strip() or (f"{a['meta'].get('SoftwareRevision', '')} · {file.filename}" if a["meta"].get("SoftwareRevision") else file.filename or "Référence")
    r = FormatRef(vendor=vendor, name=label[:120], kind=a["kind"], filename=(file.filename or "")[:200], analysis=json.dumps(a, ensure_ascii=False))
    db.add(r)
    db.commit()
    return _out(r, full=True)


@router.get("/references/{rid}")
def get_ref(rid: str, db: Session = Depends(get_db)):
    r = db.get(FormatRef, rid)
    if not r:
        raise HTTPException(404, "Référence introuvable")
    return _out(r, full=True)


@router.delete("/references/{rid}", status_code=204)
def delete_ref(rid: str, db: Session = Depends(get_db)):
    r = db.get(FormatRef, rid)
    if r:
        db.delete(r)
        db.query(Program).filter_by(format_ref=rid).update({"format_ref": ""})
        db.commit()
