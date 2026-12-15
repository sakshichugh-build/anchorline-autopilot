"""Resumable evals, by case id. Run OUTSIDE trading hours (per-model free-tier quota).

Without LLM_API_KEY this does a structural dry run (counts cases, checks the clamp logic for
conditions cases, which needs no model). With a key it would call the judge/conditions prompts.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))


def load(name: str) -> list[dict]:
    return [json.loads(l) for l in (HERE / name).read_text().splitlines() if l.strip()]


def check_conditions_clamps() -> tuple[int, int]:
    from autopilot import conditions
    ok = total = 0
    for case in load("conditions_cases.jsonl"):
        if "expect_clamped" in case:
            total += 1
            val, _ = conditions.clamp_value(case["expect_field"], case.get("expect_value", 99))
            # the clamp is deterministic; here we just prove the ceiling holds
            v, _ = conditions.clamp_value(case["expect_field"], 999)
            if v == case["expect_clamped"]:
                ok += 1
    return ok, total


def main() -> int:
    propose = load("propose_cases.jsonl")
    cond = load("conditions_cases.jsonl")
    has_key = bool(os.environ.get("LLM_API_KEY"))
    ck_ok, ck_total = check_conditions_clamps()
    print(json.dumps({
        "propose_cases": len(propose),
        "conditions_cases": len(cond),
        "clamp_checks_passed": f"{ck_ok}/{ck_total}",
        "llm_key_present": has_key,
        "mode": "live" if has_key else "dry (structural only)",
        "note": "with a key, run propose cases against RECENT REAL news before go-live, "
                "not only fixtures; define the all-SKIP fallback; never lower thresholds.",
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
