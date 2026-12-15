"""Render the static dashboard (three views) to site/. Built only from data/*.jsonl.
No JavaScript required. Inline SVG for the NAV-vs-SPY chart."""
from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from . import logging_
from .config import ROOT, load_families, load_pilot, load_sources

TEMPLATES = ROOT / "templates"
SITE = ROOT / "site"


def _env() -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES)),
        autoescape=select_autoescape(["html"]),
    )
    env.filters["money"] = lambda x: f"${float(x):,.0f}" if abs(float(x)) >= 100 else f"${float(x):,.2f}"
    env.filters["money2"] = lambda x: f"${float(x):,.2f}"
    env.filters["pct"] = lambda x: f"{float(x):+.2f}%"
    env.filters["pct0"] = lambda x: f"{float(x):.1f}%"
    env.filters["signclass"] = lambda x: "pos" if float(x) > 0 else ("neg" if float(x) < 0 else "flat")
    return env


def _meta() -> dict:
    p = logging_.DATA_DIR / "meta.json"
    if p.exists():
        return json.loads(p.read_text())
    return {"mode": "live", "as_of": datetime.now(timezone.utc).isoformat()}


def _stale(as_of_iso: str) -> bool:
    try:
        as_of = datetime.fromisoformat(as_of_iso)
    except ValueError:
        return True
    return (datetime.now(timezone.utc) - as_of).total_seconds() > 26 * 3600


def nav_chart_svg(snaps: list[dict], w: int = 720, h: int = 240) -> str:
    """Two normalised lines (portfolio vs SPY) rebased to 100 at the start."""
    if len(snaps) < 2:
        return '<div class="chart-empty">Awaiting the first full session.</div>'
    start_nav = snaps[0]["nav"]
    nav_series = [s["nav"] / start_nav * 100 for s in snaps]
    spy_series = [100 + s.get("spy_pct", 0.0) for s in snaps]
    lo = min(min(nav_series), min(spy_series)) - 1
    hi = max(max(nav_series), max(spy_series)) + 1
    pad = 32

    def pts(series):
        n = len(series)
        out = []
        for i, v in enumerate(series):
            x = pad + (w - 2 * pad) * i / (n - 1)
            y = h - pad - (h - 2 * pad) * (v - lo) / (hi - lo)
            out.append(f"{x:.1f},{y:.1f}")
        return " ".join(out)

    base_y = h - pad - (h - 2 * pad) * (100 - lo) / (hi - lo)
    labels = ""
    for i, s in enumerate(snaps):
        x = pad + (w - 2 * pad) * i / (len(snaps) - 1)
        labels += (f'<text x="{x:.0f}" y="{h-10}" class="axis" text-anchor="middle">'
                   f'{s["date"][5:]}</text>')
    return f'''<svg viewBox="0 0 {w} {h}" class="navchart" role="img"
      aria-label="Portfolio value versus SPY, rebased to 100">
  <line x1="{pad}" y1="{base_y:.1f}" x2="{w-pad}" y2="{base_y:.1f}" class="grid"/>
  <polyline points="{pts(spy_series)}" class="line-spy"/>
  <polyline points="{pts(nav_series)}" class="line-nav"/>
  <text x="{pad}" y="{pad-12}" class="axis">rebased to 100</text>
  {labels}
</svg>'''


def _data() -> dict:
    pilot = load_pilot()
    start = pilot.account.starting_equity
    snaps = logging_.read("nav_snapshots")
    trades = logging_.read("trades")
    rejections = logging_.read("rejections")
    costs = logging_.read("costs")
    conditions = logging_.read("conditions")
    emails = logging_.read("email_log")
    jobs = logging_.read("job_health")
    trust = logging_.read("source_trust")

    latest = snaps[-1] if snaps else {"nav": start, "spy_pct": 0.0, "day_change_pct": 0.0,
                                      "cash": start, "positions": []}
    nav = latest["nav"]
    total_return = (nav / start - 1) * 100
    closed = [t for t in trades if t.get("status") == "closed"]
    wins = [t for t in closed if t.get("pnl", 0) > 0]
    win_rate = (len(wins) / len(closed) * 100) if closed else 0.0
    open_positions = [t for t in trades if t.get("status") == "open"]
    largest = max((p.get("pct_of_nav", 0) for p in open_positions), default=0.0)
    meta = _meta()

    return {
        "pilot": pilot, "start": start, "nav": nav,
        "total_return": total_return, "vs_spy": total_return - latest.get("spy_pct", 0.0),
        "day_change": latest.get("day_change_pct", 0.0), "cash": latest.get("cash", 0.0),
        "snaps": snaps, "trades": trades, "closed": closed, "open_positions": open_positions,
        "win_rate": win_rate, "completed": len(closed), "target": pilot.pace.target_trades,
        "largest_pct": largest, "rejections": rejections, "costs": costs,
        "running_cost": costs[-1]["running_total"] if costs else 0.0,
        "conditions": conditions, "emails": emails, "jobs": jobs, "trust": trust,
        "sources": load_sources(), "families": load_families(),
        "chart": nav_chart_svg(snaps), "meta": meta, "stale": _stale(meta.get("as_of", "")),
        "as_of": meta.get("as_of", ""), "mode": meta.get("mode", "live"),
    }


def render_site(out: Path = SITE) -> list[str]:
    env = _env()
    d = _data()
    out.mkdir(parents=True, exist_ok=True)
    (out / "assets").mkdir(exist_ok=True)
    shutil.copy(TEMPLATES / "style.css", out / "assets" / "style.css")
    written = []

    def write(path: str, tpl: str, **extra):
        html = env.get_template(tpl).render(**d, **extra)
        fp = out / path
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(html)
        written.append(str(fp))

    write("index.html", "index.html")
    write("karthik/index.html", "karthik.html", base="..")
    write("anand/index.html", "anand.html", base="..")
    # One route per family; all 14 work, Iyer (f01) is the showcase.
    for fam in d["families"]:
        value = d["nav"] * fam["units"] / 100
        pnl = (d["nav"] - d["start"]) * fam["units"] / 100
        write(f"family/{fam['id']}/index.html", "family.html", base="../..",
              fam=fam, fam_value=value, fam_pnl=pnl,
              fam_pnl_pct=(pnl / (d["start"] * fam["units"] / 100) * 100) if fam["units"] else 0)
    write("family/index.html", "family_index.html", base="..")
    return written
