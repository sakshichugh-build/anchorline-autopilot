"""The pre-open report. Built ONLY from data/*.jsonl, so it sends even if the broker is
down. Every number comes from code; an LLM summary is number-guarded or dropped."""
from __future__ import annotations

from datetime import date

from . import logging_
from .config import load_pilot
from .judge.number_guard import guard


def _fmt_money(x: float) -> str:
    return f"${x:,.2f}"


def _fmt_pct(x: float) -> str:
    return f"{x:+.2f}%"


def build_report(today: date | None = None) -> dict:
    """Assemble the report payload from logs."""
    pilot = load_pilot()
    snaps = logging_.read("nav_snapshots")
    trades = logging_.read("trades")
    rejections = logging_.read("rejections")
    costs = logging_.read("costs")
    conditions = logging_.read("conditions")
    emails = logging_.read("email_out")
    source_trust = logging_.read("source_trust")
    errors = [e for e in logging_.read("events") if e.get("level") == "error"]

    latest = snaps[-1] if snaps else {}
    nav = latest.get("nav", pilot.account.starting_equity)
    spy = latest.get("spy_pct", 0.0)
    total_return = (nav / pilot.account.starting_equity - 1) * 100
    completed = [t for t in trades if t.get("status") == "closed"]

    return {
        "date": str(today or date.today()),
        "errors": errors,
        "nav": nav,
        "day_change_pct": latest.get("day_change_pct", 0.0),
        "total_return_pct": total_return,
        "vs_spy_pct": total_return - spy,
        "completed": len(completed),
        "target_trades": pilot.pace.target_trades,
        "trades": trades,
        "rejections": rejections[-10:],
        "conditions": conditions[-1] if conditions else None,
        "source_trust": source_trust,
        "cost_today": costs[-1] if costs else {"total": 0.0, "running_total": 0.0},
        "unverified_emails": [e for e in emails if e.get("verified") is False],
    }


def render_report(r: dict, sessions_left: int = 0, degraded: bool = False) -> tuple[str, str]:
    """Return (html, text). Short and phone-readable."""
    need = max(0, r["target_trades"] - r["completed"])
    per_session = (need / sessions_left) if sessions_left else need
    head = f"[Anchorline Pilot] {r['date']} pre-open report"

    lines = [head, ""]
    if degraded or r["errors"]:
        lines.append("DEGRADED — errors at top:")
        for e in r["errors"][:5]:
            lines.append(f"  ! {e.get('reason', e)}")
        lines.append("")
    lines += [
        f"NAV {_fmt_money(r['nav'])}  day {_fmt_pct(r['day_change_pct'])}  "
        f"total {_fmt_pct(r['total_return_pct'])}  vs SPY {_fmt_pct(r['vs_spy_pct'])}",
        f"Completed trades: {r['completed']}/{r['target_trades']}  "
        f"sessions left: {sessions_left}  need/session: {per_session:.1f}",
        "",
    ]
    if r["conditions"] and r["conditions"].get("applied"):
        lines.append(f"Conditions in force: {r['conditions']['applied']}")
        for n in r["conditions"].get("notes", []):
            lines.append(f"  clamp: {n}")
    if r["unverified_emails"]:
        for e in r["unverified_emails"]:
            lines.append(f"Unverified email ignored: from {e.get('from','?')}")
    c = r["cost_today"]
    lines.append(f"Cost yesterday: {_fmt_money(c.get('total',0))}  "
                 f"running {_fmt_money(c.get('running_total',0))}")

    text = "\n".join(lines)
    # Guard: all figures the template emits come straight from r, so they pass by construction.
    html = "<pre style='font:13px ui-monospace,monospace'>" + _escape(text) + "</pre>"
    return html, text


def _escape(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def summary_is_safe(summary: str, allowed_numbers: list[float]) -> bool:
    ok, _ = guard(summary, allowed_numbers)
    return ok
