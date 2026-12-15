"""Hard rule 7: everything sold by the Fri 18 Dec close, with a backup slot."""
from datetime import date

from autopilot.exits import plan_mandatory_exits, weekdays_between

FLATTEN = date(2026, 12, 18)  # Friday
MAX_HOLD = 3


def pos(sym, entry):
    return {"symbol": sym, "qty": 10, "entry_date": entry, "url": "https://x", "item_ids": ["i1"]}


def test_weekdays_between_counts_trading_days():
    assert weekdays_between(date(2026, 12, 16), date(2026, 12, 16)) == 0  # entry day = 0
    assert weekdays_between(date(2026, 12, 16), date(2026, 12, 17)) == 1
    assert weekdays_between(date(2026, 12, 16), date(2026, 12, 18)) == 2


def test_friday_flattens_everything():
    positions = [pos("AAPL", date(2026, 12, 16)), pos("MSFT", date(2026, 12, 17)),
                 pos("NVDA", date(2026, 12, 18))]
    exits = plan_mandatory_exits(positions, FLATTEN, FLATTEN, MAX_HOLD, "2026-12-18-exit")
    assert {e.symbol for e in exits} == {"AAPL", "MSFT", "NVDA"}
    assert all(e.side == "sell" and e.qty == 10 and e.url for e in exits)


def test_three_day_limit_before_friday():
    # Entered Mon 14 Dec; by Thu 17 it has been held 3 trading days -> must exit.
    positions = [pos("AAPL", date(2026, 12, 14))]
    exits = plan_mandatory_exits(positions, date(2026, 12, 17), FLATTEN, MAX_HOLD, "rid")
    assert exits and "hold limit" in exits[0].reason


def test_each_entry_day_sold_by_friday():
    for entry in [date(2026, 12, 14), date(2026, 12, 15), date(2026, 12, 16),
                  date(2026, 12, 17), date(2026, 12, 18)]:
        exits = plan_mandatory_exits([pos("AAPL", entry)], FLATTEN, FLATTEN, MAX_HOLD, "rid")
        assert len(exits) == 1


def test_backup_slot_catches_misses():
    positions = [pos("AAPL", date(2026, 12, 16)), pos("MSFT", date(2026, 12, 16))]
    # Main run sells AAPL; MSFT "missed". Backup run sees only MSFT still open.
    remaining = [p for p in positions if p["symbol"] != "AAPL"]
    backup = plan_mandatory_exits(remaining, FLATTEN, FLATTEN, MAX_HOLD, "2026-12-18-exit-backup")
    assert [e.symbol for e in backup] == ["MSFT"]
