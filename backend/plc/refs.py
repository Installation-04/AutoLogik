"""Références de format : analyse d'un export réel (L5X, PLCopen XML, SCL…) fourni par l'utilisateur.

L'application ne connaît pas par cœur la structure exacte de chaque version des logiciels : on la lit dans un vrai fichier
exporté par SA version, puis on s'en sert (1) pour reprendre les attributs d'en-tête (révision, schéma, options d'export),
(2) pour comparer ce que l'application génère à ce que ton logiciel écrit, (3) comme contexte pour l'IA.
"""
import re
import xml.etree.ElementTree as ET
from collections import OrderedDict

MAX_BYTES = 8_000_000
MAX_PATHS = 600
_SAMPLE_TAGS = ("Controller", "DataType", "Tag", "AddOnInstructionDefinition", "Parameter", "Routine", "Rung", "Program",
                "pou", "variable", "interface", "contentHeader", "fileHeader", "project")


class RefError(ValueError):
    pass


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _walk(el: ET.Element, path: str, paths: OrderedDict) -> None:
    here = f"{path}/{_local(el.tag)}"
    info = paths.setdefault(here, {"count": 0, "attrs": {}})
    info["count"] += 1
    for k, v in el.attrib.items():
        vals = info["attrs"].setdefault(_local(k), [])
        if v not in vals and len(vals) < 4:
            vals.append(v[:60])
    for c in el:
        _walk(c, here, paths)


def _trim(xml: str, n: int = 700) -> str:
    xml = re.sub(r"\s+", " ", xml).strip()
    return xml if len(xml) <= n else xml[:n] + " …"


def analyze(filename: str, data: bytes) -> dict:
    if len(data) > MAX_BYTES:
        raise RefError("Fichier trop volumineux (> 8 Mo) : exporte un petit programme de référence.")
    head = data[:4000].lower()
    if b"<!doctype" in head or b"<!entity" in head:
        raise RefError("Fichier XML refusé (déclaration DOCTYPE/ENTITY).")
    text = data.decode("utf-8", errors="replace")
    if not text.lstrip("\ufeff \r\n\t").startswith("<"):
        lines = [ln for ln in text.splitlines() if ln.strip()]
        header = [ln for ln in lines[:40] if ln.lstrip().startswith(("//", "(*", "#"))]
        return {"kind": "text", "meta": {"lignes": len(lines)}, "paths": {}, "samples": {"en-tête": _trim("\n".join(header) or "\n".join(lines[:8]), 900)}, "summary": "Fichier texte (SCL/ST)."}
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise RefError(f"XML invalide : {exc}") from exc
    rootname = _local(root.tag)
    kind = "l5x" if rootname == "RSLogix5000Content" else "plcopen" if rootname == "project" else "xml"
    paths: OrderedDict = OrderedDict()
    _walk(root, "", paths)
    meta = {_local(k): v for k, v in root.attrib.items()}
    meta["racine"] = rootname
    if "}" in root.tag:
        meta["espace_de_noms"] = root.tag.split("}")[0][1:]
    ctrl = root.find("Controller") if kind == "l5x" else None
    if ctrl is not None:
        meta["Controller"] = {k: v for k, v in ctrl.attrib.items() if k != "Name"}
    samples: dict[str, str] = {}
    for el in root.iter():
        n = _local(el.tag)
        if n in _SAMPLE_TAGS and n not in samples:
            samples[n] = _trim(ET.tostring(el, encoding="unicode"))
    paths_out = dict(list(paths.items())[:MAX_PATHS])
    return {"kind": kind, "meta": meta, "paths": paths_out, "samples": samples, "summary": summarize(kind, meta, paths_out, samples)}


def summarize(kind: str, meta: dict, paths: dict, samples: dict) -> str:
    """Résumé compact (pour l'IA) : en-tête + exemples d'éléments réels."""
    lines = [f"Format {kind}. En-tête : " + ", ".join(f"{k}={v}" for k, v in meta.items() if isinstance(v, str))[:500]]
    for k in ("Tag", "DataType", "Routine", "Rung", "AddOnInstructionDefinition", "pou"):
        if k in samples:
            lines.append(f"Exemple <{k}> : {samples[k][:400]}")
    return "\n".join(lines)[:2500]


def compare(ref: dict, generated: str) -> dict:
    """Écarts structurels entre ce que l'application génère et la référence (éléments/attributs, valeurs d'en-tête)."""
    if ref["kind"] == "text":
        return {"available": False, "note": "La référence est un fichier texte : pas de comparaison structurelle.", "items": []}
    try:
        root = ET.fromstring(generated.encode("utf-8"))
    except ET.ParseError:
        return {"available": False, "note": "Le fichier généré n'est pas du XML.", "items": []}
    gen: OrderedDict = OrderedDict()
    _walk(root, "", gen)
    rp = ref["paths"]
    items = []
    for path, info in gen.items():
        if path not in rp:
            items.append({"level": "info", "path": path, "text": "Élément absent de ta référence (normal si ta référence ne l'utilise pas)."})
            continue
        ra = rp[path]["attrs"]
        for a in info["attrs"]:
            if a not in ra:
                items.append({"level": "warn", "path": path, "text": f"Attribut « {a} » généré mais absent de ta référence."})
        for a in ra:
            if a not in info["attrs"]:
                items.append({"level": "warn", "path": path, "text": f"Attribut « {a} » présent dans ta référence mais non généré (exemple : {ra[a][0]!r})."})
    for a, v in root.attrib.items():
        rv = ref["meta"].get(_local(a))
        if rv is not None and rv != v and _local(a) in ("SchemaRevision", "SoftwareRevision", "ExportOptions", "TargetType"):
            items.append({"level": "warn", "path": "/" + _local(root.tag), "text": f"{a} : généré « {v} », référence « {rv} »."})
    order = {"warn": 0, "info": 1}
    items.sort(key=lambda i: order[i["level"]])
    return {"available": True, "items": items[:200], "warnings": sum(i["level"] == "warn" for i in items), "infos": sum(i["level"] == "info" for i in items)}


def root_overrides(ref: dict | None) -> dict:
    """Attributs de l'en-tête à reprendre de la référence pour un L5X."""
    if not ref or ref.get("kind") != "l5x":
        return {}
    m = ref["meta"]
    return {k: m[k] for k in ("SchemaRevision", "SoftwareRevision", "ExportOptions") if isinstance(m.get(k), str) and m[k]}
