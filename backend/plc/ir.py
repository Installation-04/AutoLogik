"""Représentation intermédiaire (IR) neutre d'un programme d'automate.

L'IA produit cette structure JSON ; chaque exporteur (L5X, SCL, PLCopen) la traduit de façon déterministe.
C'est volontairement plus fiable que de demander à un modèle d'écrire du XML propriétaire.
"""
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Vendor = Literal["rockwell", "siemens", "schneider"]
Language = Literal["ST", "RLL", "FBD"]
Usage = Literal["input", "output", "inout"]
Direction = Literal["local", "input", "output"]

VENDORS = {
    "rockwell": "Rockwell / Allen-Bradley (Studio 5000)",
    "siemens": "Siemens (TIA Portal)",
    "schneider": "Schneider Electric (EcoStruxure Machine Expert)",
}


class Tag(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    data_type: str = Field(default="BOOL", max_length=60)
    description: str = ""
    initial: str | None = None          # valeur initiale (ou PRE pour un TIMER)
    direction: Direction = "local"      # utilisé par Siemens / Schneider (VAR_INPUT / VAR_OUTPUT / VAR)
    address: str = ""                   # ex. Local:1:I.Data.0 (alias Rockwell) ou %IX0.0 (IEC)

    @field_validator("name", "data_type", "address")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()

    @field_validator("initial", mode="before")
    @classmethod
    def _initial_to_str(cls, v):
        return None if v is None or v == "" else str(v)

    @field_validator("description", mode="before")
    @classmethod
    def _desc(cls, v):
        return "" if v is None else str(v)


class Param(BaseModel):
    """Paramètre d'une AOI (Add-On Instruction) / d'un bloc fonctionnel."""
    name: str = Field(min_length=1, max_length=80)
    data_type: str = Field(default="BOOL", max_length=60)
    usage: Usage = "input"
    description: str = ""
    required: bool = True               # Rockwell : Required (visible à l'appel)
    visible: bool = True
    default: str | None = None

    @field_validator("name", "data_type")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()

    @field_validator("default", mode="before")
    @classmethod
    def _default_to_str(cls, v):
        return None if v is None or v == "" else str(v)

    @field_validator("description", mode="before")
    @classmethod
    def _desc(cls, v):
        return "" if v is None else str(v)


class Routine(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    language: Language = "ST"
    description: str = ""
    code: str = ""                      # ST : texte ; RLL : un échelon par instruction terminée par ';' (// = commentaire)
                                        # FBD : une affectation par ligne terminée par ';' (voir backend/plc/fbd.py)
    is_main: bool = False


class AOI(BaseModel):
    """Instruction personnalisée (Rockwell : Add-On Instruction ; Siemens/Schneider : bloc fonctionnel)."""
    name: str = Field(min_length=1, max_length=80)
    description: str = ""
    revision: str = "1.0"
    parameters: list[Param] = []
    locals: list[Tag] = []              # variables internes (rémanentes entre appels)
    routines: list[Routine] = []        # la première (ou celle marquée principale) est la « Logic »

    @field_validator("description", mode="before")
    @classmethod
    def _desc(cls, v):
        return "" if v is None else str(v)

    def logic(self) -> Routine | None:
        return next((r for r in self.routines if r.is_main), self.routines[0] if self.routines else None)


class ProgramContent(BaseModel):
    tags: list[Tag] = []
    routines: list[Routine] = []
    aois: list[AOI] = []

    @field_validator("routines")
    @classmethod
    def _one_main(cls, routines: list[Routine]) -> list[Routine]:
        if routines and not any(r.is_main for r in routines):
            routines[0].is_main = True
        seen = False
        for r in routines:  # une seule routine principale
            if r.is_main and seen:
                r.is_main = False
            seen = seen or r.is_main
        return routines

    def main_routine(self) -> Routine | None:
        return next((r for r in self.routines if r.is_main), self.routines[0] if self.routines else None)


class Issue(BaseModel):
    level: Literal["error", "warning", "info"]
    where: str = ""
    message: str
