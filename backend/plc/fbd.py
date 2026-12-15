"""Diagramme de blocs fonctionnels (FBD) sous forme de texte neutre, analysé en graphe.

Format (une instruction par ``;``, ``//`` avant une instruction = commentaire du réseau) :

    Run_Req := OR(AND(Start_PB, NOT(Stop_PB)), Run_Req);
    T1: TON(IN := Run_Req, PT := T#3s);        // bloc avec mémoire : il faut un nom d'instance
    Motor_Run := T1.Q;                          // lecture d'une sortie de l'instance

Un réseau = une instruction. Le graphe sert à l'aperçu, à la validation, à l'export FBD natif
(PLCopen XML, L5X) et à la conversion en texte structuré (Siemens SCL, ST générique).
"""
import re
from dataclasses import dataclass, field

from backend.plc.ir import AOI

TOKEN = re.compile(r"\s*(:=|[A-Za-z_]\w*#[\w.:]+|\d+(?:\.\d+)?(?:[eE][-+]?\d+)?|[A-Za-z_]\w*(?:\[[^\]]*\])?|[(),:.]|-)")


@dataclass
class BlockDef:
    ins: list[str]
    outs: list[str]
    stateful: bool = False
    variadic: bool = False
    st: str = ""                 # modèle d'expression ST (blocs sans mémoire)
    rockwell: dict | None = None  # {"type": ..., "in": {pin: pin}, "out": {pin: pin}, "operand": bool}


def _cmp(op: str, rtype: str) -> BlockDef:
    return BlockDef(["IN1", "IN2"], ["OUT"], st=f"({{0}} {op} {{1}})",
                    rockwell={"type": rtype, "in": {"IN1": "SourceA", "IN2": "SourceB"}, "out": {"OUT": "Out"}})


def _math(op: str, rtype: str) -> BlockDef:
    return BlockDef(["IN1", "IN2"], ["OUT"], st=f"({{0}} {op} {{1}})",
                    rockwell={"type": rtype, "in": {"IN1": "SourceA", "IN2": "SourceB"}, "out": {"OUT": "Dest"}})


BLOCKS: dict[str, BlockDef] = {
    "AND": BlockDef(["IN1", "IN2"], ["OUT"], variadic=True, st=" AND ", rockwell={"type": "AND", "in": {}, "out": {"OUT": "Out"}}),
    "OR": BlockDef(["IN1", "IN2"], ["OUT"], variadic=True, st=" OR ", rockwell={"type": "OR", "in": {}, "out": {"OUT": "Out"}}),
    "XOR": BlockDef(["IN1", "IN2"], ["OUT"], variadic=True, st=" XOR ", rockwell={"type": "XOR", "in": {}, "out": {"OUT": "Out"}}),
    "NOT": BlockDef(["IN"], ["OUT"], st="NOT {0}", rockwell={"type": "NOT", "in": {"IN": "In"}, "out": {"OUT": "Out"}}),
    "ADD": _math("+", "ADD"), "SUB": _math("-", "SUB"), "MUL": _math("*", "MUL"), "DIV": _math("/", "DIV"),
    "GT": _cmp(">", "GRT"), "GE": _cmp(">=", "GEQ"), "LT": _cmp("<", "LES"), "LE": _cmp("<=", "LEQ"),
    "EQ": _cmp("=", "EQU"), "NE": _cmp("<>", "NEQ"),
    "SEL": BlockDef(["G", "IN0", "IN1"], ["OUT"], st="SEL({0}, {1}, {2})"),
    "MOVE": BlockDef(["IN"], ["OUT"], st="{0}"),
    "TON": BlockDef(["IN", "PT"], ["Q", "ET"], stateful=True,
                    rockwell={"type": "TONR", "operand": True, "in": {"IN": "TimerEnable", "PT": "PRE"}, "out": {"Q": "DN", "ET": "ACC"}}),
    "TOF": BlockDef(["IN", "PT"], ["Q", "ET"], stateful=True,
                    rockwell={"type": "TOFR", "operand": True, "in": {"IN": "TimerEnable", "PT": "PRE"}, "out": {"Q": "DN", "ET": "ACC"}}),
    "CTU": BlockDef(["CU", "RESET", "PV"], ["Q", "CV"], stateful=True,
                    rockwell={"type": "CTUD", "operand": True, "in": {"CU": "CUEnable", "RESET": "Reset", "PV": "PRE"}, "out": {"Q": "DN", "CV": "ACC"}}),
    "CTD": BlockDef(["CD", "LOAD", "PV"], ["Q", "CV"], stateful=True),
    "R_TRIG": BlockDef(["CLK"], ["Q"], stateful=True),
    "F_TRIG": BlockDef(["CLK"], ["Q"], stateful=True),
}
LITERAL = re.compile(r"^(?:-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?|TRUE|FALSE|\w+#[\w.:]+)$", re.I)


class FbdError(ValueError):
    pass


def catalog(aois: list[AOI] | None = None) -> dict[str, BlockDef]:
    cat = dict(BLOCKS)
    for a in aois or []:
        ins = [p.name for p in a.parameters if p.usage in ("input", "inout")]
        outs = [p.name for p in a.parameters if p.usage in ("output", "inout")]
        cat[a.name.upper()] = BlockDef(ins, outs or ["EnableOut"], stateful=True,
                                       rockwell={"type": a.name, "aoi": True, "operand": True, "in": {}, "out": {}})
    return cat


def split(code: str) -> list[dict]:
    """Découpe en réseaux ``{number, comment, text}`` (une instruction terminée par ';')."""
    nets, comment, buf = [], [], []
    for line in code.splitlines():
        s = line.strip()
        if not buf and s.startswith("//"):
            comment.append(s[2:].strip())
            continue
        if not buf and not s:
            continue
        s = re.sub(r"\s//.*$", "", s)
        buf.append(s)
        if s.endswith(";"):
            nets.append({"number": len(nets), "comment": " ".join(comment), "text": " ".join(buf).rstrip(";").strip()})
            comment, buf = [], []
    if buf:
        nets.append({"number": len(nets), "comment": " ".join(comment), "text": " ".join(buf).strip(), "incomplete": True})
    return nets


def _tokens(text: str) -> list[str]:
    out, pos = [], 0
    text = text.strip()
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            raise FbdError(f"Caractère inattendu près de « {text[pos:pos + 12]} »")
        out.append(m.group(1))
        pos = m.end()
    return out


@dataclass
class Graph:
    nodes: list[dict] = field(default_factory=list)
    edges: list[dict] = field(default_factory=list)
    networks: list[dict] = field(default_factory=list)
    errors: list[dict] = field(default_factory=list)
    instances: dict[str, int] = field(default_factory=dict)   # nom d'instance -> id de nœud

    def dump(self) -> dict:
        return {"nodes": self.nodes, "edges": self.edges, "networks": self.networks, "errors": self.errors}


class _Parser:
    def __init__(self, g: Graph, cat: dict[str, BlockDef], net: int):
        self.g, self.cat, self.net = g, cat, net
        self.t: list[str] = []
        self.i = 0

    def peek(self, k=0):
        return self.t[self.i + k] if self.i + k < len(self.t) else None

    def take(self, exp=None):
        tok = self.peek()
        if tok is None or (exp and tok != exp):
            raise FbdError(f"« {exp} » attendu" + (f" avant « {tok} »" if tok else " en fin d'instruction"))
        self.i += 1
        return tok

    def node(self, **kw) -> int:
        n = {"id": len(self.g.nodes) + 1, "net": self.net, **kw}
        self.g.nodes.append(n)
        return n["id"]

    def edge(self, src: tuple[int, str | None], dst: int, pin: str):
        self.g.edges.append({"from": src[0], "from_pin": src[1], "to": dst, "to_pin": pin})

    def expr(self) -> tuple[int, str | None]:
        tok = self.take()
        if tok == "-" and re.match(r"^\d", self.peek() or ""):
            tok = "-" + self.take()
        if re.match(r"^[A-Za-z_]\w*$", tok) and self.peek() == "(":
            return self.call(tok, None)
        if LITERAL.match(tok):
            return self.node(kind="in", label=tok, literal=True), None
        if not re.match(r"^[A-Za-z_]\w*(\[[^\]]*\])?$", tok):
            raise FbdError(f"Opérande invalide « {tok} »")
        label = tok
        while self.peek() == "." and (self.peek(1) or "").replace("_", "a").isalnum():
            self.take(".")
            member = self.take()
            if label.lower() in self.g.instances:  # lecture d'une sortie d'instance
                return self.g.instances[label.lower()], member
            label += "." + member
        if label.lower() in self.g.instances:
            return self.g.instances[label.lower()], None
        return self.node(kind="in", label=label), None

    def call(self, typ: str, inst: str | None) -> tuple[int, str | None]:
        d = self.cat.get(typ.upper())
        self.take("(")
        args: list[tuple[str | None, tuple[int, str | None]]] = []
        while self.peek() != ")":
            name = None
            if re.match(r"^[A-Za-z_]\w*$", self.peek() or "") and self.peek(1) == ":=":
                name = self.take()
                self.take(":=")
            args.append((name, self.expr()))
            if self.peek() == ",":
                self.take(",")
            elif self.peek() != ")":
                raise FbdError(f"« , » ou « ) » attendu dans l'appel de {typ}")
        self.take(")")
        if d is None:
            d = BlockDef([n or f"IN{k + 1}" for k, (n, _) in enumerate(args)], ["OUT"])
            self.g.errors.append({"net": self.net, "level": "warning", "message": f"Bloc « {typ} » inconnu : ajoute-le comme AOI ou vérifie le nom."})
        ins = list(d.ins)
        if d.variadic and len(args) > len(ins):
            ins = [f"IN{k + 1}" for k in range(len(args))]
        shown = typ.upper() if typ.upper() in BLOCKS else (d.rockwell or {}).get("type", typ)  # AOI : nom déclaré
        nid = self.node(kind="block", type=shown, inst=inst or "", ins=ins, outs=list(d.outs),
                        stateful=d.stateful)
        pos = 0
        used = set()
        for name, src in args:
            if name:
                match = next((p for p in ins if p.lower() == name.lower()), None)
                if match is None:
                    raise FbdError(f"{typ} n'a pas d'entrée « {name} » (entrées : {', '.join(ins)})")
            else:
                while pos < len(ins) and ins[pos] in used:
                    pos += 1
                if pos >= len(ins):
                    raise FbdError(f"Trop d'arguments pour {typ} (max {len(ins)})")
                match = ins[pos]
            used.add(match)
            self.edge(src, nid, match)
        return nid, None

    def statement(self, text: str):
        self.t = _tokens(text)
        self.i = 0
        inst = None
        if self.peek(1) == ":" and self.peek(2) != "=" and re.match(r"^[A-Za-z_]\w*$", self.peek() or ""):
            inst = self.take()
            self.take(":")
            typ = self.take()
            if self.peek() != "(":
                raise FbdError("Appel de bloc attendu après le nom d'instance")
            if inst.lower() in self.g.instances:
                raise FbdError(f"Instance « {inst} » déjà déclarée")
            nid, _ = self.call(typ, inst)
            self.g.instances[inst.lower()] = nid
        else:
            target = self.take()
            if not re.match(r"^[A-Za-z_]\w*(\[[^\]]*\])?$", target):
                raise FbdError(f"Cible d'affectation invalide « {target} »")
            while self.peek() == ".":
                self.take(".")
                target += "." + self.take()
            self.take(":=")
            src = self.expr()
            oid = self.node(kind="out", label=target)
            self.edge(src, oid, "IN")
        if self.peek() is not None:
            raise FbdError(f"Texte en trop après l'instruction : « {self.peek()} »")


def parse(code: str, aois: list[AOI] | None = None) -> Graph:
    g = Graph()
    cat = catalog(aois)
    for net in split(code):
        start = len(g.nodes)
        err = None
        if net.get("incomplete"):
            err = "Instruction non terminée par « ; »."
        else:
            try:
                _Parser(g, cat, net["number"]).statement(net["text"])
            except FbdError as exc:
                err = str(exc)
        if err:
            del g.nodes[start:]
            g.edges = [e for e in g.edges if e["to"] <= start and e["from"] <= start]
            g.errors.append({"net": net["number"], "level": "error", "message": err})
        g.networks.append({"number": net["number"], "comment": net["comment"], "text": net["text"], "error": err})
    _layout(g)
    return g


def _layout(g: Graph) -> None:
    by_id = {n["id"]: n for n in g.nodes}
    feeds: dict[int, list[int]] = {}
    for e in g.edges:
        if by_id[e["from"]]["net"] == by_id[e["to"]]["net"]:  # les liens entre réseaux ne décalent pas les colonnes
            feeds.setdefault(e["to"], []).append(e["from"])
    depth: dict[int, int] = {}

    def d(nid: int, seen=()) -> int:
        if nid in depth:
            return depth[nid]
        if nid in seen:
            return 0
        srcs = feeds.get(nid, [])
        depth[nid] = 0 if not srcs else 1 + max(d(s, seen + (nid,)) for s in srcs)
        return depth[nid]

    for n in g.nodes:
        d(n["id"])
    # les sorties vont toutes dans la dernière colonne de leur réseau
    for net in g.networks:
        mine = [n for n in g.nodes if n["net"] == net["number"]]
        if not mine:
            continue
        last = max(depth[n["id"]] for n in mine)
        for n in mine:
            if n["kind"] == "out":
                depth[n["id"]] = last
    row = 0
    for net in g.networks:
        mine = [n for n in g.nodes if n["net"] == net["number"]]
        cols: dict[int, int] = {}
        for n in mine:
            c = depth[n["id"]]
            n["col"], n["row"] = c, row + cols.get(c, 0)
            cols[c] = cols.get(c, 0) + 1
        net["row"] = row
        net["rows"] = max(cols.values()) if cols else 1
        row += net["rows"]


# ───────── conversion en texte structuré ─────────

def to_st(code: str, aois: list[AOI] | None = None) -> tuple[str, list[str]]:
    """Convertit un routine FBD en ST (Siemens SCL / IEC). Retourne (code, avertissements)."""
    g = parse(code, aois)
    cat = catalog(aois)
    nodes = {n["id"]: n for n in g.nodes}
    inputs: dict[int, dict[str, tuple[int, str | None]]] = {}
    for e in g.edges:
        inputs.setdefault(e["to"], {})[e["to_pin"]] = (e["from"], e["from_pin"])
    warns = [e["message"] for e in g.errors]
    lines: list[str] = []

    def ref(src: tuple[int, str | None]) -> str:
        n = nodes[src[0]]
        if n["kind"] == "in":
            return n["label"]
        if n["kind"] == "block" and n["inst"]:
            return f"{n['inst']}.{src[1] or n['outs'][0]}"
        d = cat.get(n["type"].upper())
        ins = inputs.get(n["id"], {})
        args = [ref(ins[p]) for p in n["ins"] if p in ins]
        if d and d.st:
            if d.variadic:
                return "(" + d.st.join(args) + ")"
            if len(args) < len(n["ins"]):
                warns.append(f"Bloc {n['type']} : entrée non câblée.")
            return d.st.format(*args) if len(args) == len(n["ins"]) else f"{n['type']}({', '.join(args)})"
        return f"{n['type']}({', '.join(args)})"

    for net in g.networks:
        if net["comment"]:
            lines.append(f"// {net['comment']}")
        mine = [n for n in g.nodes if n["net"] == net["number"]]
        for n in mine:
            ins = inputs.get(n["id"], {})
            if n["kind"] == "block" and n["inst"]:
                args = ", ".join(f"{p} := {ref(ins[p])}" for p in n["ins"] if p in ins)
                lines.append(f"{n['inst']}({args});")
            elif n["kind"] == "out":
                lines.append(f"{n['label']} := {ref(ins['IN'])};")
    return "\n".join(lines), warns
