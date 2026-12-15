import re
import shutil

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from backend import backup, config

router = APIRouter()
NAME = re.compile(r"^autologik-[a-z-]+-\d{8}-\d{6}\.zip$")


def _path(name: str):
    if not NAME.match(name) or not (config.BACKUP_DIR / name).is_file():
        raise HTTPException(404, "Sauvegarde introuvable")
    return config.BACKUP_DIR / name


@router.get("")
def list_all():
    return {"backups": backup.list_backups(), "folder": str(config.BACKUP_DIR), "data_dir": str(config.DATA_DIR)}


@router.post("", status_code=201)
def create():
    return {"name": backup.create_backup("manual").name}


@router.get("/{name}/download")
def download(name: str):
    p = _path(name)
    return FileResponse(p, media_type="application/zip", filename=p.name)


@router.delete("/{name}", status_code=204)
def delete(name: str):
    _path(name).unlink()


@router.post("/{name}/restore")
def restore_named(name: str):
    manifest, tmp = backup.read_archive(_path(name).read_bytes())
    try:
        return backup.restore_from_db(tmp) | {"manifest": manifest}
    finally:
        shutil.rmtree(tmp.parent, ignore_errors=True)


@router.post("/restore")
async def restore_upload(file: UploadFile = File(...)):
    data = await file.read(2_000_000_001)
    try:
        manifest, tmp = backup.read_archive(data)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    try:
        return backup.restore_from_db(tmp) | {"manifest": manifest}
    finally:
        shutil.rmtree(tmp.parent, ignore_errors=True)
