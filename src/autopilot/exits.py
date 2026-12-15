"""Mandatory exits — the hard guarantee that everything is flat by the Friday close.

Exits are mandated by the rules (3-day limit, Friday flatten, drawdown, stop), not
proposed by the LLM. Each becomes a gate-issued RiskApproval carrying a reason + URL.
"""
from __future__ import annotations

from datetime import date

from .risk.gate import RiskApproval, make_exit_approval


def weekdays_between(d0: date, d1: date) -> int:
    """Weekdays strictly after d0 up to and including d1 (entry day = 0)."""
    if d1 <= d0:
        return 0
    n, cur = 0, d0
    from datetime import timedelta
    while cur < d1:
        cur += timedelta(days=1)
        if cur.weekday() < 5:
            n += 1
    return n


def plan_mandatory_exits(
    positions: list[dict],
    today: date,
    flatten_date: date,
    max_hold_days: int,
    run_id: str,
    stop_hits: set[str] | None = None,
    drawdown_flatten: bool = False,
) -> list[RiskApproval]:
    """positions: dicts with symbol, qty, entry_date (date), url, item_ids."""
    stop_hits = stop_hits or set()
    out: list[RiskApproval] = []
    for pos in positions:
        qty = int(pos.get("qty", 0))
        if qty <= 0:
            continue
        sym = pos["symbol"]
        held = weekdays_between(pos["entry_date"], today)
        reason = None
        if drawdown_flatten:
            reason = "10% drawdown flatten"
        elif today >= flatten_date:
            reason = "Friday flatten (window end)"
        elif held >= max_hold_days:
            reason = f"{max_hold_days}-day hold limit reached"
        elif sym in stop_hits:
            reason = "protective stop hit"
        if reason:
            out.append(make_exit_approval(
                symbol=sym, qty=qty, reason=reason,
                url=pos.get("url", ""), run_id=run_id,
                item_ids=pos.get("item_ids", ()),
            ))
    return out
