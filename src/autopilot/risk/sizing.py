"""Pure position sizing. Whole shares only, capped so drift can't breach the hard ceiling."""
from __future__ import annotations

import math


def size_position(
    *,
    nav: float,
    price: float,
    existing_value: float,
    cash: float,
    committed_cash: float,
    target_pct: float,
    max_entry_pct: float,
    max_position_pct: float,
    cash_reserve_pct: float,
) -> tuple[int, float, list[str]]:
    """Return (qty, value, reject_codes). qty is whole shares, 0 if it can't fit."""
    codes: list[str] = []
    if price <= 0:
        return 0, 0.0, ["BAD_PRICE"]

    target_value = nav * target_pct / 100.0
    max_entry_value = nav * max_entry_pct / 100.0
    room_to_cap = nav * max_position_pct / 100.0 - existing_value
    value = min(target_value, max_entry_value, room_to_cap)
    if value <= 0:
        return 0, 0.0, ["PER_SYMBOL_CAP"]

    reserve = nav * cash_reserve_pct / 100.0
    available = cash - committed_cash - reserve
    if available <= 0:
        return 0, 0.0, ["CASH_RESERVE"]
    value = min(value, available)

    qty = math.floor(value / price)
    if qty <= 0:
        return 0, 0.0, ["CASH_RESERVE"]
    return qty, qty * price, codes
