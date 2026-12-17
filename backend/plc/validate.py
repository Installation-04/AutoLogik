"""Contrôles statiques. Ils ne remplacent ni la compilation dans l'IDE du fabricant ni une revue humaine."""
import re

from backend.plc import convert, fbd, ladder
from backend.plc.ir import AOI, Issue, ProgramContent, Routine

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
    aoi_names = {a.name.lower(): a for a in content.aois}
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
        if _base_type(t.data_type) not in BASE_TYPES[vendor] and _base_type(t.data_type).lower() not in aoi_names:
            add("warning", f"tag {t.name}", f"Type « {t.data_type} » hors de la liste courante pour ce fabricant (UDT ou type personnalisé ?).")
        if t.initial is not None and _base_type(t.data_type) in {"BOOL", "SINT", "INT", "DINT", "LINT", "REAL", "UINT", "UDINT"}:
            if not re.match(r"^-?\d+(\.\d+)?([eE][-+]?\d+)?$|^(true|false)$", t.initial, re.I):
                add("error", f"tag {t.name}", f"Valeur initiale « {t.initial} » invalide pour {t.data_type}.")
    for n, c in names.items():
        if c > 1:
            add("error", f"tag {n}", "Nom de tag en double.")

    if not content.routines and not content.aois:
        add("info", "", "Aucune routine.")
    rnames: dict[str, int] = {}
    known = set(names)
    coils: dict[str, list[str]] = {}
    for r in content.routines:
        rnames[r.name.lower()] = rnames.get(r.name.lower(), 0) + 1
    _routines(vendor, content.routines, known, content, add, coils, name_re, "")

    anames: dict[str, int] = {}
    for a in content.aois:
        w = f"AOI {a.name}"
        anames[a.name.lower()] = anames.get(a.name.lower(), 0) + 1
        if not name_re.match(a.name):
            add("error", w, "Nom d'AOI invalide.")
        if a.name.upper() in ladder.CATALOG or a.name.upper() in fbd.BLOCKS:
            add("error", w, "Le nom d'une AOI ne peut pas être celui d'une instruction ou d'un bloc standard.")
        seen: dict[str, int] = {}
        for item in [*(p.name for p in a.parameters), *(t.name for t in a.locals)]:
            seen[item.lower()] = seen.get(item.lower(), 0) + 1
            if not name_re.match(item):
                add("error", w, f"Nom de paramètre/variable invalide : « {item} ».")
        for n, c in seen.items():
            if c > 1:
                add("error", w, f"« {n} » est déclaré plusieurs fois (paramètres et variables locales partagent le même espace de noms).")
        if not a.parameters:
            add("warning", w, "Aucun paramètre : l'AOI ne pourra rien recevoir ni renvoyer.")
        if not a.routines:
            add("warning", w, "L'AOI n'a pas de logique.")
        scope = {n for n in seen} | {"enablein", "enableout"}
        local_coils: dict[str, list[str]] = {}
        _routines(vendor, a.routines, scope, content, add, local_coils, name_re, f"{w} / ")
        for tag, places in local_coils.items():
            if len(places) > 1:
                add("warning", w, f"Double bobine dans l'AOI : {tag} ({', '.join(places)}).")
    for n, c in anames.items():
        if c > 1:
            add("error", f"AOI {n}", "Nom d'AOI en double.")

    for n, c in rnames.items():
        if c > 1:
            add("error", f"routine {n}", "Nom de routine en double.")
    for tag, places in coils.items():
        if len(places) > 1:
            add("warning", "ladder", f"Double bobine : {tag} est piloté par OTE à plusieurs endroits ({', '.join(places)}). Seul le dernier échelon scruté gagne.")
    return issues


def _routines(vendor: str, routines: list[Routine], known: set[str], content: ProgramContent, add, coils: dict, name_re, prefix: str) -> None:
    aoi_names = {a.name.lower(): a for a in content.aois}
    known = set(known)
    for r in routines:
        where = f"{prefix}routine {r.name}"
        if not name_re.match(r.name):
            add("error", where, "Nom de routine invalide.")
        if vendor != "rockwell" and r.language in ("RLL", "FBD"):
            code, warns = convert.routine_to_st(r, content.tags, content.aois)
            add("info", where, f"{'Ladder' if r.language == 'RLL' else 'FBD'} : converti en texte structuré à l'export pour ce fabricant (à relire).")
            for w in warns:
                add("warning", where, w)
        if r.language == "RLL":
            for rung in ladder.parse_routine(r.code):
                w = f"{where}, échelon {rung['number']}"
                if "error" in rung:
                    add("error", w, rung["error"])
                    continue
                for inst in ladder.walk(rung["tree"]):
                    nm = inst["name"].upper()
                    spec = ladder.CATALOG.get(nm)
                    aoi = aoi_names.get(inst["name"].lower())
                    if aoi is not None:
                        n_params = len([p for p in aoi.parameters if p.required or p.visible or p.usage == "inout"])
                        if not 1 <= len(inst["args"]) <= 1 + len(aoi.parameters):
                            add("error", w, f"{aoi.name} attend l'instance puis {n_params} paramètre(s) max, {len(inst['args']) - 1} fourni(s).")
                        if inst["args"] and inst["args"][0].lower() not in known:
                            add("warning", w, f"Instance « {inst['args'][0]} » de {aoi.name} non déclarée dans les tags.")
                    elif spec is None:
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
        elif r.language == "FBD":
            g = fbd.parse(r.code, content.aois)
            cat = fbd.catalog(content.aois)
            for e in g.errors:
                add(e["level"], f"{where}, réseau {e['net']}", e["message"])
            nodes = {n["id"]: n for n in g.nodes}
            wired = {(e["to"], e["to_pin"]) for e in g.edges}
            for n in g.nodes:
                if n["kind"] == "block":
                    if n["stateful"] and not n["inst"]:
                        add("error", f"{where}, réseau {n['net']}", f"{n['type']} garde un état : écris « Nom: {n['type']}(…); » pour lui donner une instance (et déclare le tag).")
                    if n["inst"] and n["inst"].lower() not in known and not (vendor == "rockwell" and cat.get(n["type"].upper()) and cat[n["type"].upper()].rockwell is None):
                        add("warning", f"{where}, réseau {n['net']}", f"Instance « {n['inst']} » non déclarée dans les tags (type {n['type']}).")
                        known.add(n["inst"].lower())
                    if n["type"].lower() not in aoi_names:
                        for pin in n["ins"]:
                            if (n["id"], pin) not in wired and pin not in ("RESET", "LOAD"):
                                add("warning", f"{where}, réseau {n['net']}", f"{n['type']} : entrée {pin} non câblée.")
                    if vendor == "rockwell" and not (cat.get(n["type"].upper()) and cat[n["type"].upper()].rockwell):
                        add("error", f"{where}, réseau {n['net']}", f"Le bloc « {n['type']} » n'est pas supporté en FBD Rockwell par l'export (utilise ST ou ladder).")
                elif not n.get("literal") and n["label"].lower().split(".")[0].split("[")[0] not in known:
                    add("warning", f"{where}, réseau {n['net']}", f"Tag « {n['label']} » non déclaré dans la liste de tags.")
                    known.add(n["label"].lower().split(".")[0].split("[")[0])
            _ = nodes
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
