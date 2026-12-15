"""Typed LLM output. One decision per input symbol; BUY needs a quote + item ids."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, field_validator, model_validator

Decision_t = Literal["BUY", "SKIP", "EXIT"]


class Decision(BaseModel):
    symbol: str
    decision: Decision_t
    event_type: str = "other"
    confidence: float = 0.0
    reason: str = ""
    item_ids: list[str] = []
    quote: str = ""
    priced_in_risk: Literal["low", "medium", "high"] = "low"

    @field_validator("reason")
    @classmethod
    def _reason_len(cls, v: str) -> str:
        if len(v.split()) > 40:
            raise ValueError("reason must be at most 40 words")
        return v

    @model_validator(mode="after")
    def _buy_needs_evidence(self):
        if self.decision == "BUY" and (not self.quote.strip() or not self.item_ids):
            raise ValueError("BUY requires a verbatim quote and at least one item id")
        return self


class JudgeOutput(BaseModel):
    decisions: list[Decision]
    injection_suspected_ids: list[str] = []
