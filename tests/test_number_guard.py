"""Hard rule 8: a number guard on any LLM-written text."""
from autopilot.judge.number_guard import extract_numbers, guard


def test_extracts_money_percent_commas():
    nums = extract_numbers("NAV $101,234.00 is up 1.23% on 4 trades")
    assert 101234.0 in nums and 1.23 in nums and 4.0 in nums


def test_allows_matching_numbers():
    ok, bad = guard("NAV is 101234.00, up 1.23%", [101234.0, 1.23])
    assert ok and not bad


def test_rejects_unlisted_number():
    ok, bad = guard("NAV is 101234.00, up 9.99%", [101234.0, 1.23])
    assert not ok and 9.99 in bad
