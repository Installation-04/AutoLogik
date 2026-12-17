"""Extraction de texte d'un document téléversé (devis, cahier des charges). Aucune donnée n'est conservée : seul le texte est renvoyé."""
import io
import re
import zipfile
from xml.etree import ElementTree as ET

MAX_BYTES = 15 * 1024 * 1024
MAX_CHARS = 120_000
TEXT_EXT = {".txt", ".md", ".csv", ".tsv", ".json", ".log", ".xml"}
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


class DocError(ValueError):
    pass


def _decode(data: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


def _docx(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if "word/document.xml" not in z.namelist():
            raise DocError("Fichier .docx invalide.")
        root = ET.fromstring(z.read("word/document.xml"))
    lines = []
    for p in root.iter(f"{_W}p"):
        txt = "".join(
            (t.text or "") if t.tag == f"{_W}t" else "\t" for t in p.iter() if t.tag in (f"{_W}t", f"{_W}tab"))
        lines.append(txt)
    return "\n".join(lines)


def _col(ref: str) -> int:
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def _xlsx_sheets(data: bytes) -> list[list[list[str]]]:
    """Feuilles du classeur sous forme de lignes de cellules (texte)."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = z.namelist()
        shared: list[str] = []
        if "xl/sharedStrings.xml" in names:
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(f"{_S}si"):
                shared.append("".join(t.text or "" for t in si.iter(f"{_S}t")))
        sheets = sorted((n for n in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)), key=lambda n: int(re.findall(r"\d+", n)[-1]))
        if not sheets:
            raise DocError("Fichier .xlsx invalide.")
        out = []
        for name in sheets:
            rows = []
            for row in ET.fromstring(z.read(name)).iter(f"{_S}row"):
                cells: dict[int, str] = {}
                for c in row.iter(f"{_S}c"):
                    v = c.find(f"{_S}v")
                    if c.get("t") == "inlineStr":
                        val = "".join(t.text or "" for t in c.iter(f"{_S}t"))
                    elif v is None or v.text is None:
                        continue
                    elif c.get("t") == "s":
                        val = shared[int(v.text)] if int(v.text) < len(shared) else ""
                    else:
                        val = v.text
                    cells[_col(c.get("r", "A1"))] = val
                if cells:
                    rows.append([cells.get(k, "") for k in range(max(cells) + 1)])
            out.append(rows)
        return out


def _xlsx(data: bytes) -> str:
    lines = []
    for i, rows in enumerate(_xlsx_sheets(data), 1):
        lines.append(f"## Feuille {i}")
        lines += ["\t".join(r) for r in rows]
    return "\n".join(lines)


def table_rows(filename: str, data: bytes) -> list[list[list[str]]]:
    """Tableaux (une liste de lignes par feuille) d'un CSV/TSV ou d'un XLSX."""
    import csv
    if len(data) > MAX_BYTES:
        raise DocError(f"Fichier trop volumineux (max {MAX_BYTES // 1024 // 1024} Mo).")
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    try:
        if ext == ".xlsx":
            return _xlsx_sheets(data)
        if ext in (".csv", ".tsv", ".txt"):
            text = _decode(data)
            try:
                dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
            except csv.Error:
                dialect = csv.excel
            return [[[c.strip() for c in row] for row in csv.reader(io.StringIO(text), dialect) if any(c.strip() for c in row)]]
    except zipfile.BadZipFile as exc:
        raise DocError("Fichier corrompu ou format incorrect.") from exc
    except ET.ParseError as exc:
        raise DocError("Contenu XML illisible dans le fichier.") from exc
    raise DocError("Format non supporté : utilise un fichier CSV ou XLSX.")


def _pdf(data: bytes) -> tuple[str, int]:
    from pypdf import PdfReader
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise DocError("PDF protégé par mot de passe.")
        pages = [(p.extract_text() or "") for p in reader.pages]
    except DocError:
        raise
    except Exception as exc:  # noqa: BLE001 — pypdf lève des erreurs variées sur les fichiers abîmés
        raise DocError(f"PDF illisible : {exc}") from exc
    if not "".join(pages).strip():
        raise DocError("Ce PDF ne contient pas de texte (document numérisé ?). L'OCR n'est pas supporté : copie le texte à la main ou fournis une version texte.")
    return "\n\n".join(f"[page {i}]\n{t}" for i, t in enumerate(pages, 1) if t.strip()), len(pages)


def extract(filename: str, data: bytes) -> dict:
    if len(data) > MAX_BYTES:
        raise DocError(f"Fichier trop volumineux (max {MAX_BYTES // 1024 // 1024} Mo).")
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    pages = None
    try:
        if ext in TEXT_EXT:
            text = _decode(data)
        elif ext == ".docx":
            text = _docx(data)
        elif ext == ".xlsx":
            text = _xlsx(data)
        elif ext == ".pdf":
            text, pages = _pdf(data)
        else:
            raise DocError("Format non supporté. Formats acceptés : PDF (avec texte), DOCX, XLSX, TXT, MD, CSV. Pour un .doc/.xls, enregistre-le en .docx/.xlsx.")
    except zipfile.BadZipFile as exc:
        raise DocError("Fichier corrompu ou format incorrect.") from exc
    except ET.ParseError as exc:
        raise DocError("Contenu XML illisible dans le fichier.") from exc
    text = re.sub(r"\n{3,}", "\n\n", text.replace("\r\n", "\n").replace("\r", "\n")).strip()
    if not text:
        raise DocError("Aucun texte trouvé dans ce fichier.")
    truncated = len(text) > MAX_CHARS
    return {"name": filename, "text": text[:MAX_CHARS], "chars": len(text), "truncated": truncated, "pages": pages}
