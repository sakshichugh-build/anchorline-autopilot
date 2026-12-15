# ASSESSMENT — contract line → evidence

For the grader: each contract rule mapped to the file and test that enforces it, plus where to
see it live (Alpaca order history / the dashboard) once keys are set.

| # | Contract rule | Enforced in | Proven by | Live evidence |
|---|---|---|---|---|
| 1 | Paper account only, runs itself | `clients.py` (`paper=True`, pinned account) | `test_paper_only.py` | Alpaca shows a paper account |
| 2 | Grow $100k within the rules | `risk/sizing.py`, `pilot.yaml` | `test_gate.py` | NAV panel, `/karthik` |
| 3 | Each position from ONE cited news event w/ working link | `risk/gate.py` (checks 9–11), `news/fetch.py` | `test_gate.py` (URL/quote cases) | trade rows carry reason + link, `/karthik` |
| 4 | Sell within 3 trading days; flat by Fri close | `exits.py` | `test_sell_by_friday.py` | forced-exit column, order history |
| 5 | ≤10% per stock, cash never negative, no margin/short | `risk/gate.py` (14–17), `sizing.py` | `test_gate.py` | largest-position tile, `/anand` |
| 6 | ≥20 trades, but no bad trades; quiet days ok | `pilot.yaml` pace, judge prompt | `test_gate.py` | pace panel; D-PACE in DESIGN |
| 7 | Written, checkable reason per trade | `risk/gate.py` (`as_row`), templates | `test_gate.py` | reason + quote columns |
| 8 | Chooses + trusts/learns from sources | `news/trust.py`, `sources.yaml` | trust Beta functions | source registry, `/karthik` |
| 9 | Karthik email changes conditions; others ignored | `email_.py`, `conditions.py` | `test_sender_auth.py`, `test_conditions_clamp.py` | conditions timeline + email log |
| 10 | Evening report to Karthik only, incl. quiet days | `report.py`, `email_.py` | `test_sender_auth.py` | report emails |
| 11 | Dashboard: 3 views, 14 family routes, 1 showcase | `dashboard.py`, `templates/` | rendered site (18 files) | `/karthik`, `/family/<id>`, `/anand` |
| 12 | Public repo + public dashboard, open signed out | GitHub Pages + `deploy.yml` | this repo + Pages URL | the two links |

### Hard-rule tests (one pass + one fail per gate check)
`tests/` — 80 tests, all green. Named tests listed in `CLAUDE.md`. Run `make test`.

### Grader simulation (at go-live)
Read Alpaca history against `data/orders.jsonl`; open every cited link signed out; send test
emails (spoof, injection, loosen, tighten, pause, ambiguous) from the real sender — each is logged
and its effect appears on the next job. See `evals/` for the email-parse and propose cases.
