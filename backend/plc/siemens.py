"""Siemens TIA Portal : source SCL externe (.scl) à importer via « Sources externes → Générer les blocs »."""
import re

from backend.plc.ir import ProgramContent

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
        return "#" + s if re.match(r"^[A-Za-z_]\w*$", s) and s.lower() in lower else s

    return token.sub(sub, code)


def to_scl(program_name: str, content: ProgramContent) -> str:
    sections = {"input": [], "output": [], "local": []}
    for t in content.tags:
        init = f" := {t.initial}" if t.initial not in (None, "") else ""
        note = " // " + " ".join(x for x in (t.address, t.description) if x) if (t.address or t.description) else ""
        sections[t.direction].append(f"   {t.name} : {_type(t.data_type)}{init};{note}")
    names = {t.name for t in content.tags}
    body = []
    for r in content.routines:
        if r.language != "ST":
            continue
        body.append(f"   // ===== {r.name} =====" + (f" {r.description}" if r.description else ""))
        body.extend("   " + line if line.strip() else "" for line in prefix_locals(r.code, names).splitlines())
        body.append("")
    block = ['FUNCTION_BLOCK "%s"' % program_name, "{ S7_Optimized_Access := 'TRUE' }", "VERSION : 0.1"]
    for key, kw in (("input", "VAR_INPUT"), ("output", "VAR_OUTPUT"), ("local", "VAR")):
        if sections[key]:
            block += [kw, *sections[key], "END_VAR", ""]
    block += ["BEGIN", *body, "END_FUNCTION_BLOCK", ""]
    return "\n".join(block)
