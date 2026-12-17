"""Analyse du texte neutre des échelons Logix (ex. ``XIC(Start)[XIO(Stop),XIC(Run)]OTE(Motor);``).

Produit un arbre utilisé pour l'aperçu graphique (ladder) et pour la validation.
"""
import re

IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

# nom -> (type d'élément pour l'affichage, nb min d'arguments, nb max)
CATALOG: dict[str, tuple[str, int, int]] = {
    "XIC": ("contact", 1, 1), "XIO": ("contact_nc", 1, 1), "ONS": ("block", 1, 1),
    "OSR": ("block", 2, 2), "OSF": ("block", 2, 2),
    "EQU": ("compare", 2, 2), "NEQ": ("compare", 2, 2), "LES": ("compare", 2, 2),
    "LEQ": ("compare", 2, 2), "GRT": ("compare", 2, 2), "GEQ": ("compare", 2, 2), "LIM": ("compare", 3, 3),
    "CMP": ("compare", 1, 1),
    "OTE": ("coil", 1, 1), "OTL": ("coil_l", 1, 1), "OTU": ("coil_u", 1, 1),
    "TON": ("block", 3, 3), "TOF": ("block", 3, 3), "RTO": ("block", 3, 3),
    "CTU": ("block", 3, 3), "CTD": ("block", 3, 3), "RES": ("block", 1, 1),
    "MOV": ("block", 2, 2), "CLR": ("block", 1, 1), "NEG": ("block", 2, 2), "ABS": ("block", 2, 2),
    "ADD": ("block", 3, 3), "SUB": ("block", 3, 3), "MUL": ("block", 3, 3), "DIV": ("block", 3, 3),
    "MOD": ("block", 3, 3), "SQR": ("block", 2, 2), "CPT": ("block", 2, 2),
    "AND": ("block", 3, 3), "OR": ("block", 3, 3), "XOR": ("block", 3, 3), "NOT": ("block", 2, 2),
    "COP": ("block", 3, 3), "FLL": ("block", 3, 3), "TOD": ("block", 2, 2), "FRD": ("block", 2, 2),
    "JSR": ("block", 1, 9), "SBR": ("block", 0, 9), "RET": ("block", 0, 9), "NOP": ("block", 0, 0),
    "AFI": ("block", 0, 0), "MSG": ("block", 1, 1), "GSV": ("block", 4, 4), "SSV": ("block", 4, 4),
    "SCL": ("block", 5, 5), "MVM": ("block", 3, 3), "ALM": ("block", 1, 12), "PID": ("block", 1, 3),
}
INPUT_KINDS = {"contact", "contact_nc", "compare"}
OUTPUT_KINDS = {"coil", "coil_l", "coil_u"}


class LadderError(ValueError):
    pass


def split_rungs(code: str) -> list[dict]:
    """Découpe le texte d'une routine RLL en échelons ``{number, comment, text, error?}``."""
    rungs: list[dict] = []
    comment: list[str] = []
    buf: list[str] = []
    depth = 0
    in_str = False

    def flush(terminated: bool) -> None:
        text = "".join(buf).strip()
        if text:
            r = {"number": len(rungs), "comment": "\n".join(comment).strip(), "text": text + (";" if terminated else "")}
            if not terminated:
                r["error"] = "Échelon non terminé : il manque un ';'"
            rungs.append(r)
            comment.clear()
        buf.clear()

    for line in code.splitlines():
        stripped = line.strip()
        if not "".join(buf).strip() and not depth and stripped.startswith("//"):
            comment.append(stripped[2:].strip())
            continue
        for ch in line:
            if ch == "'" :
                in_str = not in_str
            if not in_str:
                if ch in "([":
                    depth += 1
                elif ch in ")]":
                    depth = max(0, depth - 1)
                elif ch == ";" and depth == 0:
                    flush(True)
                    continue
            buf.append(ch)
        if "".join(buf).strip():
            buf.append(" ")
    flush(False)
    return rungs


class _Parser:
    def __init__(self, text: str):
        self.s = text.strip().rstrip(";").strip()
        self.i = 0

    def ws(self) -> None:
        while self.i < len(self.s) and self.s[self.i].isspace():
            self.i += 1

    def seq(self, stop: str) -> dict:
        items: list[dict] = []
        while True:
            self.ws()
            if self.i >= len(self.s) or self.s[self.i] in stop:
                break
            items.append(self.branch() if self.s[self.i] == "[" else self.inst())
        return {"type": "seq", "items": items}

    def branch(self) -> dict:
        self.i += 1  # [
        paths = []
        while True:
            paths.append(self.seq(",]"))
            self.ws()
            if self.i >= len(self.s):
                raise LadderError("Branche '[' non fermée")
            c = self.s[self.i]
            self.i += 1
            if c == "]":
                break
        return {"type": "branch", "paths": paths}

    def inst(self) -> dict:
        m = IDENT.match(self.s, self.i)
        if not m:
            raise LadderError(f"Caractère inattendu « {self.s[self.i]} » (position {self.i + 1})")
        name = m.group(0)
        self.i = m.end()
        self.ws()
        if self.i >= len(self.s) or self.s[self.i] != "(":
            raise LadderError(f"{name} : parenthèse '(' attendue")
        depth, start, args, in_str = 0, self.i + 1, [], False
        j = self.i
        sq = 0
        while j < len(self.s):
            ch = self.s[j]
            if ch == "'":
                in_str = not in_str
            elif not in_str:
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth == 0:
                        break
                elif ch == "[":
                    sq += 1
                elif ch == "]":
                    sq -= 1
                elif ch == "," and depth == 1 and sq == 0:
                    args.append(self.s[start:j].strip())
                    start = j + 1
            j += 1
        else:
            raise LadderError(f"{name} : parenthèse ')' manquante")
        last = self.s[start:j].strip()
        if last or args:
            args.append(last)
        self.i = j + 1
        kind = CATALOG.get(name.upper(), ("block", 0, 99))[0]
        return {"type": "inst", "name": name, "args": args, "kind": kind}


def parse_rung(text: str) -> dict:
    p = _Parser(text)
    tree = p.seq("")
    p.ws()
    if p.i < len(p.s):
        raise LadderError(f"Caractère inattendu « {p.s[p.i]} » (position {p.i + 1})")
    if not tree["items"]:
        raise LadderError("Échelon vide")
    return tree


def walk(node: dict):
    """Itère sur toutes les instructions d'un arbre."""
    if node["type"] == "inst":
        yield node
    elif node["type"] == "seq":
        for it in node["items"]:
            yield from walk(it)
    else:
        for p in node["paths"]:
            yield from walk(p)


def parse_routine(code: str) -> list[dict]:
    out = []
    for r in split_rungs(code):
        if "error" not in r:
            try:
                r["tree"] = parse_rung(r["text"])
            except LadderError as exc:
                r["error"] = str(exc)
        out.append(r)
    return out
