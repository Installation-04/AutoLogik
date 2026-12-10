"""Minimal 5-field cron parser/matcher (minute hour day-of-month month day-of-week)."""
from datetime import datetime

_RANGES = [(0, 59), (0, 23), (1, 31), (1, 12), (0, 7)]


def _parse_field(field: str, lo: int, hi: int) -> set[int]:
    out: set[int] = set()
    for part in field.split(","):
        step = 1
        if "/" in part:
            part, step_s = part.split("/", 1)
            step = int(step_s)
            if step < 1:
                raise ValueError("step must be >= 1")
        if part in ("*", ""):
            start, end = lo, hi
        elif "-" in part:
            a, b = part.split("-", 1)
            start, end = int(a), int(b)
        else:
            start = int(part)
            end = hi if step > 1 else start
        if start < lo or end > hi or start > end:
            raise ValueError(f"value out of range {lo}-{hi}: {part!r}")
        out.update(range(start, end + 1, step))
    return out


class Cron:
    def __init__(self, expr: str):
        fields = expr.split()
        if len(fields) != 5:
            raise ValueError("cron expression must have 5 fields")
        sets = [_parse_field(f, lo, hi) for f, (lo, hi) in zip(fields, _RANGES)]
        self.minutes, self.hours, self.dom, self.months, dow = sets
        self.dow = {d % 7 for d in dow}  # 7 == Sunday == 0
        self._dom_star = fields[2] == "*"
        self._dow_star = fields[4] == "*"

    def matches(self, dt: datetime) -> bool:
        if dt.minute not in self.minutes or dt.hour not in self.hours or dt.month not in self.months:
            return False
        dom_ok = dt.day in self.dom
        dow_ok = (dt.isoweekday() % 7) in self.dow
        if self._dom_star or self._dow_star:
            return dom_ok and dow_ok
        return dom_ok or dow_ok  # standard cron: either may match when both restricted


def validate(expr: str) -> None:
    Cron(expr)
