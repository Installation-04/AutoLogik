from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.ai.providers import PRESETS, AIConfig, AIError, list_models
from backend.database import get_db
from backend.models import Setting

router = APIRouter()
DEFAULTS = {"ai_provider": "ollama", "ai_base_url": "", "ai_api_key": "", "ai_model": "", "ai_conventions": "",
            "rockwell_revision": "32.00", "controller_name": "Controller", "update_check": "on"}
SECRET = {"ai_api_key"}


def load(db: Session) -> dict:
    stored = {s.key: s.value for s in db.query(Setting).all()}
    return {k: stored.get(k, v) for k, v in DEFAULTS.items()}


def ai_config(db: Session, override: dict | None = None) -> AIConfig:
    s = {**load(db), **(override or {})}
    return AIConfig(provider=s["ai_provider"], base_url=s["ai_base_url"], api_key=s["ai_api_key"], model=s["ai_model"])


def public(s: dict) -> dict:
    out = {k: v for k, v in s.items() if k not in SECRET}
    out["has_api_key"] = bool(s["ai_api_key"])
    return out


@router.get("")
def get_settings(db: Session = Depends(get_db)):
    return {"settings": public(load(db)), "presets": PRESETS}


class SettingsUpdate(BaseModel):
    values: dict[str, str]
    clear_api_key: bool = False


@router.put("")
def put_settings(data: SettingsUpdate, db: Session = Depends(get_db)):
    for k, v in data.values.items():
        if k not in DEFAULTS or (k in SECRET and v == ""):
            continue  # clé inconnue ; une clé API vide = on garde l'existante
        row = db.get(Setting, k)
        if row:
            row.value = v
        else:
            db.add(Setting(key=k, value=v))
    if data.clear_api_key and (row := db.get(Setting, "ai_api_key")):
        row.value = ""
    db.commit()
    return {"settings": public(load(db)), "presets": PRESETS}


class ModelsRequest(BaseModel):
    ai_provider: str | None = None
    ai_base_url: str | None = None
    ai_api_key: str | None = None  # vide = clé déjà enregistrée


@router.post("/models")
def models(data: ModelsRequest, db: Session = Depends(get_db)):
    override = {k: v for k, v in data.model_dump().items() if v}
    try:
        return {"ok": True, "models": list_models(ai_config(db, override))}
    except AIError as exc:
        return {"ok": False, "error": str(exc), "models": []}
