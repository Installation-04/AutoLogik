from fastapi import APIRouter

from backend.templates import TEMPLATES

router = APIRouter()


@router.get("/")
def list_templates():
    return TEMPLATES
