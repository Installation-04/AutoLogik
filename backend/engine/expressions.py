"""Safe expression evaluation and {{template}} resolution. No eval()/exec()."""
import ast
import json
import operator
import re
from typing import Any

TEMPLATE_RE = re.compile(r"\{\{\s*([^{}]+?)\s*\}\}")
_WHOLE_RE = re.compile(r"^\{\{\s*([^{}]+?)\s*\}\}$")


def lookup(context: Any, path: str) -> Any:
    cur = context
    for part in path.strip().split("."):
        if isinstance(cur, dict):
            cur = cur.get(part)
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            return None
        if cur is None:
            return None
    return cur


def to_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def resolve(value: Any, context: dict) -> Any:
    """Resolve templates recursively. A string that is exactly one template keeps its native type."""
    if isinstance(value, str):
        whole = _WHOLE_RE.match(value)
        if whole:
            return lookup(context, whole.group(1))
        return TEMPLATE_RE.sub(lambda m: to_text(lookup(context, m.group(1))), value)
    if isinstance(value, dict):
        return {k: resolve(v, context) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve(v, context) for v in value]
    return value


# ── Expressions ──────────────────────────────────────────────────────────────

_CONSTS = {"true": True, "True": True, "false": False, "False": False, "null": None, "None": None}
_BIN = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Mod: operator.mod,
}
_CMP = {
    ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt, ast.LtE: operator.le,
    ast.Gt: operator.gt, ast.GtE: operator.ge,
    ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b,
    ast.Is: operator.is_, ast.IsNot: operator.is_not,
}
_FUNCS = {
    "len": len, "str": to_text, "int": int, "float": float, "abs": abs,
    "lower": lambda s: to_text(s).lower(), "upper": lambda s: to_text(s).upper(),
    "startswith": lambda s, p: to_text(s).startswith(to_text(p)),
    "endswith": lambda s, p: to_text(s).endswith(to_text(p)),
    "contains": lambda s, p: to_text(p) in to_text(s),
    "empty": lambda v: v in (None, "", [], {}),
}


def _num(v: Any) -> Any:
    if isinstance(v, str):
        try:
            return float(v)
        except ValueError:
            return v
    return v


def _compare(op: type, a: Any, b: Any) -> bool:
    # Template values often arrive as strings ("200"); compare numerically when one side is a number.
    if op in (ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE):
        a_num = isinstance(a, (int, float)) and not isinstance(a, bool)
        b_num = isinstance(b, (int, float)) and not isinstance(b, bool)
        if a_num != b_num:
            a, b = (a, _num(b)) if a_num else (_num(a), b)
    return _CMP[op](a, b)


def _eval(node: ast.AST) -> Any:
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id in _CONSTS:
            return _CONSTS[node.id]
        raise ValueError(f"unknown name '{node.id}' (wrap variables in {{{{ }}}})")
    if isinstance(node, (ast.List, ast.Tuple)):
        return [_eval(e) for e in node.elts]
    if isinstance(node, ast.BoolOp):
        if isinstance(node.op, ast.And):
            result: Any = True
            for v in node.values:
                result = _eval(v)
                if not result:
                    return result
            return result
        result = False
        for v in node.values:
            result = _eval(v)
            if result:
                return result
        return result
    if isinstance(node, ast.UnaryOp):
        v = _eval(node.operand)
        if isinstance(node.op, ast.Not):
            return not v
        if isinstance(node.op, ast.USub):
            return -v
        if isinstance(node.op, ast.UAdd):
            return +v
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN:
        return _BIN[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.Compare):
        left = _eval(node.left)
        for op, comp in zip(node.ops, node.comparators):
            right = _eval(comp)
            if type(op) not in _CMP or not _compare(type(op), left, right):
                return False
            left = right
        return True
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS and not node.keywords:
        return _FUNCS[node.func.id](*[_eval(a) for a in node.args])
    raise ValueError(f"unsupported expression element: {type(node).__name__}")


def evaluate(expression: str, context: dict) -> bool:
    """Evaluate e.g. ``{{steps.a.status_code}} == 200 and contains({{input.name}}, 'x')``."""
    source = TEMPLATE_RE.sub(lambda m: repr(lookup(context, m.group(1))), expression.strip() or "true")
    try:
        tree = ast.parse(source, mode="eval")
        return bool(_eval(tree.body))
    except (SyntaxError, ValueError, TypeError, ZeroDivisionError) as exc:
        raise ValueError(f"Cannot evaluate '{expression}': {exc}") from exc
