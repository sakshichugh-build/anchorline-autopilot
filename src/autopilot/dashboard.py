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


def _nice_scale(mn: float, mx: float) -> tuple[float, float, list[float]]:
    """A round [lo, hi] with 3-5 even ticks, the top tick above mx, the anchor (100) kept in view."""
    import math
    mn, mx = min(mn, 100.0), max(mx, 100.0)
    if mx - mn < 1e-6:
        mx = mn + 1.0
    raw = (mx - mn) / 4
    mag = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1.0
    step = next((s * mag for s in (1, 2, 2.5, 5, 10) if s * mag >= raw), 10 * mag)
    lo = math.floor(mn / step) * step
    hi = math.ceil(mx / step) * step
    if hi <= mx + 1e-9:
        hi += step
    ticks, v = [], lo
    while v <= hi + 1e-9:
        ticks.append(round(v, 4))
        v += step
    return lo, hi, ticks


def nav_chart_svg(snaps: list[dict], start: float = 100000.0, w: int = 660, h: int = 158) -> str:
    """Portfolio vs SPY since the $100k start, rebased so 100 == the anchor (the starting capital).
    Ink line for the portfolio, a grey dashed SPY, round y-ticks, hover-readable snapshot points.
    Kept short on purpose: a two-point window is a thin series, not a full-height plot."""
    if len(snaps) < 2:
        return ('<div class="chart-empty">One session recorded so far. '
                'The portfolio-versus-SPY line begins at the second.</div>')
    nav_series = [s["nav"] / start * 100 for s in snaps]
    spy_series = [100 + s.get("spy_pct", 0.0) for s in snaps]
    lo, hi, ticks = _nice_scale(min(nav_series + spy_series), max(nav_series + spy_series))
    L, R, T, B = 44, 60, 18, 26
    n = len(snaps)

    def X(i: int) -> float:
        return L + (w - L - R) * i / (n - 1)

    def Y(v: float) -> float:
        return T + (h - T - B) * (hi - v) / (hi - lo)

    grid = "".join(f'<line x1="{L}" y1="{Y(t):.1f}" x2="{w-R}" y2="{Y(t):.1f}" class="grid"/>'
                   f'<text x="{L-8}" y="{Y(t)+4:.1f}" class="tick" text-anchor="end">{t:g}</text>'
                   for t in ticks)
    nav_poly = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(nav_series))
    spy_poly = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(spy_series))
    anchor_y = Y(100.0)
    xlabels = "".join(f'<text x="{X(i):.1f}" y="{h-10}" class="tick" text-anchor="middle">'
                      f'{s["date"][5:]}</text>' for i, s in enumerate(snaps))
    nav_pts = "".join(
        f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="4" class="pt" tabindex="0" role="button" '
        f'data-date="{s["date"]}" data-nav="${s["nav"]:,.0f}" '
        f'data-spy="{s.get("spy_pct", 0.0):+.2f}%" '
        f'aria-label="{s["date"]}: portfolio ${s["nav"]:,.0f}, SPY {s.get("spy_pct", 0.0):+.2f}%">'
        f'</circle>' for i, (s, v) in enumerate(zip(snaps, nav_series)))
    spy_pts = "".join(f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="2.5" class="pt-spy"/>'
                      for i, v in enumerate(spy_series))
    nav_end = (snaps[-1]["nav"] / start - 1) * 100
    spy_end = snaps[-1].get("spy_pct", 0.0)
    return f'''<svg viewBox="0 0 {w} {h}" class="navchart" role="img"
      aria-label="Portfolio value versus SPY since the $100,000 start, both as percent.">
  {grid}
  <line x1="{L}" y1="{anchor_y:.1f}" x2="{w-R}" y2="{anchor_y:.1f}" class="anchor"/>
  <text x="{L}" y="{anchor_y-6:.1f}" class="anchor-lab">anchor · $100,000 start</text>
  <polyline points="{spy_poly}" class="line-spy"/>
  <polyline points="{nav_poly}" class="line-nav"/>
  {spy_pts}{nav_pts}
  <text x="{w-R+8}" y="{Y(nav_series[-1])+4:.1f}" class="endlab nav">{nav_end:+.2f}%</text>
  <text x="{w-R+8}" y="{Y(spy_series[-1])+4:.1f}" class="endlab spy">{spy_end:+.2f}%</text>
  {xlabels}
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
    cash = latest.get("cash", 0.0)
    flatten_iso = getattr(pilot.window, "flatten_date", "")
    try:
        flatten_label = datetime.fromisoformat(flatten_iso).strftime("%a %d %b")
    except ValueError:
        flatten_label = flatten_iso

    return {
        "pilot": pilot, "start": start, "nav": nav,
        "total_return": total_return, "vs_spy": total_return - latest.get("spy_pct", 0.0),
        "day_change": latest.get("day_change_pct", 0.0), "cash": cash,
        "cash_pct": (cash / nav * 100) if nav else 0.0, "above_anchor": nav - start,
        "flatten_label": flatten_label, "window": getattr(pilot.window, "trading_days", ""),
        "snaps": snaps, "trades": trades, "closed": closed, "open_positions": open_positions,
        "win_rate": win_rate, "completed": len(closed), "target": pilot.pace.target_trades,
        "largest_pct": largest, "rejections": rejections, "costs": costs,
        "running_cost": costs[-1]["running_total"] if costs else 0.0,
        "conditions": conditions, "emails": emails, "jobs": jobs, "trust": trust,
        "sources": load_sources(), "families": load_families(),
        "chart": nav_chart_svg(snaps, start), "meta": meta, "stale": _stale(meta.get("as_of", "")),
        "as_of": meta.get("as_of", ""), "mode": meta.get("mode", "live"),
    }


def render_site(out: Path = SITE) -> list[str]:
    env = _env()
    d = _data()
    out.mkdir(parents=True, exist_ok=True)
    (out / "assets").mkdir(exist_ok=True)
    shutil.copy(TEMPLATES / "style.css", out / "assets" / "style.css")
    shutil.copy(TEMPLATES / "app.js", out / "assets" / "app.js")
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
