"""Siemens TIA Portal : source SCL externe (.scl) à importer via « Sources externes → Générer les blocs »."""
import re

from backend.plc.convert import routine_to_st
from backend.plc.ir import AOI, ProgramContent, Tag

TYPE_MAP = {"BOOL": "Bool", "BYTE": "Byte", "WORD": "Word", "DWORD": "DWord", "INT": "Int", "DINT": "DInt", "REAL": "Real",
            "LREAL": "LReal", "TIME": "Time", "STRING": "String", "CHAR": "Char", "TON": "TON_TIME", "TOF": "TOF_TIME",
            "TP": "TP_TIME", "CTU": "CTU_INT", "CTD": "CTD_INT"}


def _type(dt: str) -> str:
    m = re.match(r"^(\w+)\[(\d+)\]$", dt.strip())
    if m:
        return f"Array[0..{int(m.group(2)) - 1}] of {TYPE_MAP.get(m.group(1).upper(), m.group(1))}"
    return TYPE_MAP.get(dt.strip().upper(), dt.strip())


def prefix_locals(code: str, names: set[str]) -> str:
    """En SCL les variables locales d'un bloc s'écrivent #Nom : on préfixe les identifiants déclarés (hors chaînes/commentaires)."""
    lower = {n.lower() for n in names}
    token = re.compile(r"(//[^\n]*|\(\*.*?\*\)|'(?:[^'$]|\$.)*'|\"[^\"]*\"|\w+#[\w.:]+|#\w+|\.\s*\w+|\b[A-Za-z_]\w*\b)", re.S)

    def sub(m: re.Match) -> str:
        s = m.group(0)
        if not (re.match(r"^[A-Za-z_]\w*$", s) and s.lower() in lower):
            return s
        before = m.string[:m.start()].rstrip()
        after = m.string[m.end():].lstrip()
        if before.endswith(("(", ",")) and after.startswith(":="):  # argument nommé d'un appel : Param := valeur
            return s
        return "#" + s

    return token.sub(sub, code)


def _fb(name: str, description: str, sections: dict, tags: list[Tag], routines, aois: list[AOI], all_tags: list[Tag], warns: list[str],
        known_types: set[str]) -> list[str]:
    names = {t.name for t in tags}
    body: list[str] = []
    for r in routines:
        code, w = routine_to_st(r, all_tags, aois)
        warns.extend(w)
        body.append(f"   // ===== {r.name} (source {r.language}) =====" + (f" {r.description}" if r.description else ""))
        body.extend("   " + line if line.strip() else "" for line in prefix_locals(code, names).splitlines())
        body.append("")
    block = [f'FUNCTION_BLOCK "{name}"', "{ S7_Optimized_Access := 'TRUE' }", "VERSION : 0.1"]
    if description:
        block.append(f"// {description}")
    for key, kw in (("input", "VAR_INPUT"), ("output", "VAR_OUTPUT"), ("inout", "VAR_IN_OUT"), ("local", "VAR")):
        if sections.get(key):
            block += [kw, *sections[key], "END_VAR", ""]
    return block + ["BEGIN", *body, "END_FUNCTION_BLOCK", ""]


def _decl(t_name: str, dt: str, initial, note: str, known: set[str]) -> str:
    typ = f'"{dt.strip()}"' if dt.strip().lower() in known else _type(dt)
    init = f" := {initial}" if initial not in (None, "") else ""
    return f"   {t_name} : {typ}{init};" + (f" // {note}" if note else "")


def to_scl(program_name: str, content: ProgramContent) -> str:
    return to_scl_ex(program_name, content)[0]


def to_scl_ex(program_name: str, content: ProgramContent) -> tuple[str, list[str]]:
    """Retourne (source SCL, avertissements de conversion). Les AOI deviennent des FUNCTION_BLOCK ; ladder et FBD sont convertis en SCL."""
    warns: list[str] = []
    known = {a.name.lower() for a in content.aois}
    out: list[str] = []
    for a in content.aois:
        sec = {"input": [], "output": [], "inout": [], "local": []}
        for p in a.parameters:
            sec[p.usage].append(_decl(p.name, p.data_type, p.default if p.usage != "inout" else None, p.description, known))
        for t in a.locals:
            sec["local"].append(_decl(t.name, t.data_type, t.initial, t.description, known))
        ptags = [Tag(name=p.name, data_type=p.data_type) for p in a.parameters] + a.locals
        out += _fb(a.name, a.description, sec, ptags, a.routines, content.aois, ptags, warns, known) + [""]
    sec = {"input": [], "output": [], "local": []}
    for t in content.tags:
        sec[t.direction].append(_decl(t.name, t.data_type, t.initial, " ".join(x for x in (t.address, t.description) if x), known))
    out += _fb(program_name, "", sec, content.tags, content.routines, content.aois, content.tags, warns, known)
    return "\n".join(out), warns
