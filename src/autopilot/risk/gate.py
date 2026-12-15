"""The deterministic risk gate.

The ONLY object the order function accepts is a RiskApproval produced here. Checks run in
a fixed order; each rejection carries machine-readable reason codes. Pure — no I/O.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..config import load_pilot
from .sizing import size_position

GATE_VERSION = "gate-v1"


class RiskApproval:
    """Opaque, gate-only token. Orders accept nothing else. Not a plain dataclass so a
    look-alike dict cannot be passed off as one."""

    __slots__ = (
        "symbol", "side", "qty", "reason", "url", "event_type", "confidence",
        "source_trust", "item_ids", "quote", "client_order_id", "kind", "gate_version",
    )

    def __init__(self, *, symbol, side, qty, reason, url, event_type="", confidence=0.0,
                 source_trust=1.0, item_ids=(), quote="", client_order_id="",
                 kind="entry", gate_version=GATE_VERSION):
        self.symbol = symbol
        self.side = side
        self.qty = int(qty)
        self.reason = reason
        self.url = url
        self.event_type = event_type
        self.confidence = confidence
        self.source_trust = source_trust
        self.item_ids = tuple(item_ids)
        self.quote = quote
        self.client_order_id = client_order_id
        self.kind = kind
        self.gate_version = gate_version

    def as_row(self) -> dict:
        return {
            "symbol": self.symbol, "side": self.side, "qty": self.qty,
            "reason": self.reason, "url": self.url, "event_type": self.event_type,
            "confidence": self.confidence, "source_trust": self.source_trust,
            "item_ids": list(self.item_ids), "quote": self.quote,
            "client_order_id": self.client_order_id, "kind": self.kind,
        }


def assert_approval(obj) -> RiskApproval:
    if not isinstance(obj, RiskApproval):
        raise TypeError("order function accepts only a RiskApproval from the risk gate")
    return obj


@dataclass
class Conditions:
    max_position_pct: float = 10.0
    target_position_pct: float = 4.0
    max_entry_pct: float = 8.0
    cash_reserve_pct: float = 10.0
    min_confidence: float = 0.6
    stop_loss_pct: float = 4.0
    max_open_positions: int = 12
    max_new_entries_per_day: int = 8
    sector_blocklist: list[str] = field(default_factory=list)
    symbol_blocklist: list[str] = field(default_factory=list)
    symbol_watchlist: list[str] = field(default_factory=list)
    paused: bool = False
    friday_entries: str = "none"


@dataclass
class Proposal:
    """One LLM BUY decision joined to the verified facts code gathered about it."""
    symbol: str = "AAPL"
    side: str = "buy"
    asset_class: str = "us_equity"
    is_etf: bool = False
    is_option: bool = False
    tradable: bool = True
    halted: bool = False
    price: float = 150.0
    avg_volume: float = 50_000_000
    spread_pct: float = 0.1
    quote_present: bool = True        # a live quote existed (else fall back to last trade)
    event_in_run: bool = True
    url_verified: bool = True         # primary URL returned 200 this run
    content_match: bool = True        # page/excerpt contains symbol or company name
    quote_found: bool = True          # supporting quote found verbatim in stored text
    age_hours: float = 2.0
    is_filing: bool = False
    move_since_pub_pct: float = 1.0   # price move in the news direction since publication
    confidence: float = 0.9
    event_type: str = "earnings"
    url: str = "https://www.sec.gov/example-8k"
    item_ids: tuple = ("i1",)
    quote: str = "revenue above guidance and raised full-year guidance"
    sector: str = "Technology"
    theme: str = "earnings"


@dataclass
class GateContext:
    paper: bool = True
    halt: bool = False
    market_open: bool = True
    run_id: str = "2026-12-16-open"
    run_id_used: bool = False
    nav: float = 100_000.0
    cash: float = 100_000.0
    committed_cash: float = 0.0
    existing_value: float = 0.0        # current exposure to this symbol (positions + pending)
    open_positions: int = 0
    entries_today: int = 0
    theme_counts: dict = field(default_factory=dict)   # theme/sector -> count
    recent_symbols: set = field(default_factory=set)   # held or exited within 1 trading day
    is_friday: bool = False
    day_return_pct: float = 0.0        # vs prior close
    window_return_pct: float = 0.0     # vs $100k start
    conditions: Conditions = field(default_factory=Conditions)
    universe: dict = None


@dataclass
class GateResult:
    approved: bool
    approval: RiskApproval | None
    codes: list[str]
    detail: str = ""


def _reject(code: str, detail: str = "") -> GateResult:
    return GateResult(False, None, [code], detail)


def gate_entry(p: Proposal, ctx: GateContext) -> GateResult:
    pilot = load_pilot()
    r = pilot.risk
    c = ctx.conditions
    uni = ctx.universe if ctx.universe is not None else _load_universe()

    # 1 paper
    if not ctx.paper:
        return _reject("NOT_PAPER")
    # 2 halt
    if ctx.halt:
        return _reject("HALT")
    # 3 market open
    if not ctx.market_open:
        return _reject("MARKET_CLOSED")
    # 4 run_id unused
    if ctx.run_id_used:
        return _reject("RUN_ID_USED")
    # 5 symbol in universe
    if p.symbol not in uni:
        return _reject("NOT_IN_UNIVERSE")
    # 6 long-only common stock
    if p.side != "buy":
        return _reject("NOT_BUY")
    if p.asset_class != "us_equity" or p.is_etf or p.is_option:
        return _reject("NOT_COMMON_STOCK")
    # 7 tradable
    if not p.tradable:
        return _reject("NOT_TRADABLE")
    # 8 liquidity
    if p.halted:
        return _reject("HALTED")
    if p.price < r.min_price:
        return _reject("PRICE_TOO_LOW")
    if p.avg_volume < r.min_avg_volume:
        return _reject("VOLUME_TOO_LOW")
    if p.quote_present and p.spread_pct > r.max_spread_pct:
        return _reject("SPREAD_TOO_WIDE")  # missing quote does not reject on its own
    # 9 event exists this run
    if not p.event_in_run:
        return _reject("NO_EVENT")
    # 10 primary URL verified + content match
    if not p.url or not p.url_verified:
        return _reject("URL_UNVERIFIED")
    if not p.content_match:
        return _reject("CONTENT_MISMATCH")
    # 11 quote verbatim
    if not p.quote_found or not p.quote:
        return _reject("QUOTE_MISSING")
    # 12 news age (filings exempt)
    if not p.is_filing and p.age_hours > r.max_news_age_hours:
        return _reject("NEWS_TOO_OLD")
    # 13 chase
    if p.move_since_pub_pct > r.max_chase_pct:
        return _reject("CHASING")
    # 14 conditions
    if c.paused:
        return _reject("PAUSED")
    if p.symbol in set(c.symbol_blocklist):
        return _reject("SYMBOL_BLOCKED")
    if p.sector in set(c.sector_blocklist):
        return _reject("SECTOR_BLOCKED")
    if p.confidence < c.min_confidence:
        return _reject("LOW_CONFIDENCE")
    if ctx.is_friday and c.friday_entries == "none":
        return _reject("FRIDAY_ENTRIES_OFF")
    if ctx.open_positions >= c.max_open_positions:
        return _reject("MAX_OPEN_POSITIONS")
    if ctx.entries_today >= c.max_new_entries_per_day:
        return _reject("MAX_ENTRIES_TODAY")
    # 18 duplicate (checked before sizing; cheap)
    if p.symbol in ctx.recent_symbols:
        return _reject("DUPLICATE_RECENT")
    # 17 concentration
    if ctx.theme_counts.get(p.theme, 0) >= r.max_positions_per_theme:
        return _reject("THEME_CONCENTRATION")
    # 19 circuit breakers
    if ctx.window_return_pct <= -r.window_drawdown_halt_entries_pct:
        return _reject("WINDOW_DRAWDOWN")
    if ctx.day_return_pct <= -r.day_drawdown_halt_entries_pct:
        return _reject("DAY_DRAWDOWN")
    # 15 + 16 per-symbol cap + cash (sizing)
    qty, _value, codes = size_position(
        nav=ctx.nav, price=p.price, existing_value=ctx.existing_value,
        cash=ctx.cash, committed_cash=ctx.committed_cash,
        target_pct=c.target_position_pct, max_entry_pct=c.max_entry_pct,
        max_position_pct=c.max_position_pct, cash_reserve_pct=c.cash_reserve_pct,
    )
    if qty <= 0:
        return GateResult(False, None, codes or ["UNSIZED"])

    from ..state import client_order_id
    approval = RiskApproval(
        symbol=p.symbol, side="buy", qty=qty,
        reason=_reason(p), url=p.url, event_type=p.event_type,
        confidence=p.confidence, source_trust=1.0, item_ids=p.item_ids, quote=p.quote,
        client_order_id=client_order_id(ctx.run_id, p.symbol, "buy"), kind="entry",
    )
    return GateResult(True, approval, [])


def make_exit_approval(*, symbol: str, qty: int, reason: str, url: str, run_id: str,
                       event_type: str = "exit", item_ids=()) -> RiskApproval:
    """Exits are mandated by the rules, not proposed by the LLM, but still only reach the
    broker as a RiskApproval that carries a reason + URL (hard rule 9)."""
    from ..state import client_order_id
    return RiskApproval(
        symbol=symbol, side="sell", qty=int(qty), reason=reason, url=url,
        event_type=event_type, item_ids=item_ids,
        client_order_id=client_order_id(run_id, symbol, "sell"), kind="exit",
    )


def _reason(p: Proposal) -> str:
    return f"{p.event_type}: {p.quote[:120]}"


def _load_universe():
    from ..config import load_universe
    return load_universe()
