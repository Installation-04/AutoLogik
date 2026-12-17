"""Schneider EcoStruxure Machine Expert (CODESYS) : PLCopen XML (TC6 v2.01), import via Projet → Importer PLCopenXML.

Un POU dont toutes les routines sont du FBD (une seule) est exporté en FBD natif ; sinon le corps est du ST
(ladder et FBD sont convertis en texte structuré).
"""
import re
from datetime import datetime
from xml.sax.saxutils import escape, quoteattr

from backend.plc import fbd
from backend.plc.convert import routine_to_st
from backend.plc.ir import AOI, ProgramContent, Routine, Tag

ELEMENTARY = {"BOOL", "BYTE", "WORD", "DWORD", "SINT", "INT", "DINT", "LINT", "USINT", "UINT", "UDINT", "ULINT", "REAL", "LREAL", "TIME", "DATE", "TOD", "DT"}
XHTML = 'xmlns="http://www.w3.org/1999/xhtml"'


def _type_xml(dt: str) -> str:
    m = re.match(r"^(\w+)\[(\d+)\]$", dt.strip())
    if m:
        return f'<array><dimension lower="0" upper="{int(m.group(2)) - 1}"/><baseType>{_type_xml(m.group(1))}</baseType></array>'
    up = dt.strip().upper()
    if up in ELEMENTARY:
        return f"<{up}/>"
    if up == "STRING":
        return "<string/>"
    return f"<derived name={quoteattr(dt.strip())}/>"


def _var(name: str, dt: str, address: str = "", initial=None, desc: str = "") -> str:
    addr = f" address={quoteattr(address)}" if address else ""
    init = f'<initialValue><simpleValue value={quoteattr(initial)}/></initialValue>' if initial not in (None, "") else ""
    doc = f'<documentation><xhtml {XHTML}>{escape(desc)}</xhtml></documentation>' if desc else ""
    return f"<variable name={quoteattr(name)}{addr}><type>{_type_xml(dt)}</type>{init}{doc}</variable>"


def _fbd_body(code: str, aois: list[AOI]) -> str:
    g = fbd.parse(code, aois)
    nodes = {n["id"]: n for n in g.nodes}
    ins: dict[int, dict[str, dict]] = {}
    for e in g.edges:
        ins.setdefault(e["to"], {})[e["to_pin"]] = e
    out = []
    for n in g.nodes:
        x, y = 20 + n["col"] * 240, 20 + n["row"] * 90
        pos = f'<position x="{x}" y="{y}"/>'
        if n["kind"] == "in":
            out.append(f'<inVariable localId="{n["id"]}">{pos}<expression>{escape(n["label"])}</expression><connectionPointOut/></inVariable>')
            continue

        def conn(e):
            if not e:
                return "<connectionPointIn/>"
            src = nodes[e["from"]]
            fp = f' formalParameter="{e["from_pin"] or src["outs"][0]}"' if src["kind"] == "block" and len(src["outs"]) > 1 else ""
            return f'<connectionPointIn><connection refLocalId="{e["from"]}"{fp}/></connectionPointIn>'

        if n["kind"] == "out":
            out.append(f'<outVariable localId="{n["id"]}">{pos}<expression>{escape(n["label"])}</expression>{conn(ins.get(n["id"], {}).get("IN"))}</outVariable>')
        else:
            inst = f" instanceName={quoteattr(n['inst'])}" if n["inst"] else ""
            vin = "".join(f'<variable formalParameter="{p}">{conn(ins.get(n["id"], {}).get(p))}</variable>' for p in n["ins"])
            vout = "".join(f'<variable formalParameter="{p}"><connectionPointOut/></variable>' for p in n["outs"])
            out.append(f'<block localId="{n["id"]}" typeName="{escape(n["type"])}"{inst}>{pos}<inputVariables>{vin}</inputVariables>'
                       f'<inOutVariables/><outputVariables>{vout}</outputVariables></block>')
    return "<FBD>" + "".join(out) + "</FBD>"


def _body(routines: list[Routine], tags: list[Tag], aois: list[AOI], warns: list[str]) -> str:
    only = [r for r in routines]
    if len(only) == 1 and only[0].language == "FBD" and not [e for e in fbd.parse(only[0].code, aois).errors if e["level"] == "error"]:
        return _fbd_body(only[0].code, aois)
    parts = []
    for r in routines:
        code, w = routine_to_st(r, tags, aois)
        warns.extend(w)
        parts.append((f"(* ===== {r.name} (source {r.language}) ===== *)\n" if len(routines) > 1 or r.language != "ST" else "") + code)
    return f"<ST><xhtml {XHTML}>{escape(chr(10).join(parts))}</xhtml></ST>"


def to_plcopen(program_name: str, content: ProgramContent) -> str:
    return to_plcopen_ex(program_name, content)[0]


def to_plcopen_ex(program_name: str, content: ProgramContent) -> tuple[str, list[str]]:
    warns: list[str] = []
    pous = []
    for a in content.aois:
        groups = {"input": [], "output": [], "inout": [], "local": []}
        for p in a.parameters:
            groups[p.usage].append(_var(p.name, p.data_type, "", p.default, p.description))
        for t in a.locals:
            groups["local"].append(_var(t.name, t.data_type, "", t.initial, t.description))
        tags = [Tag(name=p.name, data_type=p.data_type) for p in a.parameters] + a.locals
        pous.append(_pou(a.name, "functionBlock", groups, _body(a.routines or [Routine(name="Logic")], tags, content.aois, warns)))
    groups = {"input": [], "output": [], "inout": [], "local": []}
    for t in content.tags:
        groups[t.direction].append(_var(t.name, t.data_type, t.address, t.initial, t.description))
    pous.append(_pou(program_name, "program", groups, _body(content.routines or [Routine(name="Main")], content.tags, content.aois, warns)))
    now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    xml = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<project xmlns="http://www.plcopen.org/xml/tc6_0201">\n'
        f'  <fileHeader companyName="" productName="AutoLogik" productVersion="3" creationDateTime="{now}"/>\n'
        f'  <contentHeader name={quoteattr(program_name)}><coordinateInfo><fbd><scaling x="1" y="1"/></fbd>'
        '<ld><scaling x="1" y="1"/></ld><sfc><scaling x="1" y="1"/></sfc></coordinateInfo></contentHeader>\n'
        '  <types><dataTypes/><pous>\n' + "\n".join(pous) + '\n  </pous></types>\n'
        '  <instances><configurations/></instances>\n</project>\n')
    return xml, warns


def _pou(name: str, kind: str, groups: dict, body: str) -> str:
    tags = (("input", "inputVars"), ("output", "outputVars"), ("inout", "inOutVars"), ("local", "localVars"))
    iface = "".join(f"<{tag}>{''.join(groups[k])}</{tag}>" for k, tag in tags if groups[k])
    return f'    <pou name={quoteattr(name)} pouType="{kind}">\n      <interface>{iface}</interface>\n      <body>{body}</body>\n    </pou>'
