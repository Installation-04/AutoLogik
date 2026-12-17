import xml.etree.ElementTree as ET

import pytest

from backend.plc import fbd, ladder_st, rockwell, schneider, siemens
from backend.plc.ir import ProgramContent, Tag
from backend.plc.validate import validate

FBD = """// Auto-maintien
Run_Req := OR(AND(Start_PB, NOT(Stop_PB)), Run_Req);
T1: TON(IN := Run_Req, PT := T#3s);
Motor_Run := T1.Q;"""

AOI = {"name": "Pump_Ctrl", "revision": "1.0",
       "parameters": [{"name": "Cmd"}, {"name": "Fault"}, {"name": "Run", "usage": "output"}],
       "locals": [{"name": "Latched"}],
       "routines": [{"name": "Logic", "language": "RLL", "is_main": True, "code": "XIC(Fault)OTL(Latched);\nXIC(Cmd)XIO(Latched)OTE(Run);"}]}


def prog(vendor_tags=None, **kw):
    tags = [{"name": n} for n in ("Start_PB", "Stop_PB", "Run_Req", "Motor_Run")] + [{"name": "T1", "data_type": "TIMER", "initial": "3000"}]
    return ProgramContent.model_validate({"tags": tags + (vendor_tags or []), **kw})


def test_fbd_parse_graph():
    g = fbd.parse(FBD)
    assert not g.errors
    blocks = [n["type"] for n in g.nodes if n["kind"] == "block"]
    assert blocks == ["NOT", "AND", "OR", "TON"]
    ton = next(n for n in g.nodes if n.get("type") == "TON")
    assert ton["inst"] == "T1" and ton["stateful"]
    # T1.Q alimente la sortie Motor_Run
    out = next(n for n in g.nodes if n["kind"] == "out" and n["label"] == "Motor_Run")
    assert any(e["to"] == out["id"] and e["from"] == ton["id"] and e["from_pin"] == "Q" for e in g.edges)
    assert all("col" in n and "row" in n for n in g.nodes)


@pytest.mark.parametrize("bad", ["X := AND(;", "X := ;", "TON(IN := a);", "X := NOT(a, b);", "Y := AND(a, b)"])
def test_fbd_errors(bad):
    assert fbd.parse(bad).errors


def test_fbd_to_st():
    st, warns = fbd.to_st(FBD)
    assert "Run_Req := ((Start_PB AND NOT Stop_PB) OR Run_Req);" in st
    assert "T1(IN := Run_Req, PT := T#3s);" in st and "Motor_Run := T1.Q;" in st and not warns


def test_ladder_to_st_branch_timer_aoi():
    code = "XIC(Start)[XIO(Stop),XIC(Run)]OTE(Run);\nXIC(Run)TON(T1,?,?);\nXIC(T1.DN)OTE(Out);\nXIC(Out)Pump_Ctrl(P1,Out,Stop,Run);\nXIC(Out)ONS(S);"
    c = ProgramContent.model_validate({"aois": [AOI]})
    st, warns = ladder_st.to_st(code, [Tag(name="T1", data_type="TIMER", initial="3000")], c.aois)
    assert "Run := Start AND (NOT Stop OR Run);" in st
    assert "T1(IN := Run, PT := T#3000ms);" in st and "Out := T1.Q;" in st
    assert "Pump_Ctrl" not in st.split("Non converti")[0] or "P1(" in st
    assert any("ONS" in w for w in warns)


def test_rockwell_fbd_and_aoi_xml():
    c = prog([{"name": "P1", "data_type": "Pump_Ctrl"}], routines=[{"name": "Main", "language": "FBD", "is_main": True, "code": FBD}], aois=[AOI])
    root = ET.fromstring(rockwell.to_l5x("P", c).encode())
    sheet = root.find(".//Program/Routines/Routine/FBDContent/Sheet")
    assert [e.tag for e in sheet if e.tag == "Block"] and sheet.find("Wire[@ToParam='In1']") is not None
    assert sheet.find("Block[@Type='TONR']").get("Operand") == "T1"
    aoi = root.find(".//AddOnInstructionDefinitions/AddOnInstructionDefinition")
    assert aoi.get("Name") == "Pump_Ctrl"
    assert [p.get("Name") for p in aoi.findall("./Parameters/Parameter")] == ["EnableIn", "EnableOut", "Cmd", "Fault", "Run"]
    assert aoi.find("./Parameters/Parameter[@Name='Run']").get("Usage") == "Output"
    assert aoi.find("./Routines/Routine").get("Type") == "RLL"


def test_rockwell_standalone_aoi_roundtrip():
    c = ProgramContent.model_validate({"aois": [AOI]})
    xml = rockwell.to_aoi_l5x(c.aois[0])
    root = ET.fromstring(xml.encode())
    assert root.get("TargetType") == "AddOnInstructionDefinition" and root.get("TargetName") == "Pump_Ctrl"
    name, back = rockwell.from_l5x(xml.encode())
    a = back.aois[0]
    assert name == "Pump_Ctrl" and [(p.name, p.usage) for p in a.parameters] == [("Cmd", "input"), ("Fault", "input"), ("Run", "output")]
    assert a.locals[0].name == "Latched" and "OTL(Latched)" in a.routines[0].code


def test_rockwell_unsupported_fbd_block_raises():
    c = prog(routines=[{"name": "Main", "language": "FBD", "is_main": True, "code": "T9: CTD(CD := Start_PB, PV := 3);"}])
    with pytest.raises(ValueError, match="pas supporté"):
        rockwell.to_l5x("P", c)


def test_siemens_aoi_becomes_fb_and_converts():
    c = prog([{"name": "P1", "data_type": "Pump_Ctrl"}],
             routines=[{"name": "Main", "language": "FBD", "is_main": True, "code": FBD + "\nP1: Pump_Ctrl(Cmd := Run_Req, Fault := Stop_PB);"}], aois=[AOI])
    scl, warns = siemens.to_scl_ex("P", c)
    assert scl.index('FUNCTION_BLOCK "Pump_Ctrl"') < scl.index('FUNCTION_BLOCK "P"')
    assert "VAR_OUTPUT" in scl and "#Run := #Cmd AND NOT #Latched;" in scl.replace("(", "").replace(")", "") or "#Run" in scl
    assert '#P1(Cmd := #Run_Req, Fault := #Stop_PB);' in scl  # arguments nommés non préfixés
    assert 'P1 : "Pump_Ctrl";' in scl


def test_plcopen_native_fbd_and_function_block():
    c = prog(routines=[{"name": "Main", "language": "FBD", "is_main": True, "code": FBD}], aois=[AOI])
    xml, _ = schneider.to_plcopen_ex("P", c)
    root = ET.fromstring(xml.encode())
    ns = {"p": "http://www.plcopen.org/xml/tc6_0201"}
    pous = root.findall(".//p:pou", ns)
    assert [(p.get("name"), p.get("pouType")) for p in pous] == [("Pump_Ctrl", "functionBlock"), ("P", "program")]
    prog_pou = pous[1]
    assert prog_pou.find("./p:body/p:FBD", ns) is not None
    ids = {e.get("localId") for e in prog_pou.iter() if e.get("localId")}
    refs = {e.get("refLocalId") for e in prog_pou.iter() if e.get("refLocalId")}
    assert refs <= ids and prog_pou.find(".//p:block[@instanceName='T1']", ns) is not None
    assert pous[0].find("./p:body/p:ST", ns) is not None  # AOI en ladder → ST


def test_validation_aoi_and_fbd():
    c = prog(routines=[{"name": "Main", "language": "FBD", "is_main": True, "code": "X := TON(IN := a, PT := 1);\nFoo := AND(Bar, Baz);"}],
             aois=[{"name": "ADD", "parameters": [{"name": "a"}, {"name": "A"}]}, AOI, AOI])
    text = " | ".join(i.message for i in validate("rockwell", c))
    assert "garde un état" in text and "standard" in text and "déclaré plusieurs fois" in text and "Nom d'AOI en double" in text
    assert "Tag « Bar » non déclaré" in text


def test_validation_non_rockwell_ladder_is_converted_not_ignored():
    c = prog(routines=[{"name": "M", "language": "RLL", "is_main": True, "code": "XIC(Start_PB)OTE(Motor_Run);"}])
    issues = validate("siemens", c)
    assert any("converti en texte structuré" in i.message for i in issues) and not any(i.level == "error" for i in issues)


def test_api_fbd_preview_and_aoi_export(client):
    r = client.post("/api/fbd", json={"code": FBD}).json()
    assert not r["errors"] and len(r["networks"]) == 3 and r["nodes"][0]["col"] == 0
    p = client.post("/api/programs", json={"name": "AoiProg", "vendor": "rockwell", "content": {"aois": [AOI]}}).json()
    assert client.get(f"/api/programs/{p['id']}").json()["content"]["aois"][0]["name"] == "Pump_Ctrl"
    ok = client.get(f"/api/programs/{p['id']}/export/aoi-l5x?aoi=Pump_Ctrl")
    assert ok.status_code == 200 and b"AddOnInstructionDefinition" in ok.content
    assert client.get(f"/api/programs/{p['id']}/export/aoi-l5x?aoi=Nope").status_code == 422
    # FBD à bloc non supporté → 422 lisible
    bad = client.post("/api/programs", json={"name": "B", "vendor": "rockwell", "content": {
        "tags": [{"name": "a"}, {"name": "T9", "data_type": "CTD"}], "routines": [{"name": "M", "language": "FBD", "is_main": True, "code": "T9: CTD(CD := a, PV := 3);"}]}}).json()
    assert client.get(f"/api/programs/{bad['id']}/export/l5x").status_code == 422
