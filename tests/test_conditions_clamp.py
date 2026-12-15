"""Email conditions: clamp to committee ceilings; unsupported fields rejected."""
from autopilot import conditions


def test_loosening_clamped_to_ceiling():
    val, note = conditions.clamp_value("max_position_pct", 25)
    assert val == 10.0 and "ceiling" in note.lower()


def test_hold_days_never_above_three():
    val, note = conditions.clamp_value("max_hold_days", 5)
    assert val == 3


def test_tightening_applies_fully():
    val, note = conditions.clamp_value("max_position_pct", 6)
    assert val == 6.0 and note == ""


def test_cash_reserve_cannot_loosen_below_floor():
    val, _ = conditions.clamp_value("cash_reserve_pct", 2)
    assert val == 10.0


def test_bool_and_list_fields():
    assert conditions.clamp_value("paused", True) == (True, "")
    assert conditions.clamp_value("symbol_blocklist", ["TSLA"]) == (["TSLA"], "")


def test_unsupported_field_rejected():
    val, note = conditions.clamp_value("report_time", "20:00")
    assert val is None and note == "unsupported"


def test_friday_entries_only_none():
    assert conditions.clamp_value("friday_entries", "none") == ("none", "")
    assert conditions.clamp_value("friday_entries", "allow") == (None, "unsupported")


def test_apply_change_is_versioned_and_current_reflects_it():
    conditions.apply_change([{"field": "max_position_pct", "value": 25}])
    c = conditions.current()
    assert c.max_position_pct == 10.0
    conditions.apply_change([{"field": "paused", "value": True}])
    assert conditions.current().paused is True
