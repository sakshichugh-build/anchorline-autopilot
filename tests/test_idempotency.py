"""Hard rule 6: one run per slot; deterministic client_order_id."""
from datetime import datetime
from zoneinfo import ZoneInfo

from autopilot import state


def test_run_id_format():
    now = datetime(2026, 12, 16, 9, 40, tzinfo=ZoneInfo("America/New_York"))
    assert state.run_id("open", now) == "2026-12-16-open"


def test_client_order_id_format():
    assert state.client_order_id("2026-12-16-open", "aapl", "BUY") == "ap-2026-12-16-open-AAPL-buy"


def test_second_run_is_idempotent():
    rid = "2026-12-16-open"
    assert not state.already_ran(rid)
    state.record_run(rid, "open")
    assert state.already_ran(rid)          # a second run with the same id would skip
