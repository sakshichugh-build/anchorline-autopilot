# DESIGN — Anchorline Autopilot

## ⚠ Deadline conflict (flagged, not resolved here)
The client brief says **"Submission deadline: 13 December 2026 — EoD"**. The build prompt's
situation text targets **live trading from the Wed 16 Dec open**. These disagree.
**Owner status: unconfirmed.** This is a decision only the owner can make (extension or late
submission). Either way the build treats submission as **urgent**: the first priority is a public
repo URL and a public dashboard URL that open signed out, even while the dashboard is thin. The
owner submits the two links, the bot's email address and the paper key pair by hand.

## K0 environment preflight (read-only, this machine)
| Check | Result |
|---|---|
| Node | v26.10.0 |
| Python | system 3.9.6 too old → **3.12.16 installed via uv** for local tests |
| Git | 2.50.1 |
| GitHub CLI | authenticated as `sakshichugh-build`, scopes `repo, workflow, read:org, gist` |
| Cloudflare Wrangler | **not logged in** → using GitHub Actions cron as the trigger (the spec's backup) |
| LLM / Alpaca / Gmail keys | not present → provided by the owner in `.env`; system is built and tested against the deterministic parts and fails closed without them |

**Trigger decision (D7):** Cloudflare needs an interactive `wrangler login`, so GitHub Actions
`schedule` is the primary trigger. `worker/` holds a ready Cloudflare Worker the owner can deploy
later; idempotent `run_id`s make a duplicate trigger a harmless no-op.

## Decisions
- **D1 — LLM judges only.** BUY/SKIP/EXIT + evidence; code does sizing, exits, ordering, scoring,
  the gate and every number. Rejected: letting the LLM size or place orders (unauditable, unsafe).
- **D2 — Gate-only orders.** `RiskApproval` is an opaque slotted object, not a dict, so a
  look-alike payload can't reach the broker. Order functions call `assert_approval` first.
- **D3 — Fail closed.** Any error → no buys, exits still run, error tops the report. `data/HALT`
  blocks all orders; a 10% drawdown sells all and creates it.
- **D4 — Paper pinned.** `paper=True` hard-coded; account number pinned and compared as a boolean,
  never printed; wrong key pair exits before any order call.
- **D5 — Email is data.** Conditions change only on exact-sender + DKIM-aligned/DMARC-pass, through
  a typed schema, clamped to `limits.yaml`. Tightening applies; loosening is clamped and stated.
- **D6 — Primary URLs only.** Google/Yahoo are discovery-only; resolve to publisher + verify 200.
- **D7 — GitHub Actions trigger** (see above).
- **D-PACE — friday_entries: none (default).** 3 sessions (Wed–Fri), ≤8 entries/day, no Friday
  entries ⇒ ceiling 16 completed trades, below the target of 20. **Owner decides:**
  - **A** allow Friday entries at the open run only, sold by the Fri 15:30 exit → ceiling 24;
  - **B** no Friday entries, accept a ceiling of 16;
  - **C** other.
  Until decided, `config/pilot.yaml` sets `friday_entries: none` and the gate rejects Friday buys.
  Pace **never** lowers the evidence bar — only the allowed coverage ladder may widen, logged.

## Pre-mortem — ten ways to score zero, each mitigated
| Risk | Mitigation | Status |
|---|---|---|
| Dead news link | primary-URL 200 + content-match in the gate; daily `linkcheck` job | ✅ coded + test |
| Wrong/live key pair | paper pinned, account-number boolean check, exit before any order | ✅ `test_paper_only` |
| Missed cron | idempotent duplicate trigger; backup exit slot at 15:45 | ✅ `test_idempotency`, `test_sell_by_friday` |
| Provider outage / 503 | 4 attempts (5/20/60s), 60s timeout, named fallback model, fail closed | ✅ `judge/llm.py` |
| All-SKIP model | documented fallback (newest verified item for the most material symbol, still gated); eval on real news before go-live | ⚠ owner runs eval at go-live |
| Secret leak | redaction + repo/site scan for keys and the sender address | ✅ `test_secrets_scan` |
| Stale dashboard | "as of" stamp + STALE banner > 26h; rebuilt from logs each job | ✅ coded |
| Bounced / wrong-recipient email | send only to `REPORT_TO`, refuse if unset | ✅ `test_sender_auth` |
| Window-rule breach | gate caps, 3-day limit, Friday flatten, drawdown breakers | ✅ `test_gate`, `test_sell_by_friday` |
| Mailbox confusion | read only UNSEEN mail FROM the allowed sender | ✅ `email_.fetch_unseen_from_allowed` |

## Open items needing the owner
- Resolve the deadline conflict; choose D-PACE A/B/C.
- Place keys in `.env` and in GitHub Actions secrets.
- Confirm whether the owner controls `squad_1@…` (for the real-sender inbox test) or needs an
  allowlisted second address on the same domain.
- Approve each outward-facing step: first real paper order, making the repo public, enabling Pages.
