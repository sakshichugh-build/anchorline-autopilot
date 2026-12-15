from __future__ import annotations

import hashlib
from dataclasses import dataclass, field


def content_hash(title: str, url: str, text: str) -> str:
    return hashlib.sha256(f"{title}\n{url}\n{text}".encode()).hexdigest()[:16]


@dataclass
class NewsItem:
    id: str
    source: str
    url: str
    title: str
    published_at: str
    fetched_at: str
    http_status: int
    content_hash: str
    excerpt: str
    raw_text: str
    symbols: list[str] = field(default_factory=list)
    primary: bool = False

    def to_dict(self) -> dict:
        return self.__dict__.copy()
