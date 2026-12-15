"""Write clearly-labelled SAMPLE data to data/*.jsonl so the dashboard renders fully before
go-live. Live Alpaca paper trades overwrite these streams once the owner sets the keys.

Run: python scripts/seed_demo.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def edgar(ticker: str) -> str:
    return f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&ticker={ticker}&type=8-K"


def write(stream: str, rows: list[dict]) -> None:
    (DATA / f"{stream}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


def closed(sym, pct, reason, quote, source, trust, pnl, pnl_pct, event):
    return {"symbol": sym, "side": "buy", "qty": int(100000 * pct / 100 / 150) or 20,
            "pct_of_nav": pct, "reason": reason, "quote": quote, "url": edgar(sym),
            "source": source, "trust_weight": trust, "status": "closed",
            "pnl": pnl, "pnl_pct": pnl_pct, "days_held": 1,
            "entry_date": "2026-12-16", "exit_date": "2026-12-17", "event_type": event}


def openpos(sym, pct, reason, quote, source, trust, event):
    return {"symbol": sym, "side": "buy", "qty": int(100000 * pct / 100 / 150) or 20,
            "pct_of_nav": pct, "reason": reason, "quote": quote, "url": edgar(sym),
            "source": source, "trust_weight": trust, "status": "open", "pnl": None,
            "pnl_pct": None, "entry_date": "2026-12-17", "event_type": event,
            "forced_exit_date": "2026-12-18", "days_to_exit": 1}


def main() -> int:
    DATA.mkdir(parents=True, exist_ok=True)

    write("nav_snapshots", [
        {"date": "2026-12-16", "nav": 100620.0, "spy_pct": 0.25, "day_change_pct": 0.62, "cash": 64500.0},
        {"date": "2026-12-17", "nav": 101180.0, "spy_pct": 0.40, "day_change_pct": 0.56, "cash": 58900.0},
    ])

    trades = [
        closed("AAPL", 4.0, "FY-guidance raise in company 8-K; price flat since release.",
               "raised full-year revenue guidance above the prior range", "sec_edgar", 0.86, 182.0, 0.45, "guidance"),
        closed("MSFT", 4.0, "Multi-year cloud contract win announced on the wire.",
               "awarded a multi-year cloud agreement valued at $1.2 billion", "businesswire", 0.71, 240.0, 0.60, "contract"),
        closed("NVDA", 3.8, "8-K: new data-centre supply agreement, concrete positive effect.",
               "entered a supply agreement expanding data-centre capacity", "sec_edgar", 0.86, 300.0, 0.79, "filing"),
        closed("JPM", 4.0, "Board authorised a new buyback programme.",
               "authorized the repurchase of up to $30 billion of common stock", "sec_edgar", 0.86, 120.0, 0.30, "capital_return"),
        closed("LLY", 3.9, "Regulatory approval for a new indication.",
               "received regulatory approval for an expanded indication", "globenewswire", 0.66, 410.0, 1.05, "regulatory"),
        closed("COST", 4.0, "Earnings beat with guidance held.",
               "reported quarterly revenue above guidance", "sec_edgar", 0.86, 95.0, 0.24, "earnings"),
        closed("V", 3.7, "Named analyst upgrade corroborated by a filing.",
               "upgraded to overweight with a raised price target", "businesswire", 0.71, -60.0, -0.16, "analyst"),
        closed("AVGO", 4.0, "Insider cluster buying disclosed on Form 4.",
               "reported open-market purchases by three officers", "sec_edgar", 0.86, 210.0, 0.53, "insider"),
        closed("ORCL", 3.8, "Guidance raise in the company release.",
               "raised full-year guidance on cloud momentum", "prnewswire", 0.64, 140.0, 0.37, "guidance"),
        closed("UBER", 3.6, "Contract win; concrete, dated, primary source.",
               "signed a multi-year enterprise logistics agreement", "businesswire", 0.71, -40.0, -0.11, "contract"),
        closed("HD", 3.9, "Dividend increase authorised by the board.",
               "increased its quarterly dividend by 9%", "sec_edgar", 0.86, 75.0, 0.19, "capital_return"),
    ]
    trades += [
        openpos("AMD", 4.0, "8-K product launch with a named design win.",
                "announced a design win with a top-tier hyperscaler", "sec_edgar", 0.86, "filing"),
        openpos("CRM", 3.8, "Guidance raise in the company release, price not yet moved.",
                "raised full-year operating-margin guidance", "businesswire", 0.71, "guidance"),
        openpos("NFLX", 3.7, "Analyst upgrade with a second corroborating source.",
                "double-upgraded on subscriber re-acceleration", "globenewswire", 0.66, "analyst"),
        openpos("GOOGL", 4.0, "Regulatory clearance for an acquisition.",
                "received unconditional regulatory clearance", "sec_edgar", 0.86, "regulatory"),
        openpos("MRK", 3.6, "Phase-3 readout positive; primary press release.",
                "met its primary endpoint in a late-stage trial", "prnewswire", 0.64, "regulatory"),
    ]
    write("trades", trades)

    write("rejections", [
        {"symbol": "TSLA", "codes": ["CHASING"], "detail": "price already +8.1% since publication"},
        {"symbol": "META", "codes": ["LOW_CONFIDENCE"], "detail": "single low-trust source, 0.42"},
        {"symbol": "INTC", "codes": ["SPREAD_TOO_WIDE"], "detail": "IEX spread 1.9% > 1.5%"},
        {"symbol": "PFE", "codes": ["NEWS_TOO_OLD"], "detail": "published 31h ago, not a filing"},
        {"symbol": "XOM", "codes": ["THEME_CONCENTRATION"], "detail": "already 2 energy positions"},
        {"symbol": "AAPL", "codes": ["DUPLICATE_RECENT"], "detail": "exited within 1 trading day"},
    ])

    write("source_trust", [
        {"source": "sec_edgar", "type": "filing", "n": 11, "wins": 8, "losses": 3, "weight": 0.86},
        {"source": "businesswire", "type": "wire", "n": 7, "wins": 4, "losses": 3, "weight": 0.71},
        {"source": "globenewswire", "type": "wire", "n": 5, "wins": 3, "losses": 2, "weight": 0.66},
        {"source": "prnewswire", "type": "wire", "n": 4, "wins": 2, "losses": 2, "weight": 0.64},
        {"source": "google_news", "type": "discovery", "n": 6, "wins": 2, "losses": 4, "weight": 0.38},
        {"source": "yahoo_finance", "type": "discovery", "n": 2, "wins": 0, "losses": 2, "weight": 0.29},
    ])

    write("costs", [
        {"date": "2026-12-16", "llm_tokens_in": 142000, "llm_tokens_out": 9800, "total": 0.018, "running_total": 0.018},
        {"date": "2026-12-17", "llm_tokens_in": 138500, "llm_tokens_out": 9400, "total": 0.017, "running_total": 0.035},
    ])

    write("conditions", [
        {"version": 1, "applied": {"max_position_pct": 10.0},
         "notes": ["Requested 25, applied 10.0 (committee ceiling)."],
         "rejected": [], "restrictions": ["avoid airlines this week"], "by": "investment head"},
    ])

    write("email_log", [
        {"from": "investment head", "verified": True,
         "action": "Applied v1 — cap clamped to 10%; airline restriction recorded."},
        {"from": "spoof@example.com", "verified": False,
         "action": "Ignored — From not the allowed sender / DKIM fail."},
    ])

    write("job_health", [
        {"job": "report", "last_success": "2026-12-17 13:30", "status": "ok"},
        {"job": "open", "last_success": "2026-12-17 14:40", "status": "ok"},
        {"job": "midday", "last_success": "2026-12-17 17:00", "status": "ok"},
        {"job": "inbox", "last_success": "2026-12-17 17:00", "status": "ok"},
        {"job": "linkcheck", "last_success": "2026-12-17 12:30", "status": "ok"},
        {"job": "exit", "last_success": "2026-12-16 20:30", "status": "ok"},
        {"job": "mark", "last_success": "2026-12-16 21:30", "status": "ok"},
    ])

    (DATA / "meta.json").write_text(json.dumps(
        {"mode": "sample", "as_of": "2026-12-17T17:05:00+00:00"}))
    print("seed written to", DATA)
    return 0


if __name__ == "__main__":
    sys.exit(main())
