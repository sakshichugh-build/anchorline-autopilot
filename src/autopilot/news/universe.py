"""Resolve symbols from source metadata or exchange-prefixed text — never from a bare
headline token, which guards against wrong-company matches and index-list mentions."""
from __future__ import annotations

import re

# Match only explicit tickers: "(NASDAQ: AAPL)", "NYSE:JPM", "$NVDA". A bare "AAPL" in a
# sentence or an index list is NOT matched.
_PREFIXED = re.compile(r"(?:\b(?:NYSE|NASDAQ|NYSEARCA|AMEX)\s*:\s*|\$)([A-Z]{1,5})\b")


def resolve_symbols(text: str, meta_symbols, universe: dict) -> list[str]:
    found: list[str] = []
    for s in meta_symbols or []:
        s = str(s).strip().upper()
        if s in universe and s not in found:
            found.append(s)
    for m in _PREFIXED.finditer(text or ""):
        s = m.group(1).upper()
        if s in universe and s not in found:
            found.append(s)
    return found
