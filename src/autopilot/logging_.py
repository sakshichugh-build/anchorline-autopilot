"""Append-only JSONL logs with secret redaction. All state lives under data/."""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from .config import ROOT

DATA_DIR = ROOT / "data"

# Env vars whose VALUES must never appear in a committed log.
_SECRET_ENV = (
    "ALPACA_API_KEY", "ALPACA_API_SECRET", "ALPACA_ACCOUNT_NUMBER",
    "LLM_API_KEY", "BOT_EMAIL", "BOT_EMAIL_APP_PASSWORD",
    "ALLOWED_SENDER", "REPORT_TO", "SEC_USER_AGENT",
)

_KEY_PATTERNS = (
    re.compile(r"\b(?:sk|pk|ak|rk)-[A-Za-z0-9]{16,}\b", re.I),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{20,}\b"),
    re.compile(r"\bgh[opsu]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\b[A-Za-z0-9]{40,}\b"),  # long opaque tokens
)

# Any email address, env-independent. The logs and the PUBLIC dashboard are built from them,
# so no address (recipient, allowed sender, or one surfaced in an error) may ever be stored.
_EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")


def redact(text: str) -> str:
    out = text
    for key in _SECRET_ENV:
        val = os.environ.get(key)
        if val and len(val) >= 4:
            out = out.replace(val, "***")
    for pat in _KEY_PATTERNS:
        out = pat.sub("***", out)
    out = _EMAIL_PATTERN.sub("***", out)
    return out


def _path(stream: str) -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return DATA_DIR / f"{stream}.jsonl"


def append(stream: str, record: dict) -> dict:
    """Append one redacted record to data/<stream>.jsonl. Returns the stored record."""
    rec = dict(record)
    rec.setdefault("ts", datetime.now(timezone.utc).isoformat())
    line = redact(json.dumps(rec, default=str, ensure_ascii=False))
    with _path(stream).open("a", encoding="utf-8") as f:
        f.write(line + "\n")
    return json.loads(line)


def read(stream: str) -> list[dict]:
    p = _path(stream)
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out
