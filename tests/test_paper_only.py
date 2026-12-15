"""Hard rule 1: paper-only, pinned account."""
import pathlib

import pytest

from autopilot.clients import (
    LIVE_ENDPOINT,
    PAPER_ENDPOINT,
    PaperAccountError,
    assert_paper,
)

SRC = pathlib.Path(__file__).resolve().parents[1] / "src"


def test_assert_paper_ok():
    assert assert_paper(PAPER_ENDPOINT, "PA123", "PA123") is True


def test_live_endpoint_refuses():
    with pytest.raises(PaperAccountError):
        assert_paper(LIVE_ENDPOINT, "PA123", "PA123")


def test_account_number_mismatch_refuses():
    with pytest.raises(PaperAccountError):
        assert_paper(PAPER_ENDPOINT, "WRONG", "PA123")


def test_unset_pin_fails_closed():
    # A forgotten ALPACA_ACCOUNT_NUMBER must NOT silently let any account through.
    with pytest.raises(PaperAccountError):
        assert_paper(PAPER_ENDPOINT, "PA123", None)
    with pytest.raises(PaperAccountError):
        assert_paper(PAPER_ENDPOINT, "PA123", "")


def test_no_paper_false_anywhere_in_src():
    for py in SRC.rglob("*.py"):
        assert "paper=False" not in py.read_text(), f"paper=False found in {py}"


def test_paper_true_is_hardcoded():
    text = (SRC / "autopilot" / "clients.py").read_text()
    assert "paper=True" in text
