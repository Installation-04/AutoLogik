"""Routine (ST / ladder / FBD) → texte structuré IEC, pour les cibles sans ladder ni FBD natif."""
from backend.plc import fbd, ladder_st
from backend.plc.ir import AOI, Routine, Tag


def routine_to_st(r: Routine, tags: list[Tag], aois: list[AOI]) -> tuple[str, list[str]]:
    if r.language == "RLL":
        code, warns = ladder_st.to_st(r.code, tags, aois)
        return code, [f"{r.name} : {w}" for w in warns]
    if r.language == "FBD":
        code, warns = fbd.to_st(r.code, aois)
        return code, [f"{r.name} : {w}" for w in warns]
    return r.code, []
