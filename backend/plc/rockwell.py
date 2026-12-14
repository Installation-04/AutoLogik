"""Rockwell / Studio 5000 : export L5X (programme), CSV de tags, et import L5X.

Limites connues (à valider dans Studio 5000 avec ta version) :
- structure racine, routines ST (STContent/Line) et RLL (RLLContent/Rung/Text) : conformes aux exports observés ;
- la structure <Program>/<Tags>/<Tag> est écrite d'après le format documenté par l'usage, sans Studio 5000 pour la valider ici.
"""
import csv
import io
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from xml.sax.saxutils import escape, quoteattr

from backend.plc import ladder
from backend.plc.ir import ProgramContent, Routine, Tag

SCALARS = {"BOOL", "SINT", "INT", "DINT", "LINT", "REAL"}
TIMER_MEMBERS = [("PRE", "DINT"), ("ACC", "DINT"), ("EN", "BOOL"), ("TT", "BOOL"), ("DN", "BOOL")]
COUNTER_MEMBERS = [("PRE", "DINT"), ("ACC", "DINT"), ("CU", "BOOL"), ("CD", "BOOL"), ("DN", "BOOL"), ("OV", "BOOL"), ("UN", "BOOL")]


def _cdata(text: str) -> str:
    return "<![CDATA[" + text.replace("]]>", "]]]]><![CDATA[>") + "]]>"


def _split_dim(data_type: str) -> tuple[str, str | None]:
    m = re.match(r"^(.*?)\[(\d+)\]$", data_type.strip())
    return (m.group(1).strip(), m.group(2)) if m else (data_type.strip(), None)


def _real_l5k(v: float) -> str:
    mant, exp = f"{v:.8e}".split("e")
    return f"{mant}e{exp[0]}{exp[1:].zfill(3)}"


def _tag_xml(t: Tag) -> str:
    base, dim = _split_dim(t.data_type)
    up = base.upper()
    desc = f"<Description>{_cdata(t.description)}</Description>" if t.description else ""
    if t.address:  # alias vers une E/S ou un autre tag
        return (f'<Tag Name={quoteattr(t.name)} TagType="Alias" AliasFor={quoteattr(t.address)} '
                f'Radix="Decimal" ExternalAccess="Read/Write">{desc}</Tag>')
    attrs = (f'Name={quoteattr(t.name)} TagType="Base" DataType={quoteattr(base)}'
             + (f' Dimensions="{dim}"' if dim else "")
             + (' Radix="Decimal"' if up in {"BOOL", "SINT", "INT", "DINT", "LINT"} else ' Radix="Float"' if up == "REAL" else "")
             + ' Constant="false" ExternalAccess="Read/Write"')
    data = ""
    if not dim:
        if up in SCALARS:
            raw = (t.initial or "0").strip().lower()
            if up == "BOOL":
                v = "1" if raw in {"1", "true"} else "0"
                data = f'<Data Format="L5K">{_cdata(v)}</Data><Data Format="Decorated"><DataValue DataType="BOOL" Radix="Decimal" Value="{v}"/></Data>'
            elif up == "REAL":
                f = float(raw)
                data = (f'<Data Format="L5K">{_cdata(_real_l5k(f))}</Data>'
                        f'<Data Format="Decorated"><DataValue DataType="REAL" Radix="Float" Value="{f}"/></Data>')
            else:
                i = int(float(raw))
                data = (f'<Data Format="L5K">{_cdata(str(i))}</Data>'
                        f'<Data Format="Decorated"><DataValue DataType="{up}" Radix="Decimal" Value="{i}"/></Data>')
        elif up in {"TIMER", "COUNTER"} and t.initial:
            # format « décoré » (par noms de membres) : indépendant de l'ordre binaire des membres
            members = TIMER_MEMBERS if up == "TIMER" else COUNTER_MEMBERS
            vals = "".join(
                f'<DataValueMember Name="{n}" DataType="{ty}" Radix="Decimal" Value="{int(float(t.initial)) if n == "PRE" else 0}"/>'
                for n, ty in members)
            data = f'<Data Format="Decorated"><Structure DataType="{up}">{vals}</Structure></Data>'
    return f"<Tag {attrs}>{desc}{data}</Tag>"


def _routine_xml(r: Routine) -> str:
    desc = f"<Description>{_cdata(r.description)}</Description>" if r.description else ""
    if r.language == "RLL":
        rungs = []
        for rung in ladder.split_rungs(r.code):
            comment = f"<Comment>{_cdata(rung['comment'])}</Comment>" if rung["comment"] else ""
            rungs.append(f'<Rung Number="{rung["number"]}" Type="N">{comment}<Text>{_cdata(rung["text"])}</Text></Rung>')
        body = "<RLLContent>" + "".join(rungs) + "</RLLContent>"
    else:
        lines = r.code.splitlines() or [""]
        body = "<STContent>" + "".join(f'<Line Number="{i}">{_cdata(l)}</Line>' for i, l in enumerate(lines)) + "</STContent>"
    return f'<Routine Use="Context" Name={quoteattr(r.name)} Type="{r.language}">{desc}{body}</Routine>'


def to_l5x(program_name: str, content: ProgramContent, revision: str = "32.00", controller: str = "Controller") -> str:
    main = content.main_routine()
    export_date = datetime.now().strftime("%a %b %d %H:%M:%S %Y")
    tags = "".join(_tag_xml(t) for t in content.tags)
    routines = "".join(_routine_xml(r) for r in content.routines)
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        f'<RSLogix5000Content SchemaRevision="1.0" SoftwareRevision={quoteattr(revision)} TargetName={quoteattr(program_name)} '
        f'TargetType="Program" ContainsContext="true" Owner="AutoLogik" ExportDate={quoteattr(export_date)} '
        'ExportOptions="NoRawData L5KData DecoratedData Context Dependencies ForceProtectedEncoding AllProjDocTrans">\n'
        f'<Controller Use="Context" Name={quoteattr(controller)}>\n'
        '<Programs Use="Context">\n'
        f'<Program Use="Target" Name={quoteattr(program_name)} TestEdits="false" '
        f'MainRoutineName={quoteattr(main.name if main else "MainRoutine")} Disabled="false" UseAsFolder="false">\n'
        f'<Tags Use="Context">{tags}</Tags>\n'
        f'<Routines Use="Context">{routines}</Routines>\n'
        '</Program>\n</Programs>\n</Controller>\n</RSLogix5000Content>\n'
    )


def to_tags_csv(program_name: str, content: ProgramContent, revision: str = "32.00") -> str:
    """CSV d'import de tags Logix Designer : colonnes TYPE,SCOPE,NAME,DESCRIPTION,DATATYPE,SPECIFIER."""
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\r\n")
    out.write("remark,CSV-Import-Export\r\n")
    w.writerow(["remark", f"Date = {datetime.now().strftime('%a %b %d %H:%M:%S %Y')}", f"Version = RSLogix 5000 v{revision}", "Owner = AutoLogik", "Company = "])
    out.write("0.3\r\n")
    out.write("TYPE,SCOPE,NAME,DESCRIPTION,DATATYPE,SPECIFIER\r\n")
    for t in content.tags:
        if t.address:
            w.writerow(["ALIAS", program_name, t.name, t.description, "", t.address])
        else:
            w.writerow(["TAG", program_name, t.name, t.description, t.data_type, ""])
    return out.getvalue()


def from_l5x(data: bytes, program: str | None = None) -> tuple[str, ProgramContent]:
    """Lit un L5X (programme ou projet) ; retourne (nom, contenu). ``program`` choisit un programme précis."""
    if len(data) > 30_000_000:
        raise ValueError("Fichier trop volumineux (> 30 Mo).")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise ValueError(f"XML invalide : {exc}") from exc
    if root.tag != "RSLogix5000Content":
        raise ValueError("Ce fichier n'est pas un export Logix (.L5X).")
    programs = root.findall(".//Programs/Program")
    if not programs:
        raise ValueError("Aucun <Program> dans ce fichier (export de routine, d'AOI ou de type de données ?).")
    chosen = next((p for p in programs if p.get("Name") == program), None) if program else None
    chosen = chosen if chosen is not None else next((p for p in programs if p.get("Use") == "Target"), programs[0])

    tags: list[Tag] = []
    for t in chosen.findall("./Tags/Tag"):
        dt = t.get("DataType") or "BOOL"
        if t.get("Dimensions"):
            dt = f"{dt}[{t.get('Dimensions').split(',')[0]}]"
        desc = t.findtext("Description") or ""
        tags.append(Tag(name=t.get("Name", "?"), data_type=dt, description=desc.strip(),
                        address=t.get("AliasFor", "") if t.get("TagType") == "Alias" else ""))
    routines: list[Routine] = []
    main_name = chosen.get("MainRoutineName")
    for r in chosen.findall("./Routines/Routine"):
        typ = r.get("Type", "")
        desc = (r.findtext("Description") or "").strip()
        if typ == "RLL":
            parts = []
            for rung in r.findall("./RLLContent/Rung"):
                c = (rung.findtext("Comment") or "").strip()
                parts.extend(f"// {line}" for line in c.splitlines())
                parts.append((rung.findtext("Text") or "").strip())
            routines.append(Routine(name=r.get("Name", "?"), language="RLL", description=desc, code="\n".join(parts), is_main=r.get("Name") == main_name))
        elif typ == "ST":
            lines = sorted(r.findall("./STContent/Line"), key=lambda e: int(e.get("Number", "0")))
            routines.append(Routine(name=r.get("Name", "?"), language="ST", description=desc, code="\n".join((l.text or "") for l in lines), is_main=r.get("Name") == main_name))
    return chosen.get("Name", "Programme"), ProgramContent(tags=tags, routines=routines)
