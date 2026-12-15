"""Symbols come from metadata or exchange-prefixed text, never a bare headline token."""
from autopilot.config import load_universe
from autopilot.news.universe import resolve_symbols

UNI = load_universe()


def test_exchange_prefixed_ticker_resolved():
    assert resolve_symbols("Apple (NASDAQ: AAPL) beat estimates", [], UNI) == ["AAPL"]


def test_dollar_prefixed_ticker_resolved():
    assert resolve_symbols("$NVDA jumps on guidance", [], UNI) == ["NVDA"]


def test_bare_token_not_resolved():
    # No exchange/$ prefix -> not matched (guards headlines and index lists).
    assert resolve_symbols("AAPL added to an index list of names", [], UNI) == []


def test_metadata_symbol_used_when_in_universe():
    assert resolve_symbols("some text", ["TSLA"], UNI) == ["TSLA"]


def test_symbol_outside_universe_ignored():
    assert resolve_symbols("(NASDAQ: ZZZZ) soared", ["ZZZZ"], UNI) == []
