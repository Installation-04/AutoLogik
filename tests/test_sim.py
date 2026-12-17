from backend.plc.ir import AOI, ProgramContent, Routine, Tag
from backend.plc.sim import Simulator


def prog(code, tags, **kw):
    return ProgramContent(tags=[Tag(name=n, data_type=t, **({"initial": i} if i else {})) for n, t, i in tags],
                          routines=[Routine(name="Main", language="RLL", code=code, is_main=True)], **kw)


def run(sim, n=1, dt=100):
    for _ in range(n):
        sim.scan(dt)


def test_seal_in():
    c = prog("XIC(Start)OTE(Run);\nXIC(Run)XIO(Stop)OTE(Lamp);", [("Start", "BOOL", None), ("Stop", "BOOL", None), ("Run", "BOOL", None), ("Lamp", "BOOL", None)])
    c.routines[0].code = "[XIC(Start),XIC(Run)]XIO(Stop)OTE(Run);"
    s = Simulator(c)
    run(s); assert not s.state["run"]
    s.state["start"] = True; run(s); assert s.state["run"]
    s.state["start"] = False; run(s); assert s.state["run"]
    s.state["stop"] = True; run(s); assert not s.state["run"]


def test_ton():
    c = prog("XIC(In)TON(T1,1000);\nXIC(T1.DN)OTE(Out);", [("In", "BOOL", None), ("T1", "TIMER", None), ("Out", "BOOL", None)])
    s = Simulator(c)
    s.state["in"] = True
    run(s, 5); assert not s.state["out"] and s.state["t1.acc"] == 500
    run(s, 6); assert s.state["out"] and s.state["t1.dn"]
    s.state["in"] = False; run(s); assert not s.state["out"] and s.state["t1.acc"] == 0


def test_ctu_edge_and_res():
    c = prog("XIC(Pulse)CTU(C1,3);\nXIC(Rst)RES(C1);", [("Pulse", "BOOL", None), ("Rst", "BOOL", None), ("C1", "COUNTER", None)])
    s = Simulator(c)
    for _ in range(3):
        s.state["pulse"] = True; run(s); s.state["pulse"] = False; run(s)
    assert s.state["c1.acc"] == 3 and s.state["c1.dn"]
    s.state["rst"] = True; run(s); assert s.state["c1.acc"] == 0 and not s.state["c1.dn"]


def test_compare_and_math():
    c = prog("MOV(5,A);\nADD(A,2,B);\nGRT(B,6)OTE(Big);", [("A", "DINT", None), ("B", "DINT", None), ("Big", "BOOL", None)])
    s = Simulator(c); run(s)
    assert s.state["a"] == 5 and s.state["b"] == 7 and s.state["big"]


def test_one_shot_and_latch():
    c = prog("XIC(In)ONS(Os)OTL(Q);\nXIC(Rst)OTU(Q);", [("In", "BOOL", None), ("Os", "BOOL", None), ("Rst", "BOOL", None), ("Q", "BOOL", None)])
    s = Simulator(c); s.state["in"] = True; run(s); assert s.state["q"]
    s.state["rst"] = True; run(s); assert not s.state["q"]
    run(s); assert not s.state["q"]   # ONS : pas de re-déclenchement tant que In reste vrai


def test_forced_wins():
    c = prog("XIC(In)OTE(Out);", [("In", "BOOL", None), ("Out", "BOOL", None)])
    s = Simulator(c, forced={"out": False}); s.state["in"] = True; run(s)
    assert not s.state["out"]


def st(code, tags):
    return ProgramContent(tags=[Tag(name=n, data_type=t, **({"initial": i} if i else {})) for n, t, i in tags],
                          routines=[Routine(name="Main", language="ST", code=code, is_main=True)])


def test_st_if_elsif_real():
    code = """Fault := (Lvl < 0.0) OR (Lvl > 100.0);
IF Fault THEN Pump := FALSE;
ELSIF Lvl <= Low THEN Pump := TRUE;
ELSIF Lvl >= High THEN Pump := FALSE;
END_IF;"""
    s = Simulator(st(code, [("Lvl", "REAL", None), ("Low", "REAL", "30"), ("High", "REAL", "80"), ("Pump", "BOOL", None), ("Fault", "BOOL", None)]))
    s.state["lvl"] = 20.0; run(s); assert s.state["pump"] and not s.state["fault"]
    s.state["lvl"] = 50.0; run(s); assert s.state["pump"]          # hystérésis
    s.state["lvl"] = 85.0; run(s); assert not s.state["pump"]
    s.state["lvl"] = 150.0; run(s); assert s.state["fault"]


def test_st_ton_call_and_seal():
    code = "Restart_Timer(IN := NOT Motor AND Start, PT := T#2s);\nMotor := EStop_OK AND Start AND (Motor OR Restart_Timer.Q);"
    s = Simulator(st(code, [("Start", "Bool", None), ("EStop_OK", "Bool", None), ("Motor", "Bool", None), ("Restart_Timer", "TON", None)]))
    s.state["start"] = True; s.state["estop_ok"] = True
    run(s, 15); assert not s.state["motor"]
    run(s, 8); assert s.state["motor"]
    s.state["start"] = False; run(s); assert not s.state["motor"]


def test_st_case_for_and_ctu():
    code = """CASE Step OF 1: Out := 10; 2, 3: Out := 20; ELSE Out := 0; END_CASE;
Sum := 0; FOR i := 1 TO 4 DO Sum := Sum + i; END_FOR;
Cnt(CU := Pulse, R := FALSE, PV := 2); Done := Cnt.Q;"""
    s = Simulator(st(code, [("Step", "DINT", None), ("Out", "DINT", None), ("Sum", "DINT", None), ("i", "DINT", None), ("Pulse", "BOOL", None), ("Cnt", "CTU", None), ("Done", "BOOL", None)]))
    s.state["step"] = 3; run(s); assert s.state["out"] == 20 and s.state["sum"] == 10 and not s.state["done"]
    for _ in range(2):
        s.state["pulse"] = True; run(s); s.state["pulse"] = False; run(s)
    assert s.state["done"]


def test_st_syntax_error_warns():
    s = Simulator(st("IF a THEN b := 1;", [("a", "BOOL", None), ("b", "BOOL", None)])); run(s)
    assert any("non simulée" in w for w in s.warnings)


def test_api(client):
    body = {"content": {"tags": [{"name": "I", "data_type": "BOOL"}, {"name": "O", "data_type": "BOOL"}],
                        "routines": [{"name": "Main", "language": "RLL", "code": "XIC(I)OTE(O);", "is_main": True}]},
            "set": {"i": True}}
    r = client.post("/api/simulate", json=body)
    assert r.status_code == 200
    d = r.json()
    assert d["state"]["o"] is True and d["trace"]["Main"][0]["tree"]["pout"] is True
    r2 = client.post("/api/simulate", json={**body, "state": d["state"], "set": {"i": False}})
    assert r2.json()["state"]["o"] is False


def test_scenario(client):
    content = {"tags": [{"name": "Start", "data_type": "BOOL"}, {"name": "Run", "data_type": "BOOL"}, {"name": "T1", "data_type": "TIMER", "initial": "1000"}, {"name": "Out", "data_type": "BOOL"}],
               "routines": [{"name": "Main", "language": "RLL", "is_main": True,
                             "code": "[XIC(Start),XIC(Run)]OTE(Run);\nXIC(Run)TON(T1,?,?);\nXIC(T1.DN)OTE(Out);"}]}
    script = "expect Out 0\nset Start 1\nwait 100\nset Start 0\nexpect Run 1\nexpect Out 0\nwait 1200\nexpect Out 1\nexpect Out 0\nbogus"
    d = client.post("/api/simulate/scenario", json={"content": content, "script": script}).json()
    ok = [r["ok"] for r in d["results"]]
    assert ok == [True] * 8 + [False, False]   # 9e = expect Out 0 raté, 10e = commande inconnue
    assert d["passed"] == 4 and d["failed"] == 2 and d["duration_ms"] == 1300
    assert any(v for _, v in d["signals"]["Out"])


def _aoi_program():
    from backend.plc.ir import Param
    aoi = AOI(name="Pump_Ctrl", parameters=[Param(name="Cmd", usage="input"), Param(name="Fault", usage="input"), Param(name="Run", usage="output")],
              locals=[Tag(name="Latched", data_type="BOOL"), Tag(name="Dly", data_type="TON")],
              routines=[Routine(name="Logic", language="RLL", is_main=True, code="XIC(Fault)OTL(Latched);\nXIC(Cmd)XIO(Latched)OTE(Run);")])
    tags = [Tag(name=n, data_type="BOOL") for n in ("Auto", "Flt", "Out", "Level_Hi")] + [Tag(name="P1", data_type="Pump_Ctrl"), Tag(name="Level", data_type="REAL")]
    return aoi, tags


def test_aoi_called_from_fbd():
    aoi, tags = _aoi_program()
    code = "Level_Hi := GT(Level, 80.0);\nP1: Pump_Ctrl(Cmd := AND(Auto, NOT(Level_Hi)), Fault := Flt);\nOut := P1.Run;"
    s = Simulator(ProgramContent(tags=tags, aois=[aoi], routines=[Routine(name="Main", language="FBD", code=code, is_main=True)]))
    s.state["auto"] = True; run(s); assert s.state["out"] and not s.warnings
    s.state["level"] = 90.0; run(s); assert not s.state["out"]            # niveau haut coupe la commande
    s.state["level"] = 10.0; s.state["flt"] = True; run(s)
    s.state["flt"] = False; run(s); assert not s.state["out"]            # défaut mémorisé dans l'instance


def test_aoi_called_from_st_with_named_outputs():
    aoi, tags = _aoi_program()
    code = "P1(Cmd := Auto, Fault := Flt, Run => Out);"
    s = Simulator(ProgramContent(tags=tags, aois=[aoi], routines=[Routine(name="Main", language="ST", code=code, is_main=True)]))
    s.state["auto"] = True; run(s); assert s.state["out"] and s.state["p1.run"]
    s.state["flt"] = True; run(s); assert not s.state["out"]


def test_function_block_with_st_body_and_inner_timer():
    from backend.plc.ir import Param
    fb = AOI(name="Delay_Out", parameters=[Param(name="In", usage="input"), Param(name="Q", usage="output")], locals=[Tag(name="T", data_type="TON")],
             routines=[Routine(name="Body", language="ST", is_main=True, code="T(IN := In, PT := T#300ms);\nQ := T.Q;")])
    c = ProgramContent(tags=[Tag(name="Go", data_type="BOOL"), Tag(name="Done", data_type="BOOL"), Tag(name="D1", data_type="Delay_Out")], aois=[fb],
                       routines=[Routine(name="Main", language="RLL", is_main=True, code="XIC(Go)Delay_Out(D1,Go,Done);\nXIC(Go)OTE(Go);")])
    c.routines[0].code = "Delay_Out(D1,Go,Done);"
    s = Simulator(c); s.state["go"] = True
    run(s, 2); assert not s.state["done"]
    run(s, 2); assert s.state["done"] and s.state["d1.t.q"] is True        # minuterie interne conservée par instance
    s.state["go"] = False; run(s); assert not s.state["done"]


def test_aoi_nested_and_jsr_inside_aoi():
    from backend.plc.ir import Param
    inner = AOI(name="Inv", parameters=[Param(name="A", usage="input"), Param(name="B", usage="output")],
                routines=[Routine(name="Main", language="RLL", is_main=True, code="XIO(A)OTE(B);")])
    outer = AOI(name="Wrap", parameters=[Param(name="X", usage="input"), Param(name="Y", usage="output")], locals=[Tag(name="I", data_type="Inv")],
                routines=[Routine(name="Main", language="RLL", is_main=True, code="JSR(Sub);"),
                          Routine(name="Sub", language="RLL", code="Inv(I,X,Y);")])
    c = ProgramContent(tags=[Tag(name="In", data_type="BOOL"), Tag(name="Out", data_type="BOOL"), Tag(name="W", data_type="Wrap")], aois=[inner, outer],
                       routines=[Routine(name="Main", language="RLL", is_main=True, code="Wrap(W,In,Out);")])
    s = Simulator(c)
    run(s); assert s.state["out"]            # In = 0 → inversé = 1
    s.state["in"] = True; run(s); assert not s.state["out"]
