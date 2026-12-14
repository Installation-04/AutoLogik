"""Schneider EcoStruxure Machine Expert (CODESYS) : PLCopen XML (TC6 v2.01), import via Projet → Importer PLCopenXML."""
from datetime import datetime
from xml.sax.saxutils import escape, quoteattr

from backend.plc.ir import ProgramContent

ELEMENTARY = {"BOOL", "BYTE", "WORD", "DWORD", "SINT", "INT", "DINT", "LINT", "USINT", "UINT", "UDINT", "ULINT", "REAL", "LREAL", "TIME", "DATE", "TOD", "DT"}


def _type_xml(dt: str) -> str:
    import re
    m = re.match(r"^(\w+)\[(\d+)\]$", dt.strip())
    if m:
        return f'<array><dimension lower="0" upper="{int(m.group(2)) - 1}"/><baseType>{_type_xml(m.group(1))}</baseType></array>'
    up = dt.strip().upper()
    if up in ELEMENTARY:
        return f"<{up}/>"
    if up == "STRING":
        return "<string/>"
    return f"<derived name={quoteattr(dt.strip())}/>"


def to_plcopen(program_name: str, content: ProgramContent) -> str:
    blocks = {"input": [], "output": [], "local": []}
    for t in content.tags:
        addr = f" address={quoteattr(t.address)}" if t.address else ""
        init = f'<initialValue><simpleValue value={quoteattr(t.initial)}/></initialValue>' if t.initial not in (None, "") else ""
        doc = f'<documentation><xhtml xmlns="http://www.w3.org/1999/xhtml">{escape(t.description)}</xhtml></documentation>' if t.description else ""
        blocks[t.direction].append(f"<variable name={quoteattr(t.name)}{addr}><type>{_type_xml(t.data_type)}</type>{init}{doc}</variable>")
    iface = "".join(f"<{tag}>{''.join(v)}</{tag}>" for tag, v in
                    (("inputVars", blocks["input"]), ("outputVars", blocks["output"]), ("localVars", blocks["local"])) if v)
    st_routines = [r for r in content.routines if r.language == "ST"]
    code = "\n\n".join((f"(* ===== {r.name} ===== *)\n" if len(st_routines) > 1 else "") + r.code for r in st_routines)
    now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<project xmlns="http://www.plcopen.org/xml/tc6_0201">\n'
        f'  <fileHeader companyName="" productName="AutoLogik" productVersion="3" creationDateTime="{now}"/>\n'
        f'  <contentHeader name={quoteattr(program_name)}><coordinateInfo><fbd><scaling x="1" y="1"/></fbd>'
        '<ld><scaling x="1" y="1"/></ld><sfc><scaling x="1" y="1"/></sfc></coordinateInfo></contentHeader>\n'
        '  <types><dataTypes/><pous>\n'
        f'    <pou name={quoteattr(program_name)} pouType="program">\n'
        f'      <interface>{iface}</interface>\n'
        f'      <body><ST><xhtml xmlns="http://www.w3.org/1999/xhtml">{escape(code)}</xhtml></ST></body>\n'
        '    </pou>\n  </pous></types>\n'
        '  <instances><configurations/></instances>\n</project>\n'
    )
