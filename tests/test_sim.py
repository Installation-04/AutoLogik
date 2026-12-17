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


def test_st_routine_warns():
    c = ProgramContent(routines=[Routine(name="Main", language="ST", code="a := 1;", is_main=True)])
    s = Simulator(c); run(s); assert any("non simulée" in w for w in s.warnings)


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
