"""Représentation intermédiaire (IR) neutre d'un programme d'automate.

L'IA produit cette structure JSON ; chaque exporteur (L5X, SCL, PLCopen) la traduit de façon déterministe.
C'est volontairement plus fiable que de demander à un modèle d'écrire du XML propriétaire.
"""
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Vendor = Literal["rockwell", "siemens", "schneider"]
Language = Literal["ST", "RLL"]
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


class Routine(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    language: Language = "ST"
    description: str = ""
    code: str = ""                      # ST : texte ; RLL : un échelon par instruction terminée par ';' (// = commentaire)
    is_main: bool = False


class ProgramContent(BaseModel):
    tags: list[Tag] = []
    routines: list[Routine] = []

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
