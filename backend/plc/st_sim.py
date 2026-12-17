"""Interpréteur de texte structuré (ST/SCL) pour le simulateur.

Sous-ensemble IEC 61131-3 : affectations, IF/ELSIF/ELSE, CASE, FOR, WHILE, REPEAT, RETURN/EXIT, expressions
(AND/OR/XOR/NOT/MOD, comparaisons, **), littéraux T#…, fonctions usuelles et blocs TON/TOF/TP/CTU/CTD/R_TRIG/F_TRIG/RS/SR.
Ce n'est pas un compilateur : ce qui n'est pas reconnu produit un avertissement et n'est pas exécuté.
"""
import math
import re

_TOK = re.compile(r"""
    \s+ | //[^\n]* | \(\*.*?\*\)
  | (?P<time>(?:T|TIME|LT)\#[-+]?[0-9_.]+(?:d|h|ms|m|s|us|ns)(?:[0-9_.]+(?:d|h|ms|m|s|us|ns))*)
  | (?P<hex>16\#[0-9A-Fa-f_]+) | (?P<num>\d+\.\d+(?:[eE][-+]?\d+)?|\d+)
  | (?P<str>'[^']*')
  | (?P<id>[%A-Za-z_"][\w"]*(?:\.[\w"]+|\[[^\]]*\])*)
  | (?P<op>:=|=>|<>|<=|>=|\*\*|\.\.|[-+*/()<>=,;:\[\]&])
""", re.X | re.S | re.I)

_UNITS = {"d": 86400000, "h": 3600000, "m": 60000, "s": 1000, "ms": 1, "us": 0.001, "ns": 0.000001}
_FB_ARGS = {"TON": ("IN", "PT"), "TOF": ("IN", "PT"), "TP": ("IN", "PT"), "CTU": ("CU", "R", "PV"), "CTD": ("CD", "LD", "PV"),
            "R_TRIG": ("CLK",), "F_TRIG": ("CLK",), "RS": ("SET", "RESET1"), "SR": ("SET1", "RESET")}
_MAX_STEPS = 20000


class StError(ValueError):
    pass


def time_ms(txt: str) -> float:
    body = txt.split("#", 1)[1].replace("_", "")
    return sum(float(n) * _UNITS[u.lower()] for n, u in re.findall(r"([-+]?[0-9.]+)(ms|us|ns|d|h|m|s)", body, re.I))


def tokenize(code: str) -> list[tuple[str, str]]:
    out, pos = [], 0
    while pos < len(code):
        m = _TOK.match(code, pos)
        if not m:
            raise StError(f"caractère « {code[pos]} » non reconnu")
        pos = m.end()
        if m.lastgroup:
            out.append((m.lastgroup, m.group(m.lastgroup)))
    return out


class Parser:
    def __init__(self, toks):
        self.t, self.i = toks, 0

    def peek(self, k=0):
        return self.t[self.i + k] if self.i + k < len(self.t) else ("eof", "")

    def kw(self, *names, k=0):
        ty, v = self.peek(k)
        return ty == "id" and v.upper() in names

    def eat(self):
        tok = self.peek(); self.i += 1; return tok

    def expect_op(self, op):
        if self.peek() != ("op", op):
            raise StError(f"« {op} » attendu près de « {self.peek()[1]} »")
        self.i += 1

    def expect_kw(self, name):
        if not self.kw(name):
            raise StError(f"{name} attendu près de « {self.peek()[1]} »")
        self.i += 1

    # ── instructions ──
    def block(self, *stops):
        out = []
        while self.peek()[0] != "eof" and not self.kw(*stops):
            s = self.stmt()
            if s:
                out.append(s)
        return out

    def stmt(self):
        ty, v = self.peek()
        if (ty, v) == ("op", ";"):
            self.i += 1; return None
        up = v.upper() if ty == "id" else ""
        if up == "IF":
            self.i += 1
            arms = [(self.expr(), None)]
            self.expect_kw("THEN"); arms[0] = (arms[0][0], self.block("ELSIF", "ELSE", "END_IF"))
            els = None
            while self.kw("ELSIF"):
                self.i += 1; c = self.expr(); self.expect_kw("THEN"); arms.append((c, self.block("ELSIF", "ELSE", "END_IF")))
            if self.kw("ELSE"):
                self.i += 1; els = self.block("END_IF")
            self.expect_kw("END_IF"); self._semi()
            return ("if", arms, els)
        if up == "CASE":
            self.i += 1; sel = self.expr(); self.expect_kw("OF")
            arms, els = [], None
            while not self.kw("END_CASE") and self.peek()[0] != "eof":
                if self.kw("ELSE"):
                    self.i += 1; els = self.block("END_CASE"); break
                labels = []
                while True:
                    a = self.expr(); b = a
                    if self.peek() == ("op", ".."):
                        self.i += 1; b = self.expr()
                    labels.append((a, b))
                    if self.peek() == ("op", ","):
                        self.i += 1; continue
                    break
                self.expect_op(":")
                body = []
                while not self._is_label() and not self.kw("ELSE", "END_CASE") and self.peek()[0] != "eof":
                    s = self.stmt()
                    if s:
                        body.append(s)
                arms.append((labels, body))
            self.expect_kw("END_CASE"); self._semi()
            return ("case", sel, arms, els)
        if up == "FOR":
            self.i += 1; var = self.eat()[1]; self.expect_op(":="); a = self.expr(); self.expect_kw("TO"); b = self.expr(); by = None
            if self.kw("BY"):
                self.i += 1; by = self.expr()
            self.expect_kw("DO"); body = self.block("END_FOR"); self.expect_kw("END_FOR"); self._semi()
            return ("for", var, a, b, by, body)
        if up == "WHILE":
            self.i += 1; c = self.expr(); self.expect_kw("DO"); body = self.block("END_WHILE"); self.expect_kw("END_WHILE"); self._semi()
            return ("while", c, body)
        if up == "REPEAT":
            self.i += 1; body = self.block("UNTIL"); self.expect_kw("UNTIL"); c = self.expr(); self.expect_kw("END_REPEAT"); self._semi()
            return ("repeat", body, c)
        if up in ("RETURN", "EXIT", "CONTINUE"):
            self.i += 1; self._semi(); return (up.lower(),)
        if ty == "id":
            nxt = self.peek(1)
            if nxt == ("op", ":="):
                self.i += 2; e = self.expr(); self._semi(); return ("assign", v, e)
            if nxt == ("op", "("):
                self.i += 2; args = self.args(); self._semi(); return ("call", v, args)
        raise StError(f"instruction non reconnue près de « {v} »")

    def _is_label(self):
        # début d'un libellé de CASE : constante(s) suivie(s) de ':' (pas ':=')
        j, depth = 0, 0
        while True:
            ty, v = self.peek(j)
            if ty == "eof" or (ty == "op" and v in (";", ":=")):
                return False
            if ty == "op" and v == ":":
                return j > 0
            if ty == "id" and v.upper() in ("ELSE", "END_CASE", "IF", "FOR", "WHILE", "CASE"):
                return False
            j += 1
            if j > 12:
                return False

    def _semi(self):
        if self.peek() == ("op", ";"):
            self.i += 1

    def args(self):
        out = []
        if self.peek() == ("op", ")"):
            self.i += 1; return out
        while True:
            ty, v = self.peek()
            if ty == "id" and self.peek(1) in (("op", ":="), ("op", "=>")):
                mode = self.peek(1)[1]; self.i += 2; out.append((v, mode, self.expr()))
            else:
                out.append((None, ":=", self.expr()))
            if self.peek() == ("op", ","):
                self.i += 1; continue
            self.expect_op(")")
            return out

    # ── expressions ──
    def expr(self):
        return self._bin(0)

    _LEVELS = [("OR",), ("XOR",), ("AND", "&"), ("=", "<>"), ("<", ">", "<=", ">="), ("+", "-"), ("*", "/", "MOD")]

    def _bin(self, lv):
        if lv == len(self._LEVELS):
            return self._pow()
        left = self._bin(lv + 1)
        while True:
            ty, v = self.peek()
            tok = v.upper() if ty in ("id", "op") else ""
            if tok in self._LEVELS[lv] and (ty == "op" or tok.isalpha()):
                self.i += 1; left = ("bin", tok, left, self._bin(lv + 1))
            else:
                return left

    def _pow(self):
        left = self._unary()
        if self.peek() == ("op", "**"):
            self.i += 1; return ("bin", "**", left, self._pow())
        return left

    def _unary(self):
        ty, v = self.peek()
        if ty == "id" and v.upper() == "NOT":
            self.i += 1; return ("not", self._unary())
        if (ty, v) == ("op", "-"):
            self.i += 1; return ("neg", self._unary())
        if (ty, v) == ("op", "+"):
            self.i += 1; return self._unary()
        return self._primary()

    def _primary(self):
        ty, v = self.eat()
        if ty == "num":
            return ("const", float(v) if "." in v or "e" in v.lower() else int(v))
        if ty == "hex":
            return ("const", int(v.split("#")[1].replace("_", ""), 16))
        if ty == "time":
            return ("const", int(time_ms(v)))
        if ty == "str":
            return ("const", v[1:-1])
        if (ty, v) == ("op", "("):
            e = self.expr(); self.expect_op(")"); return e
        if ty == "id":
            if v.upper() in ("TRUE", "FALSE"):
                return ("const", v.upper() == "TRUE")
            if self.peek() == ("op", "("):
                self.i += 1; return ("fn", v, self.args())
            return ("var", v)
        raise StError(f"expression inattendue près de « {v} »")


def parse(code: str):
    return Parser(tokenize(code)).block()


class _Exit(Exception):
    pass


class _Return(Exception):
    pass


class _Continue(Exception):
    pass


class Interp:
    def __init__(self, sim, ctx, depth: int = 0):
        self.sim, self.ctx, self.steps, self.depth = sim, ctx, 0, depth

    # ── valeurs ──
    def val(self, e):
        k = e[0]
        if k == "const":
            return e[1]
        if k == "var":
            return self.sim._val(e[1].replace('"', ""), self.ctx)
        if k == "not":
            return not self.val(e[1])
        if k == "neg":
            return -self.val(e[1])
        if k == "bin":
            return self.binop(e[1], self.val(e[2]), self.val(e[3]))
        if k == "fn":
            return self.func(e[1], e[2])
        return 0

    def binop(self, op, a, b):
        try:
            if op in ("AND", "&"):
                return (a and b) if isinstance(a, bool) and isinstance(b, bool) else int(a) & int(b)
            if op == "OR":
                return (a or b) if isinstance(a, bool) and isinstance(b, bool) else int(a) | int(b)
            if op == "XOR":
                return (a != b) if isinstance(a, bool) and isinstance(b, bool) else int(a) ^ int(b)
            if op == "=":
                return a == b
            if op == "<>":
                return a != b
            if op == "<":
                return a < b
            if op == ">":
                return a > b
            if op == "<=":
                return a <= b
            if op == ">=":
                return a >= b
            if op == "+":
                return a + b
            if op == "-":
                return a - b
            if op == "*":
                return a * b
            if op == "/":
                if b == 0:
                    self.sim._warn("st-div0", "ST : division par zéro, résultat 0.")
                    return 0
                return a // b if isinstance(a, int) and isinstance(b, int) and not isinstance(a, bool) else a / b
            if op == "MOD":
                return int(a) % int(b) if b else 0
            if op == "**":
                return a ** b
        except TypeError:
            self.sim._warn("st-type", "ST : opération entre types incompatibles ignorée.")
        return 0

    def func(self, name, args):
        up = name.upper()
        v = [self.val(a[2]) for a in args]
        if up == "ABS":
            return abs(v[0])
        if up == "SQRT":
            return math.sqrt(v[0]) if v[0] >= 0 else 0.0
        if up == "MIN":
            return min(v)
        if up == "MAX":
            return max(v)
        if up == "LIMIT":
            return max(v[0], min(v[1], v[2]))
        if up in ("TRUNC", "REAL_TO_INT", "LREAL_TO_INT", "REAL_TO_DINT", "TRUNC_INT", "FLOOR"):
            return math.floor(v[0]) if up == "FLOOR" else int(round(v[0])) if "_TO_" in up else int(v[0])
        if up == "SEL":
            return v[2] if v[0] else v[1]
        if up in ("EXP", "LN", "LOG", "SIN", "COS", "TAN", "ATAN"):
            f = {"EXP": math.exp, "LN": math.log, "LOG": math.log10, "SIN": math.sin, "COS": math.cos, "TAN": math.tan, "ATAN": math.atan}[up]
            try:
                return f(v[0])
            except ValueError:
                return 0.0
        if "_TO_" in up:
            dst = up.split("_TO_")[1]
            if dst in ("REAL", "LREAL"):
                return float(v[0])
            if dst == "BOOL":
                return bool(v[0])
            return int(round(v[0])) if isinstance(v[0], float) else int(v[0])
        self.sim._warn(f"st-fn:{up}", f"ST : fonction {name} non simulée (valeur 0).")
        return 0

    # ── exécution ──
    def run(self, stmts):
        for s in stmts:
            self.exec(s)

    def tick(self):
        self.steps += 1
        if self.steps > _MAX_STEPS:
            self.sim._warn("st-loop", "ST : boucle interrompue (trop d'itérations dans un balayage).")
            raise _Return

    def exec(self, s):
        k = s[0]
        self.tick()
        if k == "assign":
            self.sim._set(s[1].replace('"', ""), self.val(s[2]), self.ctx)
        elif k == "if":
            for cond, body in s[1]:
                if self.val(cond):
                    self.run(body); return
            if s[2] is not None:
                self.run(s[2])
        elif k == "case":
            sel = self.val(s[1])
            for labels, body in s[2]:
                if any(self.val(a) <= sel <= self.val(b) for a, b in labels):
                    self.run(body); return
            if s[3] is not None:
                self.run(s[3])
        elif k == "for":
            _, var, a, b, by, body = s
            i, end, step = self.val(a), self.val(b), (self.val(by) if by else 1)
            if step == 0:
                return
            try:
                while (i <= end) if step > 0 else (i >= end):
                    self.sim._set(var, i, self.ctx)
                    try:
                        self.run(body)
                    except _Continue:
                        pass
                    i += step; self.tick()
            except _Exit:
                pass
        elif k == "while":
            try:
                while self.val(s[1]):
                    try:
                        self.run(s[2])
                    except _Continue:
                        pass
                    self.tick()
            except _Exit:
                pass
        elif k == "repeat":
            try:
                while True:
                    try:
                        self.run(s[1])
                    except _Continue:
                        pass
                    self.tick()
                    if self.val(s[2]):
                        break
            except _Exit:
                pass
        elif k == "exit":
            raise _Exit
        elif k == "continue":
            raise _Continue
        elif k == "return":
            raise _Return
        elif k == "call":
            self.call(s[1], s[2])

    def call_user_block(self, aoi, key: str, args) -> None:
        """Appel d'une AOI / d'un bloc fonction utilisateur : entrées → exécution de sa logique → sorties."""
        sim = self.sim
        by_name = {p.name.lower(): p for p in aoi.parameters}
        ins_order = [p for p in aoi.parameters if p.usage in ("input", "inout")]
        ins: dict[str, object] = {}
        outs: list[tuple[str, str]] = []
        pos = 0
        for an, mode, e in args:
            if an is None:
                an = ins_order[pos].name if pos < len(ins_order) else ""; pos += 1
            if an.lower() not in by_name:
                sim._warn(f"st-aoi-arg:{aoi.name}:{an}", f"« {aoi.name} » n'a pas de paramètre « {an} » : ignoré.")
                continue
            if mode == "=>":
                outs.append((by_name[an.lower()].name, e[1] if e[0] == "var" else ""))
            else:
                ins[by_name[an.lower()].name] = self.val(e)
        sim.call_aoi(aoi, key, ins, self.depth)
        for pname, target in outs:
            if target:
                sim._set(target, sim.state.get(f"{key}.{pname.lower()}", 0), self.ctx)

    # ── blocs fonctionnels ──
    def call(self, inst: str, args):
        sim, ctx = self.sim, self.ctx
        name = inst.replace('"', "")
        key = sim._key(name, ctx)
        typ = sim.type_of(name, self.ctx)
        for alias in ("IEC_TIMER", "TON_TIME", "IEC_SCOUNTER", "IEC_COUNTER"):
            typ = typ.replace(alias, "")
        aoi = sim.aois.get(typ.lower()) or sim.aois.get(name.lower())
        if aoi is not None and typ not in _FB_ARGS:
            self.call_user_block(aoi, key, args)
            return
        if typ not in _FB_ARGS:
            names = {a[0].upper() for a in args if a[0]}
            typ = "TON" if {"IN", "PT"} <= names else "CTU" if {"CU", "PV"} <= names else typ
        if typ not in _FB_ARGS:
            sim._warn(f"st-call:{key}", f"ST : appel de « {name} » non simulé (type « {typ or 'inconnu'} »).")
            return
        order = _FB_ARGS[typ]
        got: dict[str, object] = {}
        outs: list[tuple[str, str]] = []
        pos = 0
        for an, mode, e in args:
            if an is None:
                an = order[pos] if pos < len(order) else ""; pos += 1
            if mode == "=>":
                outs.append((an.upper(), e[1] if e[0] == "var" else ""))
            else:
                got[an.upper()] = self.val(e)
        st = sim.state
        g = lambda n, d=0: got.get(n, st.get(f"{key}.{n.lower()}", d))   # noqa: E731
        dt = int(sim.dt)

        def put(**kw):
            for n, v in kw.items():
                if f"{key}.{n}" not in sim.forced:
                    st[f"{key}.{n}"] = v

        if typ in ("TON", "TOF", "TP"):
            inp, pt = bool(g("IN", False)), int(g("PT", 0))
            et, q, prev = int(st.get(f"{key}.et", 0)), bool(st.get(f"{key}.q", False)), bool(st.get(f"{key}.in_prev", False))
            if typ == "TON":
                et = min(et + dt, pt) if inp else 0
                q = inp and et >= pt
            elif typ == "TOF":
                if inp:
                    et, q = 0, True
                elif q:
                    et += dt
                    if et >= pt:
                        et, q = pt, False
                else:
                    et = 0
            else:   # TP : impulsion de durée PT sur front montant
                if q:
                    et += dt
                    if et >= pt:
                        q = False
                        et = pt if inp else 0
                elif inp and not prev:
                    q, et = True, 0
                elif not inp:
                    et = 0
            put(pt=pt, et=et, q=q, in_prev=inp, pre=pt, acc=et, dn=q, en=inp, tt=(inp and not q) if typ == "TON" else False)
        elif typ in ("CTU", "CTD"):
            pv = int(g("PV", 0))
            cv = int(st.get(f"{key}.cv", 0))
            edge_k = "CU" if typ == "CTU" else "CD"
            cur = bool(got.get(edge_k, False)); prev = bool(st.get(f"{key}.in_prev", False))
            if typ == "CTU":
                if got.get("R"):
                    cv = 0
                elif cur and not prev:
                    cv += 1
                q = cv >= pv
            else:
                if got.get("LD"):
                    cv = pv
                elif cur and not prev:
                    cv -= 1
                q = cv <= 0
            put(cv=cv, q=q, pv=pv, in_prev=cur)
        elif typ in ("R_TRIG", "F_TRIG"):
            clk, prev = bool(g("CLK", False)), bool(st.get(f"{key}.in_prev", False))
            put(q=(clk and not prev) if typ == "R_TRIG" else (prev and not clk), in_prev=clk)
        elif typ in ("RS", "SR"):
            s_, r_ = (got.get("SET") if typ == "RS" else got.get("SET1")), (got.get("RESET1") if typ == "RS" else got.get("RESET"))
            q = bool(st.get(f"{key}.q1", False))
            q = (bool(s_) or q) and not bool(r_) if typ == "RS" else bool(s_) or (q and not bool(r_))
            put(q1=q)
        for out_name, target in outs:
            member = {"Q": "q", "ET": "et", "CV": "cv", "Q1": "q1"}.get(out_name, out_name.lower())
            if target:
                sim._set(target, st.get(f"{key}.{member}", 0), ctx)


def run_code(sim, name: str, code: str, ctx, cache_key: str, depth: int = 0) -> None:
    if cache_key not in sim._parsed:
        try:
            sim._parsed[cache_key] = parse(code)
        except StError as exc:
            sim._parsed[cache_key] = None
            sim._warn(f"st-parse:{cache_key}", f"Routine « {name} » non simulée : {exc}.")
    prog = sim._parsed[cache_key]
    if prog is None:
        return
    try:
        Interp(sim, ctx, depth).run(prog)
    except (_Return, _Exit, _Continue):
        pass
