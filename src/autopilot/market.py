"""Market-window checks. Pure core + thin Alpaca fetch."""
from __future__ import annotations


class MarketClosedError(RuntimeError):
    pass


def is_open(clock) -> bool:
    return bool(getattr(clock, "is_open", False))


def assert_open(clock) -> None:
    if not is_open(clock):
        raise MarketClosedError("market is closed — placing no orders")


def get_clock(trading_client):
    return trading_client.get_clock()
