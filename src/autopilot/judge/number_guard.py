"""Every number in LLM-written text must trace to that day's data, else fall back to a
template. Pure."""
from __future__ import annotations

import re

_NUM = re.compile(r"-?\$?\d[\d,]*\.?\d*%?")


def extract_numbers(text: str) -> list[float]:
    out = []
    for tok in _NUM.findall(text or ""):
        clean = tok.replace("$", "").replace(",", "").replace("%", "")
        try:
            out.append(float(clean))
        except ValueError:
            pass
    return out


def guard(text: str, allowed: list[float], rel_tol: float = 0.01) -> tuple[bool, list[float]]:
    """Return (ok, offending). A number is allowed if it is within rel_tol of some allowed
    value (abs tol 0.01 for near-zero)."""
    allowed = list(allowed)
    offending = []
    for n in extract_numbers(text):
        ok = any(abs(n - a) <= max(abs(a) * rel_tol, 0.01) for a in allowed)
        if not ok:
            offending.append(n)
    return (not offending), offending
