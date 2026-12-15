"""Order placement. The ONLY entry point to the broker, and it accepts only a RiskApproval.

Duck-typed on the client (get_orders / cancel_order_by_id / submit_order) so tests drive it
with a fake. Never retries a POST; on a timeout, look the order up by client_order_id.
"""
from __future__ import annotations

from . import logging_
from .risk.gate import RiskApproval, assert_approval

_STOP_TYPES = {"stop", "stop_limit", "trailing_stop"}


def _market_order(symbol: str, qty: int, side: str, coid: str):
    from alpaca.trading.enums import OrderSide, TimeInForce
    from alpaca.trading.requests import MarketOrderRequest
    return MarketOrderRequest(
        symbol=symbol, qty=qty,
        side=OrderSide.BUY if side == "buy" else OrderSide.SELL,
        time_in_force=TimeInForce.DAY, client_order_id=coid,
    )


def cancel_open_stops(client, symbol: str) -> list[str]:
    """Cancel every open stop order on this symbol and confirm it is gone. A stop reserves
    its shares, so this must happen before an exit sell (hard rule 14)."""
    open_orders = [o for o in _open_orders(client)
                   if _sym(o) == symbol and _otype(o) in _STOP_TYPES]
    cancelled = []
    for o in open_orders:
        client.cancel_order_by_id(_oid(o))
        cancelled.append(_oid(o))
    still = [o for o in _open_orders(client)
             if _sym(o) == symbol and _otype(o) in _STOP_TYPES and _oid(o) in cancelled]
    if still:
        raise RuntimeError(f"stop cancel not confirmed for {symbol}")
    if cancelled:
        logging_.append("orders", {"action": "cancel_stops", "symbol": symbol,
                                    "cancelled": cancelled})
    return cancelled


def submit_entry(client, approval: RiskApproval):
    assert_approval(approval)
    if approval.side != "buy":
        raise ValueError("submit_entry expects a buy approval")
    order = client.submit_order(_market_order(approval.symbol, approval.qty, "buy",
                                              approval.client_order_id))
    logging_.append("orders", {**approval.as_row(), "action": "entry_submitted",
                               "broker_id": _oid(order)})
    return order


def submit_exit(client, approval: RiskApproval):
    assert_approval(approval)
    if approval.side != "sell":
        raise ValueError("submit_exit expects a sell approval")
    cancel_open_stops(client, approval.symbol)  # rule 14: cancel stop before the sell
    order = client.submit_order(_market_order(approval.symbol, approval.qty, "sell",
                                              approval.client_order_id))
    logging_.append("orders", {**approval.as_row(), "action": "exit_submitted",
                               "broker_id": _oid(order)})
    return order


def place_protective_stop(client, symbol: str, qty: int, stop_price: float, coid: str):
    from alpaca.trading.enums import OrderSide, TimeInForce
    from alpaca.trading.requests import StopOrderRequest
    req = StopOrderRequest(symbol=symbol, qty=qty, side=OrderSide.SELL,
                           time_in_force=TimeInForce.DAY, stop_price=round(stop_price, 2),
                           client_order_id=coid)
    return client.submit_order(req)


# --- duck-typed accessors (alpaca objects or plain dicts/fakes) ---
def _open_orders(client):
    return list(client.get_orders() or [])


def _sym(o):
    return getattr(o, "symbol", None) or (o.get("symbol") if isinstance(o, dict) else None)


def _otype(o):
    t = getattr(o, "order_type", None) or getattr(o, "type", None)
    if t is None and isinstance(o, dict):
        t = o.get("order_type") or o.get("type")
    return str(getattr(t, "value", t)).lower() if t is not None else ""


def _oid(o):
    return getattr(o, "id", None) or (o.get("id") if isinstance(o, dict) else None)
