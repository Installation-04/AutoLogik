import xml.etree.ElementTree as ET

import pytest

from backend.plc import ladder, rockwell, schneider, siemens
from backend.plc.ir import ProgramContent
from backend.plc.validate import validate


def content(**kw):
    return ProgramContent.model_validate(kw)


def test_ladder_split_and_parse():
    rungs = ladder.parse_routine("// a\n// b\n[XIC(x),XIO(y)]OTE(z);\nADD(Arr[1],2,s);")
    assert rungs[0]["comment"] == "a\nb" and rungs[0]["tree"]["items"][0]["type"] == "branch"
    assert rungs[1]["tree"]["items"][0]["args"] == ["Arr[1]", "2", "s"]


def test_ladder_nested_branches_and_errors():
    t = ladder.parse_rung("XIC(a)[XIO(b),[XIC(c),XIC(d)]]OTE(e);")
    assert [i["name"] for i in ladder.walk(t)] == ["XIC", "XIO", "XIC", "XIC", "OTE"]
    for bad in ["XIC(a", "XIC a", "[XIC(a)", "XIC(a)]", ""]:
        with pytest.raises(ladder.LadderError):
            ladder.parse_rung(bad)
    assert "error" in ladder.parse_routine("XIC(a)OTE(b)")[0]  # ';' manquant


def test_validation_rockwell():
    c = content(tags=[{"name": "ok"}, {"name": "bad__name"}, {"name": "OK"}, {"name": "x", "data_type": "REAL", "initial": "abc"},
                      {"name": "a" * 41}],
                routines=[{"name": "Main", "language": "RLL", "code": "XIC(ok)OTE(coil);\nXIC(ok)OTE(coil);\nFOO(a);\nTON(t);"}])
    msgs = [(i.level, i.message) for i in validate("rockwell", c)]
    text = " | ".join(m for _, m in msgs)
    assert "interdit" in text and "en double" in text and "Valeur initiale" in text and "40 caractères" in text
    assert "Double bobine" in text and "non reconnue" in text and "attend 3" in text


def test_validation_st_blocks_and_assignments():
    c = content(tags=[{"name": "a"}], routines=[{"name": "M", "language": "ST", "code": "IF a THEN\n b := 1;\n"}])
    text = " | ".join(i.message for i in validate("siemens", c))
    assert "il manque END_IF" in text and "tag non déclaré" in text
    ok = content(tags=[{"name": "a"}, {"name": "b", "data_type": "INT"}], routines=[{"name": "M", "language": "ST", "code": "IF a THEN\n b := 1; // fin\nEND_IF;"}])
    assert not [i for i in validate("siemens", ok) if i.level == "error"]


def test_ir_main_routine_normalised():
    c = content(routines=[{"name": "A"}, {"name": "B", "is_main": True}, {"name": "C", "is_main": True}])
    assert [r.is_main for r in c.routines] == [False, True, False]


def test_l5x_wellformed_and_roundtrip():
    c = content(tags=[{"name": "Start", "description": "Bouton <départ> & \"co\""}, {"name": "T1", "data_type": "TIMER", "initial": "5000"},
                      {"name": "Lvl", "data_type": "REAL", "initial": "1.5"}, {"name": "Arr", "data_type": "DINT[4]"},
                      {"name": "In1", "address": "Local:1:I.Data.0"}],
                routines=[{"name": "Main", "language": "RLL", "code": "// c\nXIC(Start)OTE(Out);"},
                          {"name": "Calc", "language": "ST", "code": "Lvl := 1.0; // ]]> piège"}])
    xml = rockwell.to_l5x("Demo", c, "30.00", "Ctrl")
    root = ET.fromstring(xml)
    assert root.tag == "RSLogix5000Content" and root.get("TargetType") == "Program" and root.get("SoftwareRevision") == "30.00"
    prog = root.find("./Controller/Programs/Program")
    assert prog.get("MainRoutineName") == "Main"
    tags = {t.get("Name"): t for t in prog.findall("./Tags/Tag")}
    assert tags["In1"].get("TagType") == "Alias" and tags["In1"].get("AliasFor") == "Local:1:I.Data.0"
    assert tags["Arr"].get("Dimensions") == "4"
    assert tags["Lvl"].find("./Data[@Format='L5K']").text == "1.50000000e+000"
    assert tags["T1"].find(".//DataValueMember[@Name='PRE']").get("Value") == "5000"
    name, back = rockwell.from_l5x(xml.encode())
    assert name == "Demo" and back.routines[0].code == "// c\nXIC(Start)OTE(Out);" and "]]> piège" in back.routines[1].code
    assert back.tags[0].description == 'Bouton <départ> & "co"' and back.tags[3].data_type == "DINT[4]" and back.tags[4].address == "Local:1:I.Data.0"


def test_from_l5x_rejects_garbage():
    for bad in [b"not xml", b"<a/>", b'<RSLogix5000Content><Controller/></RSLogix5000Content>']:
        with pytest.raises(ValueError):
            rockwell.from_l5x(bad)


def test_rockwell_tag_csv_columns():
    c = content(tags=[{"name": "A", "description": "x, y"}, {"name": "B", "address": "Local:1:O.Data.0"}])
    lines = rockwell.to_tags_csv("P", c).splitlines()
    assert lines[3] == "TYPE,SCOPE,NAME,DESCRIPTION,DATATYPE,SPECIFIER"
    assert lines[4] == 'TAG,P,A,"x, y",BOOL,' and lines[5] == "ALIAS,P,B,,,Local:1:O.Data.0"


def test_scl_prefixes_locals_and_sections():
    c = content(tags=[{"name": "Start", "direction": "input"}, {"name": "Motor", "direction": "output"}, {"name": "T", "data_type": "TON"}],
                routines=[{"name": "M", "code": "T(IN := Start, PT := T#2s); // Start ok\nMotor := T.Q AND 'Start';"}])
    scl = siemens.to_scl("Conv", c)
    assert "VAR_INPUT" in scl and "VAR_OUTPUT" in scl and "T : TON_TIME;" in scl
    assert "#T(IN := #Start, PT := T#2s); // Start ok" in scl and "#Motor := #T.Q AND 'Start';" in scl


def test_plcopen_wellformed():
    c = content(tags=[{"name": "I", "direction": "input", "address": "%IX0.0", "description": "a<b"}, {"name": "X", "data_type": "INT", "initial": "3"},
                      {"name": "Tm", "data_type": "TON"}, {"name": "S", "data_type": "STRING"}, {"name": "Arr", "data_type": "INT[3]"}],
                routines=[{"name": "P", "code": "X := X + 1; // 1 < 2 & 3"}])
    root = ET.fromstring(schneider.to_plcopen("Pump", c))
    ns = {"p": "http://www.plcopen.org/xml/tc6_0201"}
    assert root.find(".//p:pou", ns).get("pouType") == "program"
    assert root.find(".//p:inputVars/p:variable", ns).get("address") == "%IX0.0"
    assert root.find(".//p:derived", ns).get("name") == "TON" and root.find(".//p:array", ns) is not None
    assert "1 < 2 & 3" in "".join(root.find(".//p:ST", ns).itertext())
