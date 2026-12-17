from fastapi import APIRouter, HTTPException

from backend import updater

router = APIRouter()


@router.get("/check")
def check(force: bool = False):
    """Interroge GitHub (releases du dépôt officiel). Appelé par l'interface, jamais en arrière-plan."""
    try:
        return updater.check(force=force)
    except updater.UpdateError as exc:
        raise HTTPException(502, str(exc)) from exc


@router.post("/install")
def install():
    """Télécharge, vérifie (SHA-256) puis remplace l'exe et relance l'application (Windows, exe uniquement)."""
    try:
        return updater.install()
    except updater.UpdateError as exc:
        raise HTTPException(409, str(exc)) from exc
