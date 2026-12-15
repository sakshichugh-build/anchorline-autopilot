"""Run identity, idempotency, and the HALT switch."""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from . import logging_
from .config import ROOT

ET = ZoneInfo("America/New_York")
HALT_FILE = ROOT / "data" / "HALT"


def now_et() -> datetime:
    return datetime.now(ET)


def run_id(job: str, now: datetime | None = None) -> str:
    now = now or now_et()
    return f"{now.strftime('%Y-%m-%d')}-{job}"


def client_order_id(rid: str, symbol: str, side: str) -> str:
    return f"ap-{rid}-{symbol.upper()}-{side.lower()}"


# --- idempotency ledger ---
def already_ran(rid: str) -> bool:
    return any(r.get("run_id") == rid and r.get("status") == "done" for r in logging_.read("runs"))


def record_run(rid: str, job: str, status: str = "done", note: str = "") -> None:
    logging_.append("runs", {"run_id": rid, "job": job, "status": status, "note": note})


# --- HALT switch ---
def halt_present() -> bool:
    return HALT_FILE.exists()


def halt_reason() -> str:
    return HALT_FILE.read_text().strip() if HALT_FILE.exists() else ""


def create_halt(reason: str) -> None:
    HALT_FILE.parent.mkdir(parents=True, exist_ok=True)
    HALT_FILE.write_text(reason + "\n")
    logging_.append("events", {"event": "HALT_CREATED", "reason": reason})
