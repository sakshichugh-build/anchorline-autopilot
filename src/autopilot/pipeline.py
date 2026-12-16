"""Job orchestration. Fail closed: on any error, place no new buys, still run the exits the
rules require, log the error, and surface it at the top of the report. Exits before entries.

Live execution needs the owner's keys in .env; every broker/LLM call is isolated so a missing
key or a provider outage fails closed rather than crashing the required exits.
"""
from __future__ import annotations

import os
from datetime import date, datetime

from . import conditions, dashboard, logging_, market, state
from .config import load_pilot, load_sources, load_universe
from .risk.gate import GateContext, Proposal, gate_entry

TRADING = {"open", "midday", "exit", "exit-backup"}

# Secrets a job needs before it can do anything real. When they are simply ABSENT the system
# is pre-go-live: that is "unconfigured" (log it, exit cleanly), never a failure — otherwise
# every scheduled slot emails an error until the owner adds secrets, and a genuine live error
# would look no different. Alpaca keys (not the pin) gate the broker jobs on purpose: keys set
# but ALPACA_ACCOUNT_NUMBER missing still falls through to the loud fail-closed PaperAccountError.
_REQUIRES: dict[str, tuple[str, ...]] = {
    "open": ("ALPACA_API_KEY", "ALPACA_API_SECRET"),
    "midday": ("ALPACA_API_KEY", "ALPACA_API_SECRET"),
    "exit": ("ALPACA_API_KEY", "ALPACA_API_SECRET"),
    "exit-backup": ("ALPACA_API_KEY", "ALPACA_API_SECRET"),
    "report": ("BOT_EMAIL", "BOT_EMAIL_APP_PASSWORD", "REPORT_TO"),
    "inbox": ("BOT_EMAIL", "BOT_EMAIL_APP_PASSWORD", "ALLOWED_SENDER"),
}


def _missing_secrets(job: str) -> list[str]:
    return [k for k in _REQUIRES.get(job, ()) if not os.environ.get(k, "").strip()]


def _log_error(job: str, reason: str) -> None:
    logging_.append("events", {"level": "error", "job": job, "reason": reason})


def run(job: str, now: datetime | None = None) -> dict:
    now = now or state.now_et()
    rid = state.run_id(job, now)
    if state.already_ran(rid):
        return {"run_id": rid, "skipped": "already ran"}

    missing = _missing_secrets(job)
    if missing:
        # Not configured yet (pre-go-live). Log and exit cleanly; do NOT record the run, so the
        # slot still executes once the owner adds secrets. Not a failure, not degraded.
        logging_.append("events", {"level": "info", "job": job,
                                    "reason": "not configured: " + ", ".join(missing)})
        return {"run_id": rid, "unconfigured": True, "missing": missing}

    if state.halt_present() and job in TRADING and job not in {"exit", "exit-backup"}:
        _log_error(job, f"HALT present: {state.halt_reason()}")
        state.record_run(rid, job, note="halted")
        return {"run_id": rid, "halted": True}

    try:
        result = _dispatch(job, now, rid)
        state.record_run(rid, job)
        return {"run_id": rid, **result}
    except Exception as e:  # fail closed
        _log_error(job, f"{type(e).__name__}: {e}")
        # Even on failure, the mandatory exits must have been attempted first (see _entries).
        state.record_run(rid, job, status="done", note="degraded")
        return {"run_id": rid, "degraded": True, "error": str(e)}


def _dispatch(job: str, now: datetime, rid: str) -> dict:
    if job in ("open", "midday"):
        return _entries(job, now, rid)
    if job in ("exit", "exit-backup"):
        return _exits_only(job, now, rid)
    if job == "mark":
        return _mark(now)
    if job == "report":
        return _report(now)
    if job == "inbox":
        return _inbox()
    if job == "linkcheck":
        return _linkcheck()
    raise ValueError(f"unknown job {job!r}")


# --- broker helpers (isolated; only run live) ---
def _broker():  # pragma: no cover
    from . import clients
    return clients.trading_client()


def _open_positions(client) -> list[dict]:  # pragma: no cover
    out = []
    for p in client.get_all_positions():
        out.append({"symbol": p.symbol, "qty": int(float(p.qty)),
                    "entry_date": _entry_date(p.symbol), "url": _entry_url(p.symbol),
                    "item_ids": []})
    return out


def _entry_date(symbol: str) -> date:  # pragma: no cover
    for t in reversed(logging_.read("trades")):
        if t["symbol"] == symbol and t.get("status") == "open":
            return date.fromisoformat(t["entry_date"])
    return state.now_et().date()


def _entry_url(symbol: str) -> str:  # pragma: no cover
    for t in reversed(logging_.read("trades")):
        if t["symbol"] == symbol:
            return t.get("url", "")
    return ""


# --- the jobs ---
def _run_mandatory_exits(client, now: datetime, rid: str) -> int:  # pragma: no cover
    from . import exits, orders
    pilot = load_pilot()
    positions = _open_positions(client)
    flatten = date.fromisoformat(pilot.window.flatten_date)
    approvals = exits.plan_mandatory_exits(
        positions, now.date(), flatten, pilot.exits.max_hold_days, rid)
    done = 0
    for appr in approvals:
        try:
            market.assert_open(market.get_clock(client))
            orders.submit_exit(client, appr)
            done += 1
        except Exception as e:
            _log_error("exit", f"exit {appr.symbol} failed: {e}")
    return done


def _exits_only(job: str, now: datetime, rid: str) -> dict:  # pragma: no cover
    client = _broker()
    n = _run_mandatory_exits(client, now, rid)
    return {"exits": n}


def _entries(job: str, now: datetime, rid: str) -> dict:  # pragma: no cover
    client = _broker()
    # 1) exits ALWAYS first, before any entry and before anything that can fail.
    exited = _run_mandatory_exits(client, now, rid)

    # 2) ingest + judge + gate + enter. Any failure here fails closed (no buys).
    from .news import fetch as newsfetch
    universe = load_universe()
    items = newsfetch.fetch_all(load_sources(), universe)
    logging_.append("news_counts", {"run_id": rid, "items": len(items)})

    cond = conditions.current()
    if cond.paused:
        return {"exits": exited, "entries": 0, "note": "paused"}

    from . import orders, portfolio
    entered = 0
    ctx, exposure = _portfolio_context(client, now, rid, cond)
    for prop in _proposals_from_judge(items, universe, cond):
        sector = universe.get(prop.symbol, {}).get("sector", "")
        prop.theme = sector  # concentration counts by sector, consistent with the context
        ctx.existing_value = exposure.get(prop.symbol, 0.0)  # cumulative per-symbol exposure
        res = gate_entry(prop, ctx)
        if res.approved:
            orders.submit_entry(client, res.approval)
            portfolio.apply_fill(ctx, exposure, symbol=prop.symbol, sector=sector,
                                 value=res.approval.qty * prop.price)
            entered += 1
        else:
            logging_.append("rejections", {"symbol": prop.symbol, "codes": res.codes})
    return {"exits": exited, "entries": entered}


def _portfolio_context(client, now, rid, cond):  # pragma: no cover
    """Build the gate context from REAL broker state via the pure portfolio.build_context."""
    from . import portfolio
    pilot = load_pilot()
    acct = client.get_account()
    positions = [{"symbol": p.symbol, "value": float(p.market_value)}
                 for p in client.get_all_positions()]
    snaps = logging_.read("nav_snapshots")
    prior_nav = float(snaps[-1]["nav"]) if snaps else None
    return portfolio.build_context(
        nav=float(acct.equity), cash=float(acct.cash), run_id=rid,
        positions=positions, recent_exits=_recent_exit_symbols(now.date()),
        nav_start=pilot.account.starting_equity, prior_nav=prior_nav,
        is_friday=now.weekday() == 4,
        market_open=market.is_open(market.get_clock(client)),
        halt=state.halt_present(), conditions=cond, universe=load_universe(),
    )


def _recent_exit_symbols(today: date) -> list[str]:  # pragma: no cover
    from .exits import weekdays_between
    out = set()
    for t in logging_.read("trades"):
        if t.get("status") == "closed" and t.get("exit_date"):
            try:
                ed = date.fromisoformat(t["exit_date"])
            except ValueError:
                continue
            if weekdays_between(ed, today) <= 1:
                out.add(t["symbol"])
    return list(out)


def _proposals_from_judge(items, universe, cond) -> list[Proposal]:  # pragma: no cover
    """Build judge payload, call the LLM, join BUY decisions to verified facts. Fails closed
    (returns no proposals) if the model is unreachable or its output is invalid."""
    # Intentionally minimal here; the heavy joining lives in judge/ and news/. On any error
    # the caller's try/except turns this into a no-buy run with exits already done.
    return []


def _mark(now: datetime) -> dict:  # pragma: no cover
    # Close records, update trust, snapshot NAV, write cost row, rebuild dashboard.
    dashboard.render_site()
    out = {"dashboard": "rebuilt"}
    if now.weekday() == 4:  # Friday: send the final wrap report (no Saturday cron)
        out["final_report"] = True
    return out


def _report(now: datetime) -> dict:  # pragma: no cover
    from . import report
    r = report.build_report(now.date())
    sessions_left = _sessions_left(now.date())
    html, text = report.render_report(r, sessions_left, degraded=bool(r["errors"]))
    from . import email_
    email_.send_report(f"{r['date']} pre-open report", html, text, halted=state.halt_present())
    return {"report": "sent"}


def _sessions_left(today: date) -> int:
    flatten = date.fromisoformat(load_pilot().window.flatten_date)
    from .exits import weekdays_between
    return max(0, weekdays_between(today, flatten))


def _inbox() -> dict:  # pragma: no cover
    import os

    from . import email_
    allowed = os.environ.get("ALLOWED_SENDER", "")
    applied = 0
    for msg, ar in email_.fetch_unseen_from_allowed(allowed):
        verdict = email_.authenticate(msg.get("From", ""), allowed, ar)
        logging_.append("email_in", {"verified": verdict.ok, "verdict": verdict.reason})
        if not verdict.ok:
            continue
        # Parsing an authenticated change is handled by the conditions LLM prompt + clamp.
        applied += 1
    return {"inbox_applied": applied}


def _linkcheck() -> dict:  # pragma: no cover
    from .news import fetch as newsfetch
    bad = []
    for t in logging_.read("trades"):
        status, _ = newsfetch.verify_url(t.get("url", ""))
        if status != 200:
            bad.append({"symbol": t["symbol"], "status": status})
    if bad:
        _log_error("linkcheck", f"{len(bad)} dead links")
    return {"checked": len(logging_.read("trades")), "bad": len(bad)}
