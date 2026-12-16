"""Renommage d'un tag dans tout le programme (liste de tags + code ladder / FBD / ST)."""
import re

from backend.plc.ir import ProgramContent

VALID = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,39}$")


def _paren_depth(text: str, pos: int) -> int:
    return text.count("(", 0, pos) - text.count(")", 0, pos)


def _sub_code(code: str, old: str, new: str) -> tuple[str, int]:
    count = 0
    pat = re.compile(rf"(?<![\w.#$])({re.escape(old)})(?!\w)", re.I)

    def repl(m: re.Match) -> str:
        nonlocal count
        # « Param := valeur » / « Sortie => x » dans un appel : nom de paramètre, pas un tag
        if re.match(r"\s*(:=|=>)", code[m.end():m.end() + 6]) and _paren_depth(code, m.start()) > 0:
            return m.group(0)
        count += 1
        return new

    return pat.sub(repl, code), count


def rename_tag(content: ProgramContent, old: str, new: str) -> tuple[ProgramContent, dict]:
    old, new = old.strip(), new.strip()
    if not any(t.name == old for t in content.tags):
        raise ValueError(f"Tag « {old} » introuvable.")
    if not VALID.match(new):
        raise ValueError("Nouveau nom invalide : lettres, chiffres et _, commence par une lettre ou _, 40 caractères max.")
    if new.lower() != old.lower() and any(t.name.lower() == new.lower() for t in content.tags):
        raise ValueError(f"Le tag « {new} » existe déjà.")
    out = content.model_copy(deep=True)
    out.tags = [t.model_copy(update={"name": new}) if t.name == old else t for t in out.tags]
    per: dict[str, int] = {}
    for r in out.routines:
        r.code, n = _sub_code(r.code, old, new)
        if n:
            per[r.name] = n
    return out, {"occurrences": sum(per.values()), "routines": per}
