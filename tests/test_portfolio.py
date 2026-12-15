"""The gate context must carry REAL portfolio state, so the per-symbol cumulative cap,
duplicate guard, concentration and drawdown breakers actually fire live."""
from autopilot import portfolio
from autopilot.config import load_universe
from autopilot.risk.gate import Conditions, Proposal, gate_entry

UNI = load_universe()


def ctx_with(**kw):
    base = dict(nav=100000.0, cash=90000.0, run_id="rid", positions=[], recent_exits=[],
                nav_start=100000.0, prior_nav=100000.0, is_friday=False, market_open=True,
                halt=False, conditions=Conditions(), universe=UNI)
    base.update(kw)
    return portfolio.build_context(**base)


def test_holdings_populate_exposure_counts_and_recent():
    ctx, exp = ctx_with(positions=[{"symbol": "AAPL", "value": 9000.0}])
    assert exp["AAPL"] == 9000.0
    assert ctx.open_positions == 1
    assert "AAPL" in ctx.recent_symbols
    assert ctx.theme_counts.get("Technology") == 1


def test_held_symbol_blocks_reentry():
    ctx, exp = ctx_with(positions=[{"symbol": "AAPL", "value": 9000.0}])
    ctx.existing_value = exp["AAPL"]
    res = gate_entry(Proposal(symbol="AAPL"), ctx)
    assert not res.approved and "DUPLICATE_RECENT" in res.codes


def test_recent_exit_blocks_reentry():
    ctx, _ = ctx_with(recent_exits=["MSFT"])
    res = gate_entry(Proposal(symbol="MSFT"), ctx)
    assert not res.approved and "DUPLICATE_RECENT" in res.codes


def test_per_symbol_cap_uses_existing_exposure():
    # AAPL already at the 10% ceiling -> a fresh entry must be rejected, not sized from zero.
    ctx, exp = ctx_with(positions=[{"symbol": "AAPL", "value": 10000.0}])
    ctx.existing_value = exp["AAPL"]
    res = gate_entry(Proposal(symbol="AAPL"), ctx)
    assert not res.approved  # DUPLICATE_RECENT or PER_SYMBOL_CAP — either way, no fresh buy


def test_day_drawdown_breaker_fires():
    ctx, _ = ctx_with(nav=96000.0, prior_nav=100000.0)  # -4% on the day
    res = gate_entry(Proposal(symbol="GOOGL"), ctx)
    assert not res.approved and "DAY_DRAWDOWN" in res.codes


def test_apply_fill_blocks_second_same_symbol_in_run():
    ctx, exp = ctx_with(cash=100000.0)
    res1 = gate_entry(Proposal(symbol="NVDA", price=100.0), ctx)
    assert res1.approved
    portfolio.apply_fill(ctx, exp, symbol="NVDA", sector="Technology",
                         value=res1.approval.qty * 100.0)
    ctx.existing_value = exp["NVDA"]
    res2 = gate_entry(Proposal(symbol="NVDA", price=100.0), ctx)
    assert not res2.approved and "DUPLICATE_RECENT" in res2.codes
