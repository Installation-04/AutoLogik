import webbrowser

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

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


class OpenUrl(BaseModel):
    url: str


@router.post("/open")
def open_url(data: OpenUrl):
    """Ouvre un lien du dépôt officiel dans le navigateur par défaut (la fenêtre de bureau n'ouvre pas les liens externes)."""
    if not updater.link_allowed(data.url):
        raise HTTPException(400, "Lien refusé : seules les pages du dépôt AutoLogik s'ouvrent ici.")
    webbrowser.open(data.url)
    return {"ok": True}
