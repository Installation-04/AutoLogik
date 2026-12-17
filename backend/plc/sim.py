"""Simulateur de ladder (Logix texte) : balayage d'automate déterministe, temporisateurs/compteurs, AOI ladder.

Sans état côté serveur : le client renvoie l'état à chaque pas. Ladder, texte structuré (ST/SCL), FBD (converti en ST) et AOI / blocs fonction (appelés depuis n'importe quel langage) sont simulés.
Approximation de la sémantique Logix (voir docs/compatibility.md) : ce n'est pas un émulateur de contrôleur.
"""
import ast
import math
import re
from dataclasses import dataclass, field

from backend.plc import ladder
from backend.plc.ir import AOI, ProgramContent, Routine

_NUM = re.compile(r"^[-+]?(\d+\.?\d*|\.\d+)$")
_HEX = re.compile(r"^16#([0-9A-Fa-f_]+)$")
_IDX = re.compile(r"\[([^\]]+)\]")
_ID = re.compile(r"[A-Za-z_]\w*(?:\.\w+|\[[^\]]*\])*")
_INT_TYPES = {"SINT", "INT", "DINT", "LINT", "BYTE", "WORD", "DWORD", "UINT", "UDINT"}
_MAX_DEPTH = 8
_TIMERS = ("TON", "TOF", "RTO")
_COUNTERS = ("CTU", "CTD")
_CMP = {"EQU": lambda a, b: a == b, "NEQ": lambda a, b: a != b, "LES": lambda a, b: a < b,
        "LEQ": lambda a, b: a <= b, "GRT": lambda a, b: a > b, "GEQ": lambda a, b: a >= b}
_MATH2 = {"ADD": lambda a, b: a + b, "SUB": lambda a, b: a - b, "MUL": lambda a, b: a * b}
_ALLOWED = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.Compare, ast.Call, ast.Name, ast.Constant, ast.Load,
            ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Mod, ast.Pow, ast.USub, ast.UAdd, ast.Not, ast.And, ast.Or,
            ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE)


class _Return(Exception):
    pass


def _to_python(expr: str) -> str:
    out, i = [], 0
    s = expr.strip()
    while i < len(s):
        if s[i].isspace():
            i += 1
            continue
        m = re.compile(r"\d+\.\d*|\.\d+|\d+").match(s, i)
        if m:
            out.append(m.group(0)); i = m.end(); continue
        m = _ID.match(s, i)
        if m:
            w = m.group(0)
            up = w.upper()
            rest = s[m.end():].lstrip()
            if up in ("AND", "OR", "NOT"):
                out.append(up.lower())
            elif up == "MOD":
                out.append("%")
            elif up in ("TRUE", "FALSE"):
                out.append("True" if up == "TRUE" else "False")
            elif up in ("ABS", "SQR") and rest.startswith("("):
                out.append("abs" if up == "ABS" else "sqrt")
            else:
                out.append(f"V({w!r})")
            i = m.end(); continue
        for op, py in (("<>", "!="), ("<=", "<="), (">=", ">="), ("**", "**"), ("=", "=="), ("<", "<"), (">", ">"),
                       ("+", "+"), ("-", "-"), ("*", "*"), ("/", "/"), ("(", "("), (")", ")")):
            if s.startswith(op, i):
                out.append(py); i += len(op); break
        else:
            raise ValueError(f"Caractère « {s[i]} » non pris en charge dans l'expression")
    return " ".join(out)


@dataclass
class _Ctx:
    prefix: str = ""
    aoi: AOI | None = None                    # AOI en cours d'exécution (portée locale) ; None = portée programme


class Simulator:
    def __init__(self, content: ProgramContent, state: dict | None = None, forced: dict | None = None) -> None:
        self.content = content
        self.aois: dict[str, AOI] = {a.name.lower(): a for a in content.aois}
        self.types = {t.name.lower(): t.data_type.strip().upper() for t in content.tags}
        self.routines = {r.name.lower(): r for r in content.routines}
        self.forced = {k.lower(): v for k, v in (forced or {}).items()}
        self.warnings: list[str] = []
        self._warned: set[str] = set()
        self.state: dict = state if state is not None else self.initial_state()
        self._parsed: dict[str, list[dict]] = {}
        self.dt = 0.0

    # ───────── état initial ─────────
    @staticmethod
    def _literal(v, default=0):
        if v is None or v == "":
            return default
        s = str(v).strip()
        if s.upper() in ("TRUE", "FALSE"):
            return s.upper() == "TRUE"
        m = _HEX.match(s)
        if m:
            return int(m.group(1).replace("_", ""), 16)
        try:
            return int(s)
        except ValueError:
            try:
                return float(s)
            except ValueError:
                return default

    def _init_var(self, st: dict, key: str, dtype: str, initial, aoi_names: set | None = None) -> None:
        dt = dtype.strip().upper()
        base = re.sub(r"\[.*\]$", "", dt)
        if base in ("TIMER", "TON", "TOF", "RTO"):
            st.update({f"{key}.pre": int(self._literal(initial, 0)), f"{key}.acc": 0, f"{key}.en": False, f"{key}.tt": False, f"{key}.dn": False})
        elif base in ("COUNTER", "CTU", "CTD"):
            st.update({f"{key}.pre": int(self._literal(initial, 0)), f"{key}.acc": 0, f"{key}.cu": False, f"{key}.cd": False,
                       f"{key}.dn": False, f"{key}.ov": False, f"{key}.un": False})
        elif base.lower() in self.aois:
            a = self.aois[base.lower()]
            for p in a.parameters:
                self._init_var(st, f"{key}.{p.name.lower()}", p.data_type, p.default)
            for t in a.locals:
                self._init_var(st, f"{key}.{t.name.lower()}", t.data_type, t.initial)
        elif base == "BOOL":
            st[key] = bool(self._literal(initial, False))
        elif base in ("REAL", "LREAL"):
            st[key] = float(self._literal(initial, 0.0))
        elif base == "STRING":
            st[key] = str(initial or "")
        else:
            st[key] = int(self._literal(initial, 0)) if not isinstance(self._literal(initial, 0), float) else self._literal(initial, 0)

    def initial_state(self) -> dict:
        st: dict = {"__scan": 0, "__time": 0}
        for t in self.content.tags:
            self._init_var(st, t.name.lower(), t.data_type, t.initial)
        return st

    # ───────── accès aux valeurs ─────────
    def _key(self, name: str, ctx: _Ctx) -> str:
        n = name.strip()
        n = _IDX.sub(lambda m: f"[{int(self._num(self._val(m.group(1), ctx)))}]", n)
        return (ctx.prefix + n).lower()

    @staticmethod
    def _num(v):
        return v if isinstance(v, (int, float)) and not isinstance(v, bool) else int(bool(v)) if isinstance(v, bool) else 0

    def _val(self, expr: str, ctx: _Ctx):
        s = expr.strip()
        if not s:
            return 0
        if s.upper() in ("TRUE", "FALSE"):
            return s.upper() == "TRUE"
        m = _HEX.match(s)
        if m:
            return int(m.group(1).replace("_", ""), 16)
        if _NUM.match(s):
            return float(s) if "." in s else int(s)
        return self.state.get(self._key(s, ctx), 0)

    def _set(self, name: str, v, ctx: _Ctx) -> None:
        k = self._key(name, ctx)
        if k in self.forced:
            return
        base = re.split(r"[.\[]", k)[0]
        typ = self.types.get(base, "") if not ctx.prefix else ""
        if k.endswith((".dn", ".tt", ".en", ".cu", ".cd", ".ov", ".un")) or typ == "BOOL" or isinstance(self.state.get(k), bool):
            v = bool(v)
        elif typ in _INT_TYPES or k.endswith((".acc", ".pre")) or isinstance(self.state.get(k), int):
            v = int(v)
        elif typ in ("REAL", "LREAL"):
            v = float(v)
        self.state[k] = v

    def _expr(self, text: str, ctx: _Ctx):
        try:
            tree = ast.parse(_to_python(text), mode="eval")
            for n in ast.walk(tree):
                if not isinstance(n, _ALLOWED):
                    raise ValueError("expression non prise en charge")
                if isinstance(n, ast.Call) and not (isinstance(n.func, ast.Name) and n.func.id in ("V", "abs", "sqrt")):
                    raise ValueError("fonction non prise en charge")
            return eval(compile(tree, "<expr>", "eval"), {"__builtins__": {}}, {"V": lambda n: self._val(n, ctx), "abs": abs, "sqrt": math.sqrt})  # noqa: S307 — AST filtré
        except (ValueError, SyntaxError, ZeroDivisionError, TypeError) as exc:
            self._warn(f"expr:{text}", f"Expression « {text} » non évaluable ({exc}).")
            return 0

    def _warn(self, key: str, msg: str) -> None:
        if key not in self._warned:
            self._warned.add(key)
            self.warnings.append(msg)

    # ───────── exécution ─────────
    def _rungs(self, r: Routine, ctx_key: str) -> list[dict]:
        if ctx_key not in self._parsed:
            self._parsed[ctx_key] = ladder.parse_routine(r.code)
        return self._parsed[ctx_key]

    def _run(self, r: Routine, ctx: _Ctx, depth: int, key: str) -> None:
        if depth > _MAX_DEPTH:
            self._warn("depth", "Appels imbriqués trop profonds (récursion ?) : exécution interrompue.")
            return
        if r.language == "ST":
            from backend.plc import st_sim
            st_sim.run_code(self, r.name, r.code, ctx, "st:" + key, depth)
            return
        if r.language == "FBD":
            from backend.plc import fbd, st_sim
            ck = "fbd:" + key
            if ck not in self._parsed:
                try:
                    st_text, warns = fbd.to_st(r.code, self.content.aois)
                except ValueError as exc:
                    st_text, warns = None, [str(exc)]
                for w in warns:
                    self._warn(f"fbd:{r.name}:{w}", f"FBD « {r.name} » : {w}")
                self._parsed[ck] = st_text
            if self._parsed[ck] is not None:
                st_sim.run_code(self, r.name, self._parsed[ck], ctx, "st:" + ck, depth)   # le FBD est converti en texte structuré, puis exécuté
            return
        if r.language != "RLL":
            self._warn(f"lang:{r.name}", f"Routine « {r.name} » ({r.language}) non simulée.")
            return
        for rung in self._rungs(r, key):
            if "error" in rung:
                self._warn(f"rung:{key}:{rung['number']}", f"{r.name}, échelon {rung['number']} : {rung['error']}")
                continue
            try:
                self._node(rung["tree"], True, ctx, depth)
            except _Return:
                return

    def _node(self, n: dict, pin: bool, ctx: _Ctx, depth: int) -> bool:
        n["pin"] = bool(pin)
        if n["type"] == "seq":
            p = pin
            for it in n["items"]:
                p = self._node(it, p, ctx, depth)
        elif n["type"] == "branch":
            outs = [self._node(path, pin, ctx, depth) for path in n["paths"]]
            p = any(outs)
        else:
            p = self._inst(n, bool(pin), ctx, depth)
        n["pout"] = bool(p)
        return bool(p)

    def _inst(self, n: dict, pin: bool, ctx: _Ctx, depth: int) -> bool:
        name, a = n["name"].upper(), n["args"]
        arg = lambda i: a[i] if i < len(a) else ""  # noqa: E731
        v = lambda i: self._val(arg(i), ctx)         # noqa: E731
        if name in ("XIC", "XIO"):
            val = bool(v(0))
            n["val"] = int(val)
            return pin and (val if name == "XIC" else not val)
        if name in _CMP:
            res = _CMP[name](v(0), v(1))
            n["val"] = f"{self._fmt(v(0))} / {self._fmt(v(1))}"
            return pin and res
        if name == "LIM":
            lo, t, hi = v(0), v(1), v(2)
            return pin and ((lo <= t <= hi) if lo <= hi else (t >= lo or t <= hi))
        if name == "CMP":
            return pin and bool(self._expr(arg(0), ctx))
        if name == "OTE":
            self._set(arg(0), pin, ctx); n["val"] = int(pin); return pin
        if name == "OTL":
            if pin:
                self._set(arg(0), True, ctx)
            n["val"] = int(bool(v(0))); return pin
        if name == "OTU":
            if pin:
                self._set(arg(0), False, ctx)
            n["val"] = int(bool(v(0))); return pin
        if name in ("ONS", "OSR", "OSF"):
            k = self._key(arg(0), ctx)
            prev = bool(self.state.get(k, False))
            out = (pin and not prev) if name != "OSF" else (prev and not pin)
            if k not in self.forced:
                self.state[k] = pin
            if name != "ONS":
                self._set(arg(1), out, ctx)
            return out
        if name in _TIMERS:
            return self._timer(n, name, pin, ctx)
        if name in _COUNTERS:
            return self._counter(n, name, pin, ctx)
        if name == "RES":
            if not pin:
                return pin
            k = self._key(arg(0), ctx)
            for m, z in ((".acc", 0), (".dn", False), (".tt", False), (".en", False), (".ov", False), (".un", False), (".cu", False), (".cd", False)):
                if k + m in self.state and (k + m) not in self.forced:
                    self.state[k + m] = z
            return pin
        if name == "MOV":
            if pin:
                self._set(arg(1), v(0), ctx)
            return pin
        if name == "CLR":
            if pin:
                self._set(arg(0), 0, ctx)
            return pin
        if name in _MATH2 or name in ("DIV", "MOD"):
            if pin:
                x, y = v(0), v(1)
                if name in ("DIV", "MOD") and y == 0:
                    self._warn(f"div0:{n['name']}", f"{name} : division par zéro, résultat inchangé (le contrôleur lèverait un défaut mineur).")
                else:
                    r = _MATH2[name](x, y) if name in _MATH2 else (x / y if name == "DIV" else math.fmod(x, y))
                    self._set(arg(2), r, ctx)
            return pin
        if name in ("NEG", "ABS", "SQR", "NOT"):
            if pin:
                x = v(0)
                self._set(arg(1), {"NEG": -x, "ABS": abs(x), "SQR": math.sqrt(x) if x >= 0 else 0, "NOT": ~int(x)}[name], ctx)
            return pin
        if name == "CPT":
            if pin:
                self._set(arg(0), self._expr(arg(1), ctx), ctx)
            return pin
        if name == "JSR":
            pool = {x.name.lower(): x for x in ctx.aoi.routines} if ctx.aoi else self.routines
            sub = pool.get(arg(0).lower())
            if pin and sub is not None:
                self._run(sub, ctx, depth + 1, (f"aoi:{ctx.aoi.name.lower()}:" if ctx.aoi else "") + sub.name.lower())
            elif pin:
                self._warn(f"jsr:{arg(0)}", f"JSR : routine « {arg(0)} » introuvable.")
            return pin
        if name == "RET":
            if pin:
                raise _Return
            return pin
        if name in ("SBR", "NOP"):
            return pin
        if name == "AFI":
            return False
        if name.lower() in self.aois or n["name"].lower() in self.aois:
            return self._aoi(n, pin, ctx, depth)
        self._warn(f"inst:{name}", f"Instruction {name} non simulée : traitée comme un passage (le résultat peut différer du contrôleur).")
        return pin

    @staticmethod
    def _fmt(x):
        return f"{x:.4g}" if isinstance(x, float) else str(int(x) if isinstance(x, bool) else x)

    def _timer(self, n: dict, name: str, pin: bool, ctx: _Ctx) -> bool:
        k = self._key(n["args"][0] if n["args"] else "", ctx)
        pre = n["args"][1] if len(n["args"]) > 1 else ""
        if _NUM.match(pre.strip() or "x") and float(pre) > 0 and (k + ".pre") not in self.forced:
            self.state[k + ".pre"] = int(float(pre))
        st = self.state
        for m, z in ((".pre", 0), (".acc", 0), (".en", False), (".tt", False), (".dn", False)):
            st.setdefault(k + m, z)
        pre_v, acc = st[k + ".pre"], st[k + ".acc"]
        dt = int(self.dt)
        if name == "TON":
            if pin:
                acc = min(acc + dt, max(pre_v, acc))
                st[k + ".en"], st[k + ".dn"] = True, acc >= pre_v
                st[k + ".tt"] = not st[k + ".dn"]
            else:
                acc, st[k + ".en"], st[k + ".tt"], st[k + ".dn"] = 0, False, False, False
        elif name == "RTO":
            if pin:
                acc = min(acc + dt, max(pre_v, acc))
                st[k + ".en"], st[k + ".dn"] = True, acc >= pre_v
                st[k + ".tt"] = not st[k + ".dn"]
            else:
                st[k + ".en"], st[k + ".tt"] = False, False
        else:   # TOF
            if pin:
                acc, st[k + ".en"], st[k + ".dn"], st[k + ".tt"] = 0, True, True, False
            else:
                st[k + ".en"] = False
                if st[k + ".dn"]:
                    acc = acc + dt
                    if acc >= pre_v:
                        st[k + ".dn"], st[k + ".tt"] = False, False
                    else:
                        st[k + ".tt"] = True
        if k + ".acc" not in self.forced:
            st[k + ".acc"] = int(acc)
        n["info"] = [f"ACC {int(st[k + '.acc'])} / PRE {int(pre_v)}", "DN=" + str(int(st[k + ".dn"])) + "  TT=" + str(int(st[k + ".tt"]))]
        return pin

    def _counter(self, n: dict, name: str, pin: bool, ctx: _Ctx) -> bool:
        k = self._key(n["args"][0] if n["args"] else "", ctx)
        pre = n["args"][1] if len(n["args"]) > 1 else ""
        st = self.state
        if _NUM.match(pre.strip() or "x") and float(pre) > 0 and (k + ".pre") not in self.forced:
            st[k + ".pre"] = int(float(pre))
        for m, z in ((".pre", 0), (".acc", 0), (".cu", False), (".cd", False), (".dn", False), (".ov", False), (".un", False)):
            st.setdefault(k + m, z)
        flag = ".cu" if name == "CTU" else ".cd"
        if pin and not st[k + flag] and (k + ".acc") not in self.forced:
            st[k + ".acc"] += 1 if name == "CTU" else -1
        st[k + flag] = pin
        st[k + ".dn"] = st[k + ".acc"] >= st[k + ".pre"]
        n["info"] = [f"ACC {st[k + '.acc']} / PRE {st[k + '.pre']}", "DN=" + str(int(st[k + ".dn"]))]
        return pin

    def type_of(self, name: str, ctx: _Ctx) -> str:
        """Type déclaré de la variable `name` (premier segment) dans la portée courante : locale/paramètre d'AOI ou tag du programme."""
        first = re.split(r"[.\[]", name.strip())[0].lower()
        if ctx.aoi:
            for v in [*ctx.aoi.parameters, *ctx.aoi.locals]:
                if v.name.lower() == first:
                    return re.sub(r"\[.*\]$", "", v.data_type.strip()).upper()
            return ""
        return re.sub(r"\[.*\]$", "", self.types.get(first, "")).upper()

    def aoi_main(self, a: AOI) -> Routine | None:
        return next((r for r in a.routines if r.is_main), a.routines[0] if a.routines else None)

    def call_aoi(self, a: AOI, inst_key: str, inputs: dict[str, object], depth: int) -> None:
        """Exécute l'AOI / le bloc fonction `a` pour l'instance `inst_key` (état conservé d'un balayage à l'autre)."""
        main = self.aoi_main(a)
        if main is None:
            return
        pre = inst_key + "."
        for name, v in inputs.items():
            if pre + name.lower() not in self.forced:
                self.state[pre + name.lower()] = v
        self._run(main, _Ctx(prefix=pre, aoi=a), depth + 1, f"aoi:{a.name.lower()}")

    def _aoi(self, n: dict, pin: bool, ctx: _Ctx, depth: int) -> bool:
        a = self.aois.get(n["name"].lower())
        args = n["args"]
        if not args:
            return pin
        pre = self._key(args[0].strip(), ctx) + "."
        if pin:
            ins = {p.name: self._val(args[i + 1], ctx) for i, p in enumerate(a.parameters)
                   if i + 1 < len(args) and p.usage in ("input", "inout") and args[i + 1].strip()}
            self.call_aoi(a, pre[:-1], ins, depth)
            for i, p in enumerate(a.parameters):
                if i + 1 < len(args) and p.usage in ("output", "inout") and args[i + 1].strip():
                    self._set(args[i + 1], self.state.get(pre + p.name.lower(), 0), ctx)
        n["val"] = None
        return pin

    # ───────── balayage ─────────
    def scan(self, dt_ms: float) -> None:
        self.dt = float(dt_ms)
        for k, v in self.forced.items():
            self.state[k] = v
        main = next((r for r in self.content.routines if r.is_main), None) or next((r for r in self.content.routines if r.language == "RLL"), None)
        if main is None:
            self._warn("nomain", "Aucune routine à simuler.")
        else:
            self._run(main, _Ctx(), 0, main.name.lower())
        for k, v in self.forced.items():
            self.state[k] = v
        self.state["__scan"] = int(self.state.get("__scan", 0)) + 1
        self.state["__time"] = int(self.state.get("__time", 0)) + int(dt_ms)

    def trace(self) -> dict:
        """Échelons annotés (power in/out, valeurs) des routines ladder du programme, pour l'affichage."""
        out = {}
        for r in self.content.routines:
            if r.language == "RLL":
                out[r.name] = self._rungs(r, r.name.lower())
        return out

    def watch(self) -> list[dict]:
        rows = []
        for t in self.content.tags:
            k = t.name.lower()
            typ = re.sub(r"\[.*\]$", "", t.data_type.strip()).upper()
            row = {"name": t.name, "type": t.data_type, "description": t.description, "forced": k in self.forced}
            if typ in ("TIMER", "COUNTER", "TON", "TOF", "RTO", "CTU", "CTD") or typ.lower() in self.aois:
                pre = k + "."
                row["members"] = {kk[len(pre):]: vv for kk, vv in self.state.items() if kk.startswith(pre)}
                row["forced_members"] = sorted(kk[len(pre):] for kk in self.forced if kk.startswith(pre))
                if typ.lower() in self.aois:
                    row["aoi"] = self.aois[typ.lower()].name
                    row["usage"] = {p.name.lower(): p.usage for p in self.aois[typ.lower()].parameters}
            else:
                row["value"] = self.state.get(k, 0)
            rows.append(row)
        return rows
