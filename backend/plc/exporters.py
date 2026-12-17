"""Registre des cibles d'export."""
import csv
import io
import json
from dataclasses import dataclass
from typing import Callable

from backend.plc import rockwell, schneider, siemens
from backend.plc.ir import ProgramContent


def generic_csv(name: str, content: ProgramContent) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\r\n")
    w.writerow(["name", "data_type", "direction", "address", "initial", "description"])
    for t in content.tags:
        w.writerow([t.name, t.data_type, t.direction, t.address, t.initial or "", t.description])
    return "﻿" + out.getvalue()  # BOM : Excel ouvre l'UTF-8 correctement


@dataclass
class Target:
    id: str
    label: str
    hint: str
    ext: str
    mime: str
    vendors: tuple[str, ...]
    build: Callable[..., str]


def _root(o: dict) -> dict:
    ro = o.get("root_overrides") or {}
    out = {}
    if ro.get("SchemaRevision"):
        out["schema"] = ro["SchemaRevision"]
    if ro.get("ExportOptions"):
        out["export_options"] = ro["ExportOptions"]
    return out


def _aoi_export(content: ProgramContent, o: dict) -> str:
    if not content.aois:
        raise ValueError("Ce programme ne contient aucune AOI.")
    name = (o.get("aoi") or "").lower()
    a = next((x for x in content.aois if x.name.lower() == name), content.aois[0] if not name else None)
    if a is None:
        raise ValueError(f"AOI « {o.get('aoi')} » introuvable.")
    return rockwell.to_aoi_l5x(a, o.get("revision", "32.00"), o.get("controller", "Controller"), **_root(o))


def _target_text(o: dict) -> str:
    return " · ".join(x for x in (o.get("plc_model"), o.get("plc_version")) if x and x.strip()).replace("--", "- -")


def _target_line(prefix: str, o: dict) -> str:
    t = _target_text(o)
    return f"{prefix} Cible déclarée : {t}\n" if t else ""


def _xml_target(xml: str, o: dict) -> str:
    t = _target_text(o)
    if not t:
        return xml
    head, _, rest = xml.partition("\n")
    return f"{head}\n<!-- Cible déclarée : {t} -->\n{rest}"


def _doc(n: str, c: ProgramContent, **o) -> str:
    from backend.plc import report
    return report.build_html(o.get("title") or n, o["vendor"], c, description=o.get("description", ""), spec=o.get("spec", ""),
                             model=o.get("plc_model", ""), version=o.get("plc_version", ""))


TARGETS: dict[str, Target] = {t.id: t for t in [
    Target("l5x", "Programme Studio 5000 (.L5X)", "Studio 5000 : clic droit sur Programs → Add → Import Program…", "L5X", "application/xml", ("rockwell",),
           lambda n, c, **o: rockwell.to_l5x(n, c, o.get("revision", "32.00"), o.get("controller", "Controller"), **_root(o))),
    Target("aoi-l5x", "AOI seule (.L5X)", "Studio 5000 : clic droit sur Add-On Instructions → Import Add-On Instruction… (choisis l'AOI)", "L5X", "application/xml", ("rockwell",),
           lambda n, c, **o: _aoi_export(c, o)),
    Target("rockwell-csv", "Tags Studio 5000 (.CSV)", "Studio 5000 : Tools → Import Tags…", "csv", "text/csv", ("rockwell",),
           lambda n, c, **o: rockwell.to_tags_csv(n, c, o.get("revision", "32.00"))),
    Target("scl", "Source SCL TIA Portal (.scl)", "TIA Portal : Sources externes → Ajouter un fichier → Générer les blocs", "scl", "text/plain", ("siemens",),
           lambda n, c, **o: _target_line("//", o) + siemens.to_scl(n, c)),
    Target("plcopen", "PLCopen XML (.xml)", "Machine Expert : Projet → Importer PLCopenXML…", "xml", "application/xml", ("schneider", "siemens", "rockwell"),
           lambda n, c, **o: _xml_target(schneider.to_plcopen(n, c), o)),
    Target("csv", "Liste de tags (CSV générique)", "Excel / documentation / import vers d'autres outils", "csv", "text/csv", ("rockwell", "siemens", "schneider"),
           lambda n, c, **o: generic_csv(n, c)),
    Target("doc", "Documentation (HTML imprimable)", "Ouvre le fichier dans un navigateur puis Imprimer → PDF : tags, logique, références croisées, contrôles", "html", "text/html",
           ("rockwell", "siemens", "schneider"), _doc),
    Target("json", "Projet AutoLogik (.json)", "Partage / sauvegarde d'un seul programme", "json", "application/json", ("rockwell", "siemens", "schneider"),
           lambda n, c, **o: json.dumps({"name": n, "content": c.model_dump()}, indent=2, ensure_ascii=False)),
]}
