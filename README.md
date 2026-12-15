# Anchorline Autopilot

Autonomous, news-driven US-equity pilot that trades an **Alpaca paper account**
($100,000 of fake money) by itself on every US trading day in the 14–18 Dec 2026 window.
It judges public news with an LLM, sizes and gates every trade in deterministic code, reports
to the investment head each evening, and shows everything on a public dashboard.

> **Not investment advice.** A learning exercise on a paper account. No real money is ever
> at risk — `TradingClient(paper=True)` is hard-coded and the account number is pinned.

## Links
- **Dashboard:** _set on first deploy_ → `https://<owner>.github.io/anchorline-autopilot/`
- **Repo:** this repository (public).

## How it works
```
public news + filings ──▶ LLM judge (BUY/SKIP/EXIT only) ──▶ deterministic risk gate ──▶ broker
                                   (no tools, no broker, no files)   (the only path to an order)
```
- The **LLM only judges news.** Code does all sizing, exits, ordering, scoring and every number.
- A trade exists only because of **one public news event**, cited with a primary URL that opens
  without a login and a verbatim supporting quote. No working link → it's a bug, not a trade.
- Every position is **sold within 3 trading days** and everything is flat by the Fri 18 Dec close.
- Hard limits: no position > 10% of NAV, 10% cash reserve, no margin, no shorting, whole shares.
- Email from the investment head (DKIM/DMARC-verified) can **tighten** conditions within ceilings.
- Fail closed: on any error, no new buys, required exits still run, the error tops the report.

See [`CLAUDE.md`](CLAUDE.md) for the hard-rules table and [`docs/DESIGN.md`](docs/DESIGN.md) for decisions.

## Run locally
```bash
uv venv --python 3.12 .venv && uv pip install --python .venv -e ".[dev]"
.venv/bin/python -m pytest          # 80 tests, all green
.venv/bin/python scripts/seed_demo.py
.venv/bin/python -m autopilot build-site
.venv/bin/python -m autopilot status   # dry run: prints conditions + halt state
```

## Going live (owner only)
1. Copy `.env.example` → `.env` and fill the keys (never committed).
2. Add the same values as **GitHub Actions secrets** (Settings → Secrets → Actions).
3. The `autopilot` workflow runs the schedule; `deploy-pages` rebuilds the dashboard on every push.
4. To stop everything: create a file `data/HALT` (only the owner deletes it).

## Layout
`src/autopilot/{news,judge,risk}/` · `trigger.py` · `config/` · `prompts/` · `templates/` ·
`tests/` · `evals/` · `docs/` · `.github/workflows/` · `worker/` (optional Cloudflare trigger).
