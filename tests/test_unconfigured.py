"""Pre-go-live, a job whose secrets are unset is 'unconfigured', not a failure.

Why this exists: the scheduled crons fire before the owner adds Alpaca/Gmail secrets. If a
missing secret exited non-zero, every slot would email a CI failure, and once live a REAL
broker error would be indistinguishable from "not set up yet". So: secrets absent -> exit 0
quietly; secrets present but broken -> degraded -> exit 1 loudly (covered by test_gate etc.).
"""
import autopilot.pipeline as pipeline
from autopilot import cli

ALPACA = ("ALPACA_API_KEY", "ALPACA_API_SECRET", "ALPACA_ACCOUNT_NUMBER")
EMAIL = ("BOT_EMAIL", "BOT_EMAIL_APP_PASSWORD", "REPORT_TO", "ALLOWED_SENDER")


def _clear(monkeypatch, keys):
    for k in keys:
        monkeypatch.delenv(k, raising=False)


def test_broker_job_unconfigured_not_degraded(monkeypatch):
    _clear(monkeypatch, ALPACA)
    res = pipeline.run("exit")
    assert res.get("unconfigured") is True
    assert "degraded" not in res
    assert "ALPACA_API_KEY" in res["missing"]


def test_report_job_unconfigured_when_email_unset(monkeypatch):
    _clear(monkeypatch, EMAIL)
    res = pipeline.run("report")
    assert res.get("unconfigured") is True
    assert "degraded" not in res


def test_cli_exits_zero_when_unconfigured(monkeypatch):
    _clear(monkeypatch, ALPACA)
    assert cli.main(["exit"]) == 0


def test_an_unconfigured_run_is_not_recorded(monkeypatch):
    """So the slot still runs once secrets are added, instead of being skipped as already-ran."""
    _clear(monkeypatch, ALPACA)
    from autopilot import state
    res = pipeline.run("exit")
    assert not state.already_ran(res["run_id"])
