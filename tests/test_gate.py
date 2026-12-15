"""Hard rules 2, 3, 5, 9 and every risk-gate check: one pass + one fail per check."""
import pytest

from autopilot.config import load_universe
from autopilot.risk.gate import (
    Conditions,
    GateContext,
    Proposal,
    RiskApproval,
    assert_approval,
    gate_entry,
)


def ctx(**kw):
    base = dict(universe=load_universe())
    base.update(kw)
    return GateContext(**base)


def test_valid_buy_is_approved():
    res = gate_entry(Proposal(), ctx())
    assert res.approved
    assert isinstance(res.approval, RiskApproval)
    assert res.approval.qty > 0
    assert res.approval.url and res.approval.reason        # rule 9: reason + URL
    assert res.approval.client_order_id.startswith("ap-")


# (mutation on proposal, mutation on context, expected first reason code)
CASES = [
    (dict(), dict(paper=False), "NOT_PAPER"),
    (dict(), dict(halt=True), "HALT"),
    (dict(), dict(market_open=False), "MARKET_CLOSED"),
    (dict(), dict(run_id_used=True), "RUN_ID_USED"),
    (dict(symbol="ZZZZ"), dict(), "NOT_IN_UNIVERSE"),
    (dict(side="sell"), dict(), "NOT_BUY"),
    (dict(is_etf=True), dict(), "NOT_COMMON_STOCK"),
    (dict(tradable=False), dict(), "NOT_TRADABLE"),
    (dict(halted=True), dict(), "HALTED"),
    (dict(price=3.0), dict(), "PRICE_TOO_LOW"),
    (dict(avg_volume=100), dict(), "VOLUME_TOO_LOW"),
    (dict(spread_pct=2.0), dict(), "SPREAD_TOO_WIDE"),
    (dict(event_in_run=False), dict(), "NO_EVENT"),
    (dict(url_verified=False), dict(), "URL_UNVERIFIED"),
    (dict(content_match=False), dict(), "CONTENT_MISMATCH"),
    (dict(quote_found=False), dict(), "QUOTE_MISSING"),
    (dict(age_hours=48.0), dict(), "NEWS_TOO_OLD"),
    (dict(move_since_pub_pct=10.0), dict(), "CHASING"),
    (dict(), dict(conditions=Conditions(paused=True)), "PAUSED"),
    (dict(), dict(conditions=Conditions(symbol_blocklist=["AAPL"])), "SYMBOL_BLOCKED"),
    (dict(), dict(conditions=Conditions(sector_blocklist=["Technology"])), "SECTOR_BLOCKED"),
    (dict(confidence=0.3), dict(), "LOW_CONFIDENCE"),
    (dict(), dict(is_friday=True), "FRIDAY_ENTRIES_OFF"),
    (dict(), dict(open_positions=12), "MAX_OPEN_POSITIONS"),
    (dict(), dict(entries_today=8), "MAX_ENTRIES_TODAY"),
    (dict(), dict(recent_symbols={"AAPL"}), "DUPLICATE_RECENT"),
    (dict(), dict(theme_counts={"earnings": 2}), "THEME_CONCENTRATION"),
    (dict(), dict(window_return_pct=-6.0), "WINDOW_DRAWDOWN"),
    (dict(), dict(day_return_pct=-4.0), "DAY_DRAWDOWN"),
    (dict(), dict(existing_value=10000.0), "PER_SYMBOL_CAP"),
    (dict(), dict(cash=100000.0, committed_cash=95000.0), "CASH_RESERVE"),
]


@pytest.mark.parametrize("pmut,cmut,code", CASES, ids=[c[2] for c in CASES])
def test_each_check_rejects(pmut, cmut, code):
    res = gate_entry(Proposal(**pmut), ctx(**cmut))
    assert not res.approved
    assert code in res.codes, f"expected {code}, got {res.codes}"


def test_friday_pass_when_allowed():
    c = Conditions(friday_entries="allow")
    res = gate_entry(Proposal(), ctx(is_friday=True, conditions=c))
    assert res.approved


def test_order_rejects_non_approval():
    with pytest.raises(TypeError):
        assert_approval({"symbol": "AAPL", "qty": 10})
    with pytest.raises(TypeError):
        assert_approval(None)
