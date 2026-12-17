"""Scénarios de test pour le simulateur : une suite de `set / wait / expect` rejouée sur le ladder.

    set PB_Start 1        # écrit une valeur (BOOL : 0/1/true/false ; sinon un nombre)
    wait 3500             # fait avancer le temps simulé (ms)
    expect Motor_Run 1    # compare ; opérateurs : = != < <= > >=
    force Sensor 1 / unforce Sensor / reset
"""
import re

from backend.plc.ir import ProgramContent
from backend.plc.sim import Simulator

MAX_SCANS = 20000
_OPS = {"=": lambda a, b: a == b, "==": lambda a, b: a == b, "!=": lambda a, b: a != b, "<": lambda a, b: a < b,
        "<=": lambda a, b: a <= b, ">": lambda a, b: a > b, ">=": lambda a, b: a >= b}


def _value(txt: str):
    t = txt.strip().lower()
    if t in ("true", "on"):
        return True
    if t in ("false", "off"):
        return False
    try:
        return int(t)
    except ValueError:
        return float(t)


def run(content: ProgramContent, script: str, step_ms: int = 50) -> dict:
    step_ms = max(1, min(int(step_ms), 1000))
    sim = Simulator(content)
    sim.scan(0)
    names = [t.name for t in content.tags if re.sub(r"\[.*\]$", "", t.data_type.strip()).upper() == "BOOL"]
    names += [f"{t.name}.DN" for t in content.tags if t.data_type.strip().upper() in ("TIMER", "COUNTER")]
    signals: dict[str, list[list]] = {n: [] for n in names}
    now, scans = 0, 0
    results: list[dict] = []

    def sample() -> None:
        for n in names:
            v = bool(sim.state.get(n.lower(), False))
            if not signals[n] or signals[n][-1][1] != v:
                signals[n].append([now, v])

    sample()
    for no, raw in enumerate(script.splitlines(), 1):
        line = raw.split("#", 1)[0].split("//", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        cmd, res = parts[0].lower(), {"line": no, "text": line, "ok": True, "info": ""}
        try:
            if cmd == "set" and len(parts) == 3:
                sim.state[parts[1].lower()] = _value(parts[2])
                sim.scan(0)
            elif cmd == "wait" and len(parts) == 2:
                total = int(float(parts[1]))
                done = 0
                while done < total:
                    d = min(step_ms, total - done)
                    scans += 1
                    if scans > MAX_SCANS:
                        raise ValueError("scénario trop long (limite de balayages atteinte)")
                    sim.scan(d)
                    done += d
                    now += d
                    sample()
            elif cmd == "expect" and len(parts) in (3, 4):
                op, val = ("=", parts[2]) if len(parts) == 3 else (parts[2], parts[3])
                if op not in _OPS:
                    raise ValueError(f"opérateur « {op} » inconnu")
                actual = sim.state.get(parts[1].lower())
                if actual is None:
                    raise ValueError(f"tag « {parts[1]} » inconnu")
                exp = _value(val)
                res["ok"] = bool(_OPS[op](float(actual), float(exp)))
                res["info"] = f"valeur = {int(actual) if isinstance(actual, bool) else actual}"
            elif cmd == "force" and len(parts) == 3:
                sim.forced[parts[1].lower()] = _value(parts[2])
                sim.scan(0)
            elif cmd == "unforce" and len(parts) == 2:
                sim.forced.pop(parts[1].lower(), None)
            elif cmd == "reset" and len(parts) == 1:
                sim.state = sim.initial_state()
                sim.forced.clear()
                sim.scan(0)
            else:
                raise ValueError("commande inconnue ou arguments invalides (set, wait, expect, force, unforce, reset)")
        except (ValueError, TypeError) as exc:
            res.update(ok=False, info=str(exc))
        sample()
        res["t"] = now
        results.append(res)
    expects = [r for r in results if r["text"].lower().startswith("expect")]
    return {"results": results, "duration_ms": now, "signals": {k: v for k, v in signals.items() if len(v) > 1 or k.lower() in
            {r["text"].split()[1].lower() for r in expects} | {r["text"].split()[1].lower() for r in results if r["text"].lower().startswith("set")}},
            "passed": sum(r["ok"] for r in expects), "failed": sum(not r["ok"] for r in results),
            "warnings": sim.warnings}
