# REVIEW — honest read

Filled with live figures after the window. Template below.

## What this proves, and what it doesn't
Three sessions (Wed–Fri) and roughly 20 trades prove **process**, not skill. The sample is far too
small for any claim about edge: a good or bad return over three days is mostly noise. What it does
show is that the system runs itself, obeys its hard rules, cites a real primary source for every
trade, sells on time, reports honestly, and fails closed. Judge that, not the P&L.

## Results (filled at go-live)
- Return vs SPY over the window: _tbd_
- Max drawdown: _tbd_
- Completed trades: _tbd_ / 20 (ceiling depends on the D-PACE choice)
- Win rate: _tbd_

## Every trade
_Generated from `data/trades.jsonl`: symbol · event · primary link · reason · P&L · days held._

## Source trust movement
_From `data/source_trust.jsonl`: starting prior → final weight per source, with sample counts._

## What I'd change with more time
- Real EDGAR full-text + CIK map for tighter symbol resolution (today: metadata + prefixed tickers).
- Resolve Google/Yahoo redirects to publisher URLs in-pipeline with a cache.
- A second independent-source requirement wired into confidence, not just trust weight.
