"""Hard rule 14: whole shares, and cancel an open stop before an exit sell."""
import pytest

from autopilot import orders
from autopilot.risk.gate import make_exit_approval


class FakeOrder:
    def __init__(self, oid, symbol, otype):
        self.id, self.symbol, self.order_type = oid, symbol, otype


class FakeClient:
    def __init__(self, open_orders, drop_on_cancel=True):
        self._open = list(open_orders)
        self.calls = []
        self.drop_on_cancel = drop_on_cancel

    def get_orders(self):
        return list(self._open)

    def cancel_order_by_id(self, oid):
        self.calls.append(("cancel", oid))
        if self.drop_on_cancel:
            self._open = [o for o in self._open if o.id != oid]

    def submit_order(self, req):
        self.calls.append(("submit", getattr(req, "symbol", None)))
        return FakeOrder("new1", getattr(req, "symbol", None), "market")


def test_exit_cancels_stop_before_selling():
    client = FakeClient([FakeOrder("s1", "AAPL", "stop")])
    appr = make_exit_approval(symbol="AAPL", qty=10, reason="3-day", url="https://x",
                              run_id="2026-12-18-exit")
    orders.submit_exit(client, appr)
    kinds = [c[0] for c in client.calls]
    assert kinds == ["cancel", "submit"]          # cancel strictly before the sell


def test_exit_raises_if_stop_not_confirmed_cancelled():
    client = FakeClient([FakeOrder("s1", "AAPL", "stop")], drop_on_cancel=False)
    appr = make_exit_approval(symbol="AAPL", qty=10, reason="3-day", url="https://x",
                              run_id="rid")
    with pytest.raises(RuntimeError):
        orders.submit_exit(client, appr)


def test_exit_without_stop_just_sells():
    client = FakeClient([FakeOrder("o1", "MSFT", "limit")])  # not a stop, different symbol
    appr = make_exit_approval(symbol="AAPL", qty=5, reason="friday", url="https://x",
                              run_id="rid")
    orders.submit_exit(client, appr)
    assert [c[0] for c in client.calls] == ["submit"]


def test_qty_is_whole_shares():
    appr = make_exit_approval(symbol="AAPL", qty=7, reason="x", url="https://x", run_id="rid")
    assert isinstance(appr.qty, int) and appr.qty == 7


def test_entry_rejects_non_approval():
    with pytest.raises(TypeError):
        orders.submit_entry(FakeClient([]), {"symbol": "AAPL"})
