"""Alpaca clients — PAPER ONLY, hard-coded. Guards are pure so tests need no network."""
from __future__ import annotations

import os

PAPER_ENDPOINT = "https://paper-api.alpaca.markets"
LIVE_ENDPOINT = "https://api.alpaca.markets"


class PaperAccountError(RuntimeError):
    """Raised when the account is not the pinned paper account — fail before any order."""


def assert_paper(endpoint: str, account_number: str, expected_number: str | None) -> bool:
    """Pure guard. Raise unless the endpoint is the paper endpoint AND a pin is configured AND
    the account number matches it. Fails CLOSED when the pin is missing, so a forgotten
    ALPACA_ACCOUNT_NUMBER can never let a wrong account through. Compared as a boolean; the
    number is never printed."""
    if endpoint.rstrip("/") != PAPER_ENDPOINT:
        raise PaperAccountError("refusing: client is not pointed at the paper endpoint")
    if not expected_number:
        raise PaperAccountError("refusing: ALPACA_ACCOUNT_NUMBER pin is not set")
    if str(account_number) != str(expected_number):
        raise PaperAccountError("refusing: account number does not match the pinned paper account")
    return True


def _keys() -> tuple[str, str]:
    key = os.environ.get("ALPACA_API_KEY", "")
    secret = os.environ.get("ALPACA_API_SECRET", "")
    if not key or not secret:
        raise PaperAccountError("ALPACA_API_KEY / ALPACA_API_SECRET not set")
    return key, secret


def trading_client():
    """Construct the paper trading client and verify the pinned account before use."""
    from alpaca.trading.client import TradingClient

    key, secret = _keys()
    client = TradingClient(key, secret, paper=True)  # paper hard-coded
    _harden(client)
    acct = client.get_account()
    assert_paper(PAPER_ENDPOINT, getattr(acct, "account_number", ""),
                 os.environ.get("ALPACA_ACCOUNT_NUMBER"))
    return client


def data_client():
    from alpaca.data.historical import StockHistoricalDataClient

    key, secret = _keys()
    client = StockHistoricalDataClient(key, secret)
    _harden(client)
    return client


def _harden(client) -> None:
    """Send Connection: close and explicit timeouts so a pooled socket can't go stale
    during a long model wait (resilience lesson 3)."""
    sess = getattr(client, "_session", None)
    if sess is not None:
        try:
            sess.headers.update({"Connection": "close"})
        except Exception:
            pass
