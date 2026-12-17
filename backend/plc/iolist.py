"""Import d'une liste d'E/S (CSV / XLSX) vers des tags : détection des colonnes, direction et type déduits de l'adresse ou du type de signal."""
import re
import unicodedata

from backend.docs import DocError, table_rows
from backend.plc.ir import Tag

_COLS = {
    "name": {"name", "tag", "tagname", "nom", "nomdutag", "symbole", "symbol", "variable", "signal", "identifiant", "repere"},
    "address": {"address", "adresse", "addr", "channel", "canal", "point", "adresseplc", "adresses"},
    "data_type": {"type", "datatype", "typededonnees", "typedonnee", "typedevariable"},
    "description": {"description", "commentaire", "comment", "desc", "designation", "libelle", "remarque"},
    "signal": {"io", "es", "e/s", "i/o", "inout", "sens", "direction", "typedesignal", "signaltype", "iotype", "typeio"},
    "initial": {"initial", "valeurinitiale", "initialvalue", "default", "defaut"},
}
_INPUT = {"DI", "AI", "IN", "INPUT", "ENTREE", "E", "I", "ENTREES"}
_OUTPUT = {"DO", "AO", "OUT", "OUTPUT", "SORTIE", "S", "O", "Q", "SORTIES"}


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[\s_\-.]+", "", s)


def _tag_name(raw: str) -> str:
    s = unicodedata.normalize("NFKD", raw.strip()).encode("ascii", "ignore").decode()
    s = re.sub(r"[^A-Za-z0-9_]+", "_", s).strip("_")
    if s and s[0].isdigit():
        s = "_" + s
    return s[:40]


def _direction(signal: str, address: str) -> str:
    sig = _norm(signal).upper()
    if sig in _INPUT:
        return "input"
    if sig in _OUTPUT:
        return "output"
    a = address.upper().replace(" ", "")
    if re.match(r"^(%?[IE][XBWD]?\d|%?I[.:]|I\d|E\d|LOCAL:\d+:I\b|.*:I\.)", a):
        return "input"
    if re.match(r"^(%?[QA][XBWD]?\d|%?Q[.:]|Q\d|A\d|O\d|LOCAL:\d+:O\b|.*:O\.)", a):
        return "output"
    return "local"


def _type(explicit: str, signal: str, address: str) -> str | None:
    if explicit.strip():
        return explicit.strip()
    sig = _norm(signal).upper()
    if sig in ("DI", "DO"):
        return "BOOL"
    if sig in ("AI", "AO"):
        return "INT"
    a = address.upper()
    if re.search(r"%[IQ]W|%[IQ]D|\bIW\d|\bQW\d", a):
        return "INT"
    if re.search(r"%[IQ]X|\.DATA\.\d|%[IQ]\d+\.\d|\bI\d+\.\d|\bQ\d+\.\d", a):
        return "BOOL"
    return None


def parse(filename: str, data: bytes) -> dict:
    try:
        sheets = table_rows(filename, data)
    except DocError:
        raise
    warnings: list[str] = []
    for rows in sheets:
        for hi, header in enumerate(rows[:10]):
            idx: dict[str, int] = {}
            for ci, h in enumerate(header):
                n = _norm(h)
                for field, names in _COLS.items():
                    if field not in idx and (n in {_norm(x) for x in names}):
                        idx[field] = ci
            if "name" in idx or ("address" in idx and "description" in idx):
                return _rows_to_tags(rows[hi + 1:], idx, warnings)
    raise DocError("Colonnes introuvables : la première ligne doit contenir au moins « Nom » (ou Tag / Symbole) ; optionnelles : Adresse, Type, Description, E/S (DI/DO/AI/AO).")


def _rows_to_tags(rows: list[list[str]], idx: dict[str, int], warnings: list[str]) -> dict:
    get = lambda r, k: (r[idx[k]].strip() if k in idx and idx[k] < len(r) else "")  # noqa: E731
    tags: list[dict] = []
    seen: set[str] = set()
    skipped = defaulted = renamed = 0
    for n, r in enumerate(rows, 1):
        raw = get(r, "name") or get(r, "address")
        if not raw:
            skipped += 1
            continue
        name = _tag_name(raw)
        if not name:
            skipped += 1
            warnings.append(f"Ligne {n} ignorée : nom « {raw} » inutilisable.")
            continue
        if name != raw:
            renamed += 1
        if name.lower() in seen:
            skipped += 1
            warnings.append(f"« {name} » en double : seule la première ligne est gardée.")
            continue
        seen.add(name.lower())
        address, signal = get(r, "address"), get(r, "signal")
        dt = _type(get(r, "data_type"), signal, address)
        if dt is None:
            dt, defaulted = "BOOL", defaulted + 1
        tags.append(Tag(name=name, data_type=dt, description=get(r, "description"), initial=get(r, "initial") or None,
                        direction=_direction(signal, address), address=address if "address" in idx else "").model_dump())
    if renamed:
        warnings.append(f"{renamed} nom(s) corrigé(s) (espaces, accents ou caractères interdits remplacés par « _ »).")
    if defaulted:
        warnings.append(f"{defaulted} tag(s) sans type reconnu : BOOL par défaut, à vérifier.")
    return {"tags": tags, "skipped": skipped, "warnings": warnings[:30]}
