"""Conversion ladder (texte Logix) → texte structuré IEC, pour exporter un ladder vers Siemens (SCL) et Schneider.

Couvre les instructions courantes (contacts, bobines, temporisateurs, compteurs, comparaisons, MOV, calculs).
Ce qui n'est pas convertible est laissé en commentaire et signalé : la conversion est une aide, à relire.
"""
import re

from backend.plc import ladder
from backend.plc.ir import AOI, Tag

MEMBERS = {"DN": "Q", "ACC": "ET", "PRE": "PT", "EN": "IN", "TT": "ET"}
CMP = {"EQU": "=", "NEQ": "<>", "LES": "<", "LEQ": "<=", "GRT": ">", "GEQ": ">="}
MATH = {"ADD": "+", "SUB": "-", "MUL": "*", "DIV": "/", "MOD": "MOD"}


def _ref(arg: str, counters: set[str]) -> str:
    """Opérande Logix → IEC : t.DN → t.Q, t.ACC → t.ET (ou .CV pour un compteur)."""
    m = re.match(r"^([A-Za-z_]\w*)\.(DN|ACC|PRE|EN|TT)$", arg.strip(), re.I)
    if not m:
        return arg.strip()
    mem = m.group(2).upper()
    if m.group(1).lower() in counters and mem == "ACC":
        return f"{m.group(1)}.CV"
    return f"{m.group(1)}.{MEMBERS[mem]}"


def _preset_ms(arg: str, tag: Tag | None) -> str:
    raw = arg.strip()
    if raw in ("?", ""):
        raw = (tag.initial or "0") if tag else "0"
    try:
        return f"T#{int(float(raw))}ms"
    except ValueError:
        return raw


def to_st(code: str, tags: list[Tag], aois: list[AOI] | None = None) -> tuple[str, list[str]]:
    by_name = {t.name.lower(): t for t in tags}
    counters = {t.name.lower() for t in tags if t.data_type.upper() in ("COUNTER", "CTU", "CTD")}
    aoi_names = {a.name.lower(): a for a in aois or []}
    out: list[str] = []
    warns: list[str] = []

    def emit(cond: str, stmt: str) -> None:
        out.append(stmt if cond == "TRUE" else f"IF {cond} THEN {stmt} END_IF;")

    def conj(a: str, b: str) -> str:
        return b if a == "TRUE" else a if b == "TRUE" else f"{a} AND {b}"

    def wrap(c: str) -> str:
        return f"({c})" if re.search(r"\b(AND|OR)\b", c) else c

    def run(node: dict, cond: str) -> str:
        t = node["type"]
        if t == "seq":
            for it in node["items"]:
                cond = run(it, cond)
            return cond
        if t == "branch":
            if not any(i["kind"] not in ladder.INPUT_KINDS for i in ladder.walk(node)):  # branche de conditions pures
                outs = [run(p, "TRUE") for p in node["paths"]]
                return cond if "TRUE" in outs else conj(cond, "(" + " OR ".join(wrap(o) for o in dict.fromkeys(outs)) + ")")
            outs = [run(p, cond) for p in node["paths"]]
            if all(o == cond for o in outs):
                return cond
            return "(" + " OR ".join(wrap(o) for o in dict.fromkeys(outs)) + ")"
        n, a = node["name"].upper(), node["args"]
        r = lambda i: _ref(a[i], counters)  # noqa: E731
        try:
            if n == "XIC":
                return conj(cond, r(0))
            if n == "XIO":
                return conj(cond, f"NOT {r(0)}")
            if n in CMP:
                return conj(cond, f"({r(0)} {CMP[n]} {r(1)})")
            if n == "LIM":
                return conj(cond, f"({r(1)} >= {r(0)} AND {r(1)} <= {r(2)})")
            if n == "OTE":
                out.append(f"{a[0]} := {cond};")
            elif n == "OTL":
                emit(cond, f"{a[0]} := TRUE;")
            elif n == "OTU":
                emit(cond, f"{a[0]} := FALSE;")
            elif n in ("TON", "TOF"):
                out.append(f"{a[0]}(IN := {cond}, PT := {_preset_ms(a[1], by_name.get(a[0].lower()))});")
            elif n in ("CTU", "CTD"):
                pre = a[1] if a[1] not in ("?", "") else (by_name.get(a[0].lower()) and by_name[a[0].lower()].initial or "0")
                arg = "CU" if n == "CTU" else "CD"
                extra = "RESET := FALSE" if n == "CTU" else "LOAD := FALSE"
                out.append(f"{a[0]}({arg} := {cond}, {extra}, PV := {pre});")
            elif n == "MOV":
                emit(cond, f"{a[1]} := {r(0)};")
            elif n == "CLR":
                emit(cond, f"{a[0]} := 0;")
            elif n in MATH:
                emit(cond, f"{a[2]} := {r(0)} {MATH[n]} {r(1)};")
            elif n == "NOP":
                pass
            elif n.lower() in aoi_names:
                params = [p for p in aoi_names[n.lower()].parameters if p.required or p.usage == "inout" or p.visible]
                named = ", ".join(f"{p.name} {'=>' if p.usage == 'output' else ':='} {a[k + 1]}" for k, p in enumerate(params) if k + 1 < len(a))
                out.append(f"{a[0]}({named});" if cond == "TRUE" else f"IF {cond} THEN {a[0]}({named}); END_IF;")
            else:
                raise ValueError("instruction non convertie")
        except (IndexError, ValueError):
            out.append(f"(* Non converti : {node['name']}({', '.join(a)}) *)")
            warns.append(f"Instruction {node['name']}({', '.join(a)}) non convertie en texte structuré.")
        return cond

    for rung in ladder.parse_routine(code):
        if rung.get("comment"):
            out.extend(f"// {c}" for c in rung["comment"].splitlines())
        if "error" in rung:
            warns.append(f"Échelon {rung['number']} : {rung['error']}")
            continue
        run(rung["tree"], "TRUE")
    return "\n".join(out), warns
