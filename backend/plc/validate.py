"""Contrôles statiques. Ils ne remplacent ni la compilation dans l'IDE du fabricant ni une revue humaine."""
import re

from backend.plc import ladder
from backend.plc.ir import Issue, ProgramContent

ROCKWELL_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,39}$")
GENERIC_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,79}$")
BASE_TYPES = {
    "rockwell": {"BOOL", "SINT", "INT", "DINT", "LINT", "REAL", "STRING", "TIMER", "COUNTER", "CONTROL"},
    "siemens": {"BOOL", "BYTE", "WORD", "DWORD", "INT", "DINT", "REAL", "LREAL", "TIME", "STRING", "CHAR", "TON", "TOF", "TP", "CTU", "CTD"},
    "schneider": {"BOOL", "BYTE", "WORD", "DWORD", "INT", "UINT", "DINT", "UDINT", "REAL", "LREAL", "TIME", "STRING", "TON", "TOF", "TP", "CTU", "CTD", "R_TRIG", "F_TRIG"},
}
ST_KEYWORDS = {
    "IF", "THEN", "ELSE", "ELSIF", "END_IF", "FOR", "TO", "BY", "DO", "END_FOR", "WHILE", "END_WHILE", "REPEAT", "UNTIL",
    "END_REPEAT", "CASE", "OF", "END_CASE", "AND", "OR", "XOR", "NOT", "MOD", "TRUE", "FALSE", "EXIT", "RETURN", "T",
    "AND_THEN", "OR_ELSE",
}
_OPEN = {"IF": "END_IF", "FOR": "END_FOR", "WHILE": "END_WHILE", "CASE": "END_CASE", "REPEAT": "END_REPEAT"}


def _strip_st(code: str) -> str:
    code = re.sub(r"\(\*.*?\*\)", " ", code, flags=re.S)
    code = re.sub(r"/\*.*?\*/", " ", code, flags=re.S)
    code = re.sub(r"//[^\n]*", " ", code)
    return re.sub(r"'(?:[^'$]|\$.)*'", "''", code)


def _base_type(dt: str) -> str:
    return re.sub(r"\[.*\]$", "", dt.strip()).upper()


def validate(vendor: str, content: ProgramContent) -> list[Issue]:
    issues: list[Issue] = []
    add = lambda lvl, where, msg: issues.append(Issue(level=lvl, where=where, message=msg))  # noqa: E731

    name_re = ROCKWELL_NAME if vendor == "rockwell" else GENERIC_NAME
    names: dict[str, int] = {}
    for t in content.tags:
        key = t.name.lower()
        names[key] = names.get(key, 0) + 1
        if not name_re.match(t.name):
            add("error", f"tag {t.name}", "Nom invalide (lettres/chiffres/_, ne commence pas par un chiffre"
                + (", 40 caractères max)." if vendor == "rockwell" else ")."))
        elif vendor == "rockwell" and ("__" in t.name or t.name.endswith("_")):
            add("error", f"tag {t.name}", "Rockwell interdit « __ » et un « _ » final dans un nom.")
        if vendor != "rockwell" and re.match(r"^\d", t.name):
            add("error", f"tag {t.name}", "Le nom ne peut pas commencer par un chiffre.")
        if _base_type(t.data_type) not in BASE_TYPES[vendor]:
            add("warning", f"tag {t.name}", f"Type « {t.data_type} » hors de la liste courante pour ce fabricant (UDT ou type personnalisé ?).")
        if t.initial is not None and _base_type(t.data_type) in {"BOOL", "SINT", "INT", "DINT", "LINT", "REAL", "UINT", "UDINT"}:
            if not re.match(r"^-?\d+(\.\d+)?([eE][-+]?\d+)?$|^(true|false)$", t.initial, re.I):
                add("error", f"tag {t.name}", f"Valeur initiale « {t.initial} » invalide pour {t.data_type}.")
    for n, c in names.items():
        if c > 1:
            add("error", f"tag {n}", "Nom de tag en double.")

    if not content.routines:
        add("info", "", "Aucune routine.")
    rnames: dict[str, int] = {}
    known = set(names)
    coils: dict[str, list[str]] = {}

    for r in content.routines:
        where = f"routine {r.name}"
        rnames[r.name.lower()] = rnames.get(r.name.lower(), 0) + 1
        if not name_re.match(r.name):
            add("error", where, "Nom de routine invalide.")
        if vendor != "rockwell" and r.language == "RLL":
            add("warning", where, "Le ladder (RLL) n'est exporté que vers Rockwell dans cette version : cette routine sera ignorée.")
        if r.language == "RLL":
            for rung in ladder.parse_routine(r.code):
                w = f"{where}, échelon {rung['number']}"
                if "error" in rung:
                    add("error", w, rung["error"])
                    continue
                for inst in ladder.walk(rung["tree"]):
                    nm = inst["name"].upper()
                    spec = ladder.CATALOG.get(nm)
                    if spec is None:
                        add("warning", w, f"Instruction « {inst['name']} » non reconnue par l'outil (vérifier la syntaxe).")
                    elif not spec[1] <= len(inst["args"]) <= spec[2]:
                        add("error", w, f"{nm} attend {spec[1]}–{spec[2]} argument(s), {len(inst['args'])} fourni(s).")
                    for arg in inst["args"]:
                        for m in re.finditer(r"(?<![\w.])([A-Za-z_]\w*)", re.sub(r"'[^']*'", "", arg)):
                            if m.group(1).lower() not in known and m.group(1).upper() not in {"TRUE", "FALSE"}:
                                add("warning", w, f"Tag « {m.group(1)} » non déclaré dans la liste de tags (tag contrôleur, alias ou oubli ?).")
                                known.add(m.group(1).lower())  # un seul avertissement par nom
                    if nm == "OTE" and inst["args"]:
                        coils.setdefault(inst["args"][0].lower(), []).append(f"{r.name}/{rung['number']}")
        else:
            code = _strip_st(r.code)
            stack: list[str] = []
            for m in re.finditer(r"\b(END_IF|END_FOR|END_WHILE|END_CASE|END_REPEAT|IF|FOR|WHILE|CASE|REPEAT)\b", code, re.I):
                kw = m.group(1).upper()
                if kw in _OPEN:
                    stack.append(_OPEN[kw])
                elif not stack or stack.pop() != kw:
                    add("error", where, f"« {kw} » sans ouverture correspondante.")
                    stack.clear()
                    break
            for missing in stack:
                add("error", where, f"Bloc non fermé : il manque {missing}.")
            for m in re.finditer(r"^\s*([A-Za-z_]\w*)(?:\[[^\]]*\]|\.\w+)*\s*:=", code, re.M):
                if m.group(1).lower() not in known and m.group(1).upper() not in ST_KEYWORDS:
                    add("warning", where, f"Affectation à « {m.group(1)} » : tag non déclaré.")
                    known.add(m.group(1).lower())
            if code.strip() and not code.rstrip().endswith((";", "END_IF", "END_FOR", "END_WHILE", "END_CASE", "END_REPEAT")):
                add("warning", where, "La routine ne se termine pas par « ; » (instruction incomplète ?).")

    for n, c in rnames.items():
        if c > 1:
            add("error", f"routine {n}", "Nom de routine en double.")
    for tag, places in coils.items():
        if len(places) > 1:
            add("warning", "ladder", f"Double bobine : {tag} est piloté par OTE à plusieurs endroits ({', '.join(places)}). Seul le dernier échelon scruté gagne.")
    return issues
