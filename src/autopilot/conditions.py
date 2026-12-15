"""Versioned pilot conditions. Email can change only fields in limits.yaml, clamped to
their ceilings. A field absent from limits.yaml cannot be changed by email at all."""
from __future__ import annotations

from . import logging_
from .config import load_limits, load_pilot
from .risk.gate import Conditions


def defaults() -> Conditions:
    p = load_pilot()
    return Conditions(
        max_position_pct=p.sizing.max_position_pct,
        target_position_pct=p.sizing.target_position_pct,
        max_entry_pct=p.sizing.max_entry_pct,
        cash_reserve_pct=p.sizing.cash_reserve_pct,
        min_confidence=p.risk.min_confidence,
        stop_loss_pct=p.exits.stop_loss_pct,
        max_open_positions=p.sizing.max_open_positions,
        max_new_entries_per_day=p.sizing.max_new_entries_per_day,
        friday_entries=p.exits.friday_entries,
    )


def clamp_value(field: str, value, limits: dict | None = None):
    """Return (clamped_value, note). note is '' if unchanged, 'unsupported' if the field
    cannot be email-changed, else a plain explanation of the clamp."""
    limits = limits or load_limits()
    spec = limits.get(field)
    if spec is None:
        return None, "unsupported"
    if spec.get("type") == "bool":
        return bool(value), ""
    if spec.get("type") == "list":
        return list(value), ""
    if "enum" in spec:
        return (value, "") if value in spec["enum"] else (None, "unsupported")
    lo, hi = spec["min"], spec["max"]
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None, "unsupported"
    clamped = min(max(v, lo), hi)
    if clamped != v:
        return clamped, f"Requested {value}, applied {clamped} (committee ceiling)."
    return clamped, ""


def apply_change(changes: list[dict], restrictions: list[str] | None = None) -> dict:
    """Clamp a parsed change and write a new versioned conditions row. Returns the row."""
    limits = load_limits()
    applied, notes, rejected = {}, [], []
    for ch in changes or []:
        field = ch.get("field")
        clamped, note = clamp_value(field, ch.get("value"), limits)
        if note == "unsupported":
            rejected.append(field)
            continue
        applied[field] = clamped
        if note:
            notes.append(note)
    version = len(logging_.read("conditions")) + 1
    row = {"version": version, "applied": applied, "notes": notes,
           "rejected": rejected, "restrictions": list(restrictions or [])}
    logging_.append("conditions", row)
    return row


def current() -> Conditions:
    """Latest effective conditions: defaults overlaid with every applied change in order."""
    c = defaults()
    for row in logging_.read("conditions"):
        for field, value in (row.get("applied") or {}).items():
            if hasattr(c, field):
                setattr(c, field, value)
    return c
