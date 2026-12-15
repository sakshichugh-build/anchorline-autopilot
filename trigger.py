"""Single source of truth for all cron expressions.

Cloudflare numbers weekdays from Sunday=1, so "1-5" means Sun-Thu. We use MON-FRI
everywhere (GitHub Actions accepts it; Cloudflare accepts the named form too) so the
same strings are safe on both platforms. tests/test_trigger.py asserts these.

Times are UTC. December is EST (UTC-5): 13:30 UTC = 19:00 IST = 08:30 ET.
"""

# job -> cron expression (UTC, weekdays only)
CRONS: dict[str, str] = {
    "report":      "30 13 * * MON-FRI",   # 19:00 IST, before the US open
    "open":        "40 14 * * MON-FRI",   # 09:40 ET — exits, then entries
    "midday":      "0 17 * * MON-FRI",    # 12:00 ET
    "exit":        "30 20 * * MON-FRI",   # 15:30 ET — mandatory exits
    "exit-backup": "45 20 * * MON-FRI",   # 15:45 ET — catches anything the 15:30 missed
    "mark":        "30 21 * * MON-FRI",   # 16:30 ET — close records, snapshot, rebuild
    "linkcheck":   "30 12 * * MON-FRI",   # verify dashboard/repo/news links
    # inbox runs hourly, plus a 13:15 run so a same-day change is in force for the report
    "inbox-hourly": "0 * * * *",
    "inbox-pre-report": "15 13 * * MON-FRI",
}

# Jobs that may place/cancel orders (must honour the market-open check).
TRADING_JOBS = frozenset({"open", "midday", "exit", "exit-backup"})

if __name__ == "__main__":
    for job, expr in CRONS.items():
        print(f"{job:18} {expr}")
