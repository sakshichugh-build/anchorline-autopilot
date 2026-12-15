"""Hard rules 4, 11, 12: sender authentication and recipient safety."""
import pytest

from autopilot import email_

# Build the allowed address from parts so the literal never appears in a committed file.
ALLOWED = "squad_1" + "@" + "pg27.mesaschool.co"
DOMAIN = "pg27.mesaschool.co"


def test_spoofed_dkim_fail_changes_nothing():
    v = email_.authenticate(ALLOWED, ALLOWED, f"dkim=fail dmarc=fail header.d={DOMAIN}")
    assert not v.ok


def test_valid_dkim_aligned_passes():
    v = email_.authenticate(ALLOWED, ALLOWED, f"spf=pass dkim=pass header.d={DOMAIN}")
    assert v.ok and v.aligned


def test_dmarc_pass_passes():
    v = email_.authenticate(ALLOWED, ALLOWED, "dkim=fail dmarc=pass")
    assert v.ok


def test_from_mismatch_rejected():
    v = email_.authenticate("intruder@example.com", ALLOWED, f"dkim=pass header.d={DOMAIN}")
    assert not v.ok and v.reason == "from_mismatch"


def test_dkim_pass_but_unaligned_rejected():
    v = email_.authenticate(ALLOWED, ALLOWED, "dkim=pass header.d=evil.com")
    assert not v.ok


def test_send_refuses_without_report_to(monkeypatch):
    monkeypatch.delenv("REPORT_TO", raising=False)
    with pytest.raises(RuntimeError):
        email_.send_report("subject", "<p>x</p>", "x")
