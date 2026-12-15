"""Assemble the gate context from real portfolio state. Pure and unit-tested, so the gate's
per-symbol cumulative cap, duplicate guard, concentration and drawdown breakers are actually
fed live data — not the neutral blanks that made green tests misleading."""
from __future__ import annotations

from .config import load_universe
from .risk.gate import Conditions, GateContext


def build_context(
    *,
    nav: float,
    cash: float,
    run_id: str,
    positions: list[dict],          # {symbol, value} — value = current market value
    recent_exits: list[str],        # symbols exited within 1 trading day
    nav_start: float,
    prior_nav: float | None,
    is_friday: bool,
    market_open: bool,
    halt: bool,
    conditions: Conditions,
    universe: dict | None = None,
) -> tuple[GateContext, dict[str, float]]:
    """Return (context, exposure_map). exposure_map[symbol] = current $ exposure, which the
    caller sets as ctx.existing_value per proposal and updates after each fill."""
    universe = universe or load_universe()
    exposure: dict[str, float] = {}
    theme_counts: dict[str, int] = {}
    recent: set[str] = set()
    for p in positions:
        sym = p["symbol"]
        exposure[sym] = exposure.get(sym, 0.0) + float(p["value"])
        sector = universe.get(sym, {}).get("sector", "")
        theme_counts[sector] = theme_counts.get(sector, 0) + 1
        recent.add(sym)
    recent.update(recent_exits)

    day_return = ((nav / prior_nav) - 1) * 100 if prior_nav else 0.0
    window_return = ((nav / nav_start) - 1) * 100 if nav_start else 0.0

    ctx = GateContext(
        paper=True, halt=halt, market_open=market_open, run_id=run_id,
        nav=nav, cash=cash, committed_cash=0.0,
        open_positions=len(positions), entries_today=0,
        theme_counts=theme_counts, recent_symbols=recent,
        is_friday=is_friday, day_return_pct=day_return, window_return_pct=window_return,
        conditions=conditions, universe=universe,
    )
    return ctx, exposure


def apply_fill(ctx: GateContext, exposure: dict[str, float], *, symbol: str, sector: str,
               value: float) -> None:
    """Fold an accepted entry back into the context so later proposals in the SAME run see it:
    cumulative exposure, duplicate protection, concentration, counts and committed cash."""
    exposure[symbol] = exposure.get(symbol, 0.0) + value
    ctx.committed_cash += value
    ctx.entries_today += 1
    ctx.open_positions += 1
    ctx.theme_counts[sector] = ctx.theme_counts.get(sector, 0) + 1
    ctx.recent_symbols.add(symbol)
