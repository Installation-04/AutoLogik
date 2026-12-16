"""Comparaison de deux états d'un programme : tags, routines et AOI (diff unifié du code)."""
import difflib

from backend.plc.ir import ProgramContent

_TAG_FIELDS = ("data_type", "description", "initial", "direction", "address")


def _unified(a: str, b: str, name: str) -> str:
    return "\n".join(difflib.unified_diff(a.splitlines(), b.splitlines(), f"avant/{name}", f"après/{name}", lineterm="", n=2))


def _routines(old: list, new: list, prefix: str = "") -> list[dict]:
    o = {r.name.lower(): r for r in old}
    n = {r.name.lower(): r for r in new}
    out = []
    for k, r in n.items():
        if k not in o:
            out.append({"name": prefix + r.name, "status": "added", "language": r.language, "diff": _unified("", r.code, r.name)})
        else:
            p = o[k]
            changes = [f for f in ("language", "is_main", "description") if getattr(p, f) != getattr(r, f)]
            if p.code != r.code or changes:
                out.append({"name": prefix + r.name, "status": "changed", "language": r.language, "fields": changes, "diff": _unified(p.code, r.code, r.name)})
    for k, r in o.items():
        if k not in n:
            out.append({"name": prefix + r.name, "status": "removed", "language": r.language, "diff": _unified(r.code, "", r.name)})
    return out


def compare(old: ProgramContent, new: ProgramContent) -> dict:
    ot = {t.name.lower(): t for t in old.tags}
    nt = {t.name.lower(): t for t in new.tags}
    tags = {"added": [t.name for k, t in nt.items() if k not in ot], "removed": [t.name for k, t in ot.items() if k not in nt], "changed": []}
    for k, t in nt.items():
        if k in ot:
            ch = [{"field": f, "before": getattr(ot[k], f), "after": getattr(t, f)} for f in _TAG_FIELDS if getattr(ot[k], f) != getattr(t, f)]
            if ch:
                tags["changed"].append({"name": t.name, "changes": ch})
    routines = _routines(old.routines, new.routines)
    oa = {a.name.lower(): a for a in old.aois}
    na = {a.name.lower(): a for a in new.aois}
    aois = []
    for k, a in na.items():
        if k not in oa:
            aois.append({"name": a.name, "status": "added"})
        else:
            sub = _routines(oa[k].routines, a.routines, f"{a.name} / ")
            params = [p.model_dump() for p in oa[k].parameters] != [p.model_dump() for p in a.parameters]
            locs = [t.model_dump() for t in oa[k].locals] != [t.model_dump() for t in a.locals]
            if sub or params or locs:
                aois.append({"name": a.name, "status": "changed", "parameters_changed": params, "locals_changed": locs, "routines": sub})
    aois += [{"name": a.name, "status": "removed"} for k, a in oa.items() if k not in na]
    empty = not (tags["added"] or tags["removed"] or tags["changed"] or routines or aois)
    return {"identical": empty, "tags": tags, "routines": routines, "aois": aois}
