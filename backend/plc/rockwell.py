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

from backend.plc import fbd, ladder
from backend.plc.ir import AOI, Param, ProgramContent, Routine, Tag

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


def _pin_in(d, pin: str) -> str:
    m = (d.rockwell or {}).get("in", {}) if d else {}
    if pin in m:
        return m[pin]
    return "In" + pin[2:] if re.fullmatch(r"IN\d+", pin) else pin


def _pin_out(d, pin: str) -> str:
    return ((d.rockwell or {}).get("out", {}) if d else {}).get(pin, pin)


def _fbd_xml(code: str, aois: list[AOI], where: str) -> str:
    g = fbd.parse(code, aois)
    errs = [e["message"] for e in g.errors if e["level"] == "error"]
    if errs:
        raise ValueError(f"{where} : {errs[0]}")
    cat = fbd.catalog(aois)
    nodes = {n["id"]: n for n in g.nodes}
    sheet = []
    for n in g.nodes:
        x, y = 20 + n["col"] * 220, 20 + n["row"] * 90
        if n["kind"] == "in":
            sheet.append(f'<IRef ID="{n["id"]}" X="{x}" Y="{y}" Operand={quoteattr(n["label"])}/>')
        elif n["kind"] == "out":
            sheet.append(f'<ORef ID="{n["id"]}" X="{x}" Y="{y}" Operand={quoteattr(n["label"])}/>')
        else:
            d = cat.get(n["type"].upper())
            rw = (d.rockwell if d else None)
            if not rw:
                raise ValueError(f"{where} : le bloc « {n['type']} » n'est pas supporté en FBD Rockwell par l'export (utilise ST ou ladder).")
            operand = f" Operand={quoteattr(n['inst'])}" if rw.get("operand") and n["inst"] else ""
            if rw.get("aoi"):
                sheet.append(f'<AddOnInstruction Name={quoteattr(rw["type"])}{operand} ID="{n["id"]}" X="{x}" Y="{y}"/>')
            else:
                sheet.append(f'<Block Type="{rw["type"]}"{operand} ID="{n["id"]}" X="{x}" Y="{y}"/>')
    for e in g.edges:
        src, dst = nodes[e["from"]], nodes[e["to"]]
        frm = ""
        if src["kind"] == "block":
            sd = cat.get(src["type"].upper())
            frm = f' FromParam="{_pin_out(sd, e["from_pin"] or src["outs"][0])}"'
        to = "In" if dst["kind"] == "out" else _pin_in(cat.get(dst["type"].upper()), e["to_pin"])
        sheet.append(f'<Wire FromID="{e["from"]}"{frm} ToID="{e["to"]}" ToParam="{to}"/>')
    return ('<FBDContent SheetSize="Letter - 8.5 x 11 in" SheetOrientation="Landscape"><Sheet Number="1">'
            + "".join(sheet) + "</Sheet></FBDContent>")


def _routine_xml(r: Routine, aois: list[AOI] | None = None, use: str | None = "Context") -> str:
    desc = f"<Description>{_cdata(r.description)}</Description>" if r.description else ""
    if r.language == "FBD":
        body = _fbd_xml(r.code, aois or [], f"routine {r.name}")
    elif r.language == "RLL":
        rungs = []
        for rung in ladder.split_rungs(r.code):
            comment = f"<Comment>{_cdata(rung['comment'])}</Comment>" if rung["comment"] else ""
            rungs.append(f'<Rung Number="{rung["number"]}" Type="N">{comment}<Text>{_cdata(rung["text"])}</Text></Rung>')
        body = "<RLLContent>" + "".join(rungs) + "</RLLContent>"
    else:
        lines = r.code.splitlines() or [""]
        body = "<STContent>" + "".join(f'<Line Number="{i}">{_cdata(l)}</Line>' for i, l in enumerate(lines)) + "</STContent>"
    u = f'Use="{use}" ' if use else ""
    return f'<Routine {u}Name={quoteattr(r.name)} Type="{r.language}">{desc}{body}</Routine>'


def _radix(dt: str) -> str:
    up = _split_dim(dt)[0].upper()
    return "Float" if up == "REAL" else "Decimal" if up in {"BOOL", "SINT", "INT", "DINT", "LINT"} else "NullType"


def _aoi_xml(a: AOI, revision: str, use: str) -> str:
    now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S.000Z")
    desc = f"<Description>{_cdata(a.description)}</Description>" if a.description else ""

    def param(name, dt, usage, required, visible, d="", access="Read/Write"):
        dx = f"<Description>{_cdata(d)}</Description>" if d else ""
        return (f'<Parameter Name={quoteattr(name)} TagType="Base" DataType={quoteattr(_split_dim(dt)[0])} Usage="{usage}" '
                f'Radix="{_radix(dt)}" Required="{str(required).lower()}" Visible="{str(visible).lower()}" '
                f'ExternalAccess="{access}">{dx}</Parameter>')

    params = [param("EnableIn", "BOOL", "Input", False, False, access="Read Only"),
              param("EnableOut", "BOOL", "Output", False, False, access="Read Only")]
    for p in a.parameters:
        usage = {"input": "Input", "output": "Output", "inout": "InOut"}[p.usage]
        params.append(param(p.name, p.data_type, usage, p.required or p.usage == "inout", p.visible or p.usage == "inout", p.description))
    locals_ = "".join(
        f'<LocalTag Name={quoteattr(t.name)} DataType={quoteattr(_split_dim(t.data_type)[0])} Radix="{_radix(t.data_type)}" ExternalAccess="None">'
        + (f"<Description>{_cdata(t.description)}</Description>" if t.description else "") + "</LocalTag>"
        for t in a.locals)
    routines = a.routines or [Routine(name="Logic", language="ST", is_main=True)]
    routines = [r.model_copy(update={"name": "Logic"}) if i == 0 and not any(x.name == "Logic" for x in routines) else r for i, r in enumerate(routines)]
    rx = "".join(_routine_xml(r, [], None) for r in routines)
    return (f'<AddOnInstructionDefinition Use="{use}" Name={quoteattr(a.name)} Revision={quoteattr(a.revision or "1.0")} Vendor="" '
            f'ExecutePrescan="false" ExecutePostscan="false" ExecuteEnableInFalse="false" CreatedDate="{now}" CreatedBy="AutoLogik" '
            f'EditedDate="{now}" EditedBy="AutoLogik" SoftwareRevision={quoteattr("v" + revision)}>'
            f'{desc}<Parameters>{"".join(params)}</Parameters><LocalTags>{locals_}</LocalTags><Routines>{rx}</Routines>'
            "</AddOnInstructionDefinition>")


_EXPORT_OPTIONS = "NoRawData L5KData DecoratedData Context Dependencies ForceProtectedEncoding AllProjDocTrans"


def to_aoi_l5x(a: AOI, revision: str = "32.00", controller: str = "Controller", schema: str = "1.0", export_options: str = _EXPORT_OPTIONS) -> str:
    """Export d'une seule AOI : Studio 5000 → clic droit sur Add-On Instructions → Import Add-On Instruction…"""
    export_date = datetime.now().strftime("%a %b %d %H:%M:%S %Y")
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        f'<RSLogix5000Content SchemaRevision={quoteattr(schema)} SoftwareRevision={quoteattr(revision)} TargetName={quoteattr(a.name)} '
        f'TargetType="AddOnInstructionDefinition" ContainsContext="true" Owner="AutoLogik" ExportDate={quoteattr(export_date)} '
        f'ExportOptions={quoteattr(export_options)}>\n'
        f'<Controller Use="Context" Name={quoteattr(controller)}>\n<DataTypes Use="Context"/>\n'
        f'<AddOnInstructionDefinitions Use="Context">{_aoi_xml(a, revision, "Target")}</AddOnInstructionDefinitions>\n'
        '</Controller>\n</RSLogix5000Content>\n')


def to_l5x(program_name: str, content: ProgramContent, revision: str = "32.00", controller: str = "Controller", schema: str = "1.0", export_options: str = _EXPORT_OPTIONS) -> str:
    main = content.main_routine()
    export_date = datetime.now().strftime("%a %b %d %H:%M:%S %Y")
    tags = "".join(_tag_xml(t) for t in content.tags)
    routines = "".join(_routine_xml(r, content.aois) for r in content.routines)
    aoi_defs = ""
    if content.aois:
        aoi_defs = ('<AddOnInstructionDefinitions Use="Context">' + "".join(_aoi_xml(a, revision, "Context") for a in content.aois)
                    + "</AddOnInstructionDefinitions>\n")
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        f'<RSLogix5000Content SchemaRevision={quoteattr(schema)} SoftwareRevision={quoteattr(revision)} TargetName={quoteattr(program_name)} '
        f'TargetType="Program" ContainsContext="true" Owner="AutoLogik" ExportDate={quoteattr(export_date)} '
        f'ExportOptions={quoteattr(export_options)}>\n'
        f'<Controller Use="Context" Name={quoteattr(controller)}>\n'
        + aoi_defs +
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
    aois = [_aoi_from_xml(x) for x in root.findall(".//AddOnInstructionDefinitions/AddOnInstructionDefinition")]
    programs = root.findall(".//Programs/Program")
    if not programs:
        if aois:  # export d'AOI seul
            return aois[0].name, ProgramContent(aois=aois)
        raise ValueError("Aucun <Program> ni AOI dans ce fichier (export de routine ou de type de données ?).")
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
    routines = _routines_from_xml(chosen.findall("./Routines/Routine"), chosen.get("MainRoutineName"))
    return chosen.get("Name", "Programme"), ProgramContent(tags=tags, routines=routines, aois=aois)


def _routines_from_xml(elements, main_name: str | None) -> list[Routine]:
    routines: list[Routine] = []
    for r in elements:
        typ = r.get("Type", "")
        desc = (r.findtext("Description") or "").strip()
        name = r.get("Name", "?")
        if typ == "RLL":
            parts = []
            for rung in r.findall("./RLLContent/Rung"):
                c = (rung.findtext("Comment") or "").strip()
                parts.extend(f"// {line}" for line in c.splitlines())
                parts.append((rung.findtext("Text") or "").strip())
            routines.append(Routine(name=name, language="RLL", description=desc, code="\n".join(parts), is_main=name == main_name))
        elif typ == "ST":
            lines = sorted(r.findall("./STContent/Line"), key=lambda e: int(e.get("Number", "0")))
            routines.append(Routine(name=name, language="ST", description=desc, code="\n".join((l.text or "") for l in lines), is_main=name == main_name))
        # FBD / SFC : non importés (pas de conversion graphe → texte dans cette version)
    return routines


def _aoi_from_xml(x) -> AOI:
    params = []
    for p in x.findall("./Parameters/Parameter"):
        if p.get("Name") in ("EnableIn", "EnableOut"):
            continue
        usage = {"Input": "input", "Output": "output", "InOut": "inout"}.get(p.get("Usage", "Input"), "input")
        params.append(Param(name=p.get("Name", "?"), data_type=p.get("DataType", "BOOL"), usage=usage, required=p.get("Required") != "false",
                            visible=p.get("Visible") != "false", description=(p.findtext("Description") or "").strip()))
    locals_ = [Tag(name=t.get("Name", "?"), data_type=t.get("DataType", "BOOL"), description=(t.findtext("Description") or "").strip())
               for t in x.findall("./LocalTags/LocalTag")]
    return AOI(name=x.get("Name", "AOI"), description=(x.findtext("Description") or "").strip(), revision=x.get("Revision", "1.0"),
               parameters=params, locals=locals_, routines=_routines_from_xml(x.findall("./Routines/Routine"), "Logic"))
