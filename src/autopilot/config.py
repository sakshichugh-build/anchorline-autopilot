"""Load and validate config. Numbers live in YAML/CSV, never in code."""
from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "config"


class Account(BaseModel):
    starting_equity: float
    paper_only: bool
    data_feed: str


class Window(BaseModel):
    start_date: str
    flatten_date: str


class Sizing(BaseModel):
    target_position_pct: float
    max_position_pct: float
    max_entry_pct: float
    trim_trigger_pct: float
    max_open_positions: int
    max_new_entries_per_day: int
    cash_reserve_pct: float
    whole_shares_only: bool


class Exits(BaseModel):
    max_hold_days: int
    default_exit_run: str
    stop_loss_pct: float
    review_gain_pct: float
    friday_entries: str


class Risk(BaseModel):
    min_confidence: float
    min_price: float
    min_avg_volume: float
    max_spread_pct: float
    max_news_age_hours: float
    max_chase_pct: float
    day_drawdown_halt_entries_pct: float
    window_drawdown_halt_entries_pct: float
    hard_drawdown_flatten_pct: float
    max_positions_per_theme: int


class Pace(BaseModel):
    target_trades: int


class Report(BaseModel):
    time_ist: str
    timezone_label: str


class Llm(BaseModel):
    provider: str
    model: str
    fallback_model: str
    temperature: float
    max_retries: int
    backoff_seconds: list[int]
    timeout_seconds: int
    price_in_per_mtok: float
    price_out_per_mtok: float
    fallback_price_in_per_mtok: float
    fallback_price_out_per_mtok: float


class PilotConfig(BaseModel):
    account: Account
    window: Window
    sizing: Sizing
    exits: Exits
    risk: Risk
    pace: Pace
    report: Report
    llm: Llm


@lru_cache(maxsize=1)
def load_pilot() -> PilotConfig:
    data = yaml.safe_load((CONFIG_DIR / "pilot.yaml").read_text())
    return PilotConfig(**data)


@lru_cache(maxsize=1)
def load_limits() -> dict:
    return yaml.safe_load((CONFIG_DIR / "limits.yaml").read_text())


@lru_cache(maxsize=1)
def load_sources() -> list[dict]:
    data = yaml.safe_load((CONFIG_DIR / "sources.yaml").read_text())
    return data["sources"]


@lru_cache(maxsize=1)
def load_trust_cfg() -> dict:
    data = yaml.safe_load((CONFIG_DIR / "sources.yaml").read_text())
    return data["trust"]


@lru_cache(maxsize=1)
def load_universe() -> dict[str, dict]:
    out: dict[str, dict] = {}
    with (CONFIG_DIR / "universe.csv").open() as f:
        for row in csv.DictReader(f):
            out[row["symbol"].strip().upper()] = {
                "name": row["name"].strip(),
                "sector": row["sector"].strip(),
            }
    return out


@lru_cache(maxsize=1)
def load_families() -> list[dict]:
    out = []
    with (CONFIG_DIR / "families.csv").open() as f:
        for row in csv.DictReader(f):
            out.append({"id": row["id"], "name": row["name"], "units": float(row["units"])})
    return out
