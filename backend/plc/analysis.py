"""Analyse statique d'un programme existant : références croisées des tags, constats et statistiques.

Heuristique (texte neutre, pas un compilateur) : sert à repérer les tags orphelins, les doubles écritures,
les verrouillages jamais déverrouillés, etc. Chaque constat est à vérifier dans l'IDE du fabricant.
"""
import re
from collections import Counter

from backend.plc import fbd, ladder
from backend.plc.ir import AOI, ProgramContent, Routine
from backend.plc.validate import ST_KEYWORDS, _strip_st

_IDENT = re.compile(r"(?<![\w.#])([A-Za-z_]\w*)")
_LITERALS = {"TRUE", "FALSE"}
# instruction -> indices des arguments écrits (les autres sont lus)
_WRITE_ARGS = {
    "OTE": (0,), "OTL": (0,), "OTU": (0,), "TON": (0,), "TOF": (0,), "RTO": (0,), "CTU": (0,), "CTD": (0,), "RES": (0,),
    "ONS": (0,), "OSR": (0, 1), "OSF": (0, 1), "MOV": (1,), "CLR": (0,), "NEG": (1,), "ABS": (1,), "SQR": (1,), "NOT": (1,),
    "TOD": (1,), "FRD": (1,), "ADD": (2,), "SUB": (2,), "MUL": (2,), "DIV": (2,), "MOD": (2,), "AND": (2,), "OR": (2,), "XOR": (2,),
    "CPT": (0,), "COP": (1,), "FLL": (1,), "SCL": (4,), "MVM": (2,),
}
_KIND = {"OTL": "set", "OTU": "reset"}


def _idents(expr: str) -> list[str]:
    expr = re.sub(r"'[^']*'", " ", expr)
    return [m.group(1) for m in _IDENT.finditer(expr) if m.group(1).upper() not in _LITERALS]


class _Usage:
    def __init__(self, known: set[str]) -> None:
        self.known = known
        self.reads: dict[str, list[str]] = {}
        self.writes: dict[str, list[tuple[str, str, str]]] = {}   # tag -> [(routine, lieu, genre)]
        self.calls: set[str] = set()
        self.instr: Counter = Counter()
        self.unknown: dict[str, list[str]] = {}

    def read(self, name: str, where: str) -> None:
        if name.lower() in self.known:
            self.reads.setdefault(name.lower(), []).append(where)
        else:
            self.unknown.setdefault(name, []).append(where)

    def write(self, name: str, routine: str, where: str, kind: str = "write") -> None:
        if name.lower() in self.known:
            self.writes.setdefault(name.lower(), []).append((routine, where, kind))
        else:
            self.unknown.setdefault(name, []).append(where)


def _scan_routine(u: _Usage, r: Routine, aois: dict[str, AOI], label: str) -> dict:
    stats = {"name": r.name, "language": r.language, "size": 0}
    if r.language == "RLL":
        for rung in ladder.parse_routine(r.code):
            stats["size"] += 1
            if "error" in rung:
                continue
            where = f"{label}{r.name} / échelon {rung['number']}"
            for inst in ladder.walk(rung["tree"]):
                nm = inst["name"].upper()
                u.instr[nm] += 1
                args = inst["args"]
                aoi = aois.get(inst["name"].lower())
                if nm == "JSR" and args:
                    u.calls.add(args[0].lower())
                    continue
                if aoi is not None:
                    outs = {i + 1 for i, p in enumerate(aoi.parameters) if p.usage in ("output", "inout")}
                    for i, arg in enumerate(args):
                        ids = _idents(arg)
                        if (i == 0 or i in outs) and ids:
                            u.write(ids[0], r.name, where)
                            ids = ids[1:]
                        for n in ids:
                            u.read(n, where)
                    continue
                w = _WRITE_ARGS.get(nm, ())
                for i, a in enumerate(args):
                    ids = _idents(a)
                    if i in w and ids:
                        u.write(ids[0], r.name, where, _KIND.get(nm, "write"))
                        for n in ids[1:]:
                            u.read(n, where)
                    else:
                        for n in ids:
                            u.read(n, where)
    elif r.language == "FBD":
        g = fbd.parse(r.code, list(aois.values()))
        stats["size"] = len({n["net"] for n in g.nodes})
        for n in g.nodes:
            where = f"{label}{r.name} / réseau {n['net'] + 1}"
            if n["kind"] == "block":
                u.instr[str(n.get("type", "")).upper()] += 1
                if n.get("inst"):
                    u.write(n["inst"], r.name, where, "write")
            elif n.get("literal"):
                continue
            else:
                base = re.split(r"[.\[]", n["label"])[0]
                (u.write(base, r.name, where) if n["kind"] == "out" else u.read(base, where))
    else:
        code = _strip_st(r.code)
        stats["size"] = len([ln for ln in code.splitlines() if ln.strip()])
        lhs = {}
        for m in re.finditer(r"(?m)^\s*([A-Za-z_]\w*)(?:\[[^\]]*\]|\.\w+)*\s*:=", code):
            lhs[m.start(1)] = m.group(1)
        for m in re.finditer(r"=>\s*([A-Za-z_]\w*)", code):
            lhs[m.start(1)] = m.group(1)
        for m in _IDENT.finditer(code):
            name = m.group(1)
            if name.upper() in _LITERALS or name.upper() in ST_KEYWORDS:
                continue
            where = f"{label}{r.name}"
            call = re.match(r"\s*\(", code[m.end():m.end() + 8]) is not None
            if call and name.lower() not in u.known:
                continue   # fonction (ABS, MAX…), pas un tag
            if m.start(1) in lhs or call:
                u.write(name, r.name, where)   # affectation, sortie « => » ou appel d'instance : Inst(...)
            elif name.lower() in u.known:
                u.read(name, where)
        for m in re.finditer(r"\bJSR\s*\(\s*([A-Za-z_]\w*)", code, re.I):
            u.calls.add(m.group(1).lower())
        u.instr["ST"] += stats["size"]
    return stats


def analyze(vendor: str, content: ProgramContent) -> dict:
    aois = {a.name.lower(): a for a in content.aois}
    findings: list[dict] = []

    def add(level: str, kind: str, where: str, msg: str) -> None:
        findings.append({"level": level, "kind": kind, "where": where, "message": msg})

    u = _Usage({t.name.lower() for t in content.tags})
    routine_stats = [_scan_routine(u, r, aois, "") for r in content.routines]
    # AOI : leurs propres tags (paramètres + locaux) sont lus/écrits dans leur logique
    aoi_stats = []
    for a in content.aois:
        au = _Usage({t.name.lower() for t in a.locals} | {p.name.lower() for p in a.parameters})
        for r in a.routines:
            _scan_routine(au, r, aois, f"{a.name} / ")
        used = set(au.reads) | set(au.writes)
        for t in a.locals:
            if t.name.lower() not in used:
                add("info", "unused_local", f"AOI {a.name}", f"Variable locale « {t.name} » jamais utilisée.")
        for p in a.parameters:
            k = p.name.lower()
            if p.usage == "output" and k not in au.writes:
                add("warning", "output_not_set", f"AOI {a.name}", f"Sortie « {p.name} » jamais écrite dans la logique.")
            if p.usage == "input" and k not in au.reads:
                add("info", "input_unused", f"AOI {a.name}", f"Entrée « {p.name} » jamais lue dans la logique.")
        aoi_stats.append({"name": a.name, "routines": len(a.routines), "parameters": len(a.parameters)})
        u.instr.update({f"AOI:{a.name}": 0})

    # instances d'AOI = tags dont le type est une AOI
    inst_of: dict[str, str] = {}
    for t in content.tags:
        base = re.sub(r"\[.*\]$", "", t.data_type.strip()).lower()
        if base in aois:
            inst_of[t.name.lower()] = aois[base].name
    for a in content.aois:
        if a.name not in inst_of.values():
            add("info", "aoi_unused", f"AOI {a.name}", "Aucun tag de ce type : l'instruction n'est jamais instanciée.")

    xref = []
    for t in content.tags:
        k = t.name.lower()
        reads = u.reads.get(k, [])
        writes = u.writes.get(k, [])
        wr = {w[0] for w in writes}
        xref.append({"name": t.name, "data_type": t.data_type, "direction": t.direction, "address": t.address, "description": t.description,
                     "reads": len(reads), "writes": len(writes), "read_in": sorted(set(reads))[:12], "write_in": sorted({w[1] for w in writes})[:12]})
        external = bool(t.address) or t.direction == "input"
        if not reads and not writes:
            add("info" if not external else "warning", "unused", f"Tag {t.name}",
                "Tag déclaré mais jamais utilisé." if not external else "Point d'E/S câblé (adresse/entrée) mais jamais utilisé dans la logique.")
        elif reads and not writes and not external and k not in inst_of:
            add("warning", "never_written", f"Tag {t.name}",
                "Lu mais jamais écrit dans ce programme (constante, valeur écrite par la HMI/un autre programme, ou oubli ?).")
        elif writes and not reads and t.direction != "output" and not t.address and k not in inst_of:
            add("info", "never_read", f"Tag {t.name}", "Écrit mais jamais lu ici (sortie vers la HMI/un autre programme, ou logique morte ?).")
        if len(wr) > 1:
            add("warning", "multi_writer", f"Tag {t.name}", f"Écrit par plusieurs routines ({', '.join(sorted(wr))}) : le dernier passage gagne, ordre de scrutation à vérifier.")
        kinds = {w[2] for w in writes}
        if "set" in kinds and "reset" not in kinds:
            add("warning", "latch_never_reset", f"Tag {t.name}", "Verrouillé (OTL) mais jamais déverrouillé (OTU) : reste vrai après la première mise à 1.")
        if "reset" in kinds and "set" not in kinds:
            add("info", "unlatch_without_latch", f"Tag {t.name}", "Déverrouillé (OTU) sans OTL dans ce programme.")

    if vendor == "rockwell":
        for r in content.routines:
            if not r.is_main and r.name.lower() not in u.calls and r.code.strip():
                add("warning", "routine_not_called", f"Routine {r.name}", "Non principale et jamais appelée par JSR : ne s'exécutera pas.")
    for r in content.routines:
        if not r.code.strip():
            add("info", "empty_routine", f"Routine {r.name}", "Routine vide.")
    for name, wheres in u.unknown.items():
        add("warning", "undeclared", wheres[0], f"« {name} » utilisé sans être déclaré dans la liste de tags ({len(wheres)} occurrence(s)).")

    order = {"error": 0, "warning": 1, "info": 2}
    findings.sort(key=lambda f: order[f["level"]])
    langs = Counter(r.language for r in content.routines)
    return {
        "stats": {"tags": len(content.tags), "routines": len(content.routines), "aois": len(content.aois), "languages": dict(langs),
                  "size": sum(s["size"] for s in routine_stats), "instructions": dict(u.instr.most_common(12)),
                  "routine_sizes": routine_stats, "aoi_sizes": aoi_stats},
        "findings": findings,
        "xref": xref,
    }
