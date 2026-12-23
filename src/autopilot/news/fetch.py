"""Source adapters. Google/Yahoo are discovery-only: resolve to the publisher URL and
verify 200 from the runner, or do not cite. Network is isolated here."""
from __future__ import annotations

import os
from datetime import datetime, timezone

from .models import NewsItem, content_hash
from .universe import resolve_symbols


def _ua() -> str:
    # SEC requires a descriptive User-Agent, supplied by the owner via env.
    # An unset GitHub secret exports as "", so fall back on empty, not just missing:
    # an empty User-Agent makes SEC return 403 on every request.
    return os.environ.get("SEC_USER_AGENT", "").strip() or "Anchorline Pilot pilot@example.com"


def verify_url(url: str, timeout: float = 15.0):  # pragma: no cover
    """Return (status, text). Used to prove a primary URL is live and matches content."""
    import httpx
    headers = {"User-Agent": _ua(), "Connection": "close"}
    try:
        with httpx.Client(timeout=timeout, headers=headers, follow_redirects=True) as c:
            r = c.get(url)
            return r.status_code, r.text
    except Exception:
        return 0, ""


def content_matches(page_text: str, symbol: str, name: str) -> bool:
    t = (page_text or "").lower()
    return symbol.lower() in t or name.lower() in t


def fetch_rss(url: str):  # pragma: no cover
    import feedparser
    return feedparser.parse(url).entries


def fetch_source(src: dict, universe: dict) -> list[NewsItem]:  # pragma: no cover
    items: list[NewsItem] = []
    fetched_at = datetime.now(timezone.utc).isoformat()
    try:
        entries = fetch_rss(src["url"]) if src["fetch"] in ("rss", "atom") else []
    except Exception:
        entries = []
    for e in entries[:50]:
        title = getattr(e, "title", "")
        link = getattr(e, "link", "")
        summary = getattr(e, "summary", "")
        meta_syms = [t.get("term") for t in getattr(e, "tags", [])] if hasattr(e, "tags") else []
        syms = resolve_symbols(f"{title} {summary}", meta_syms, universe)
        if not syms and not src.get("primary"):
            continue
        text = f"{title}\n{summary}"
        items.append(NewsItem(
            id=content_hash(title, link, text),
            source=src["id"], url=link, title=title,
            published_at=getattr(e, "published", fetched_at), fetched_at=fetched_at,
            http_status=0, content_hash=content_hash(title, link, text),
            excerpt=summary[:400], raw_text=text, symbols=syms,
            primary=bool(src.get("primary")),
        ))
    return items


def fetch_all(sources: list[dict], universe: dict) -> list[NewsItem]:  # pragma: no cover
    seen: set[str] = set()
    out: list[NewsItem] = []
    for src in sources:
        for item in fetch_source(src, universe):
            if item.content_hash in seen:
                continue
            seen.add(item.content_hash)
            out.append(item)
    return out
