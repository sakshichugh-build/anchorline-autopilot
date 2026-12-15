"""Hard rule 13: crons use MON-FRI, never the Sunday=1 numeric form."""
import trigger


def test_weekday_jobs_use_named_days_not_1_5():
    for job in ("report", "open", "midday", "exit", "exit-backup", "mark", "linkcheck",
                "inbox-pre-report"):
        expr = trigger.CRONS[job]
        assert "MON-FRI" in expr, f"{job}: {expr}"
        assert "1-5" not in expr, f"{job} uses the ambiguous 1-5 form"


def test_known_times():
    assert trigger.CRONS["report"] == "30 13 * * MON-FRI"
    assert trigger.CRONS["exit"] == "30 20 * * MON-FRI"
    assert trigger.CRONS["inbox-hourly"] == "0 * * * *"


def test_trading_jobs_subset():
    assert trigger.TRADING_JOBS <= set(trigger.CRONS)
    assert "report" not in trigger.TRADING_JOBS
