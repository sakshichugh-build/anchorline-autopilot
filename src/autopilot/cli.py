"""Entry point: python -m autopilot <job>

Jobs: report open midday exit exit-backup mark inbox linkcheck
Utility: status (dry run), build-site
"""
from __future__ import annotations

import json
import sys

from . import conditions, dashboard, pipeline, state


def main(argv: list[str]) -> int:
    job = argv[0] if argv else "status"

    if job == "status":  # dry run — no orders, prints account intent + conditions
        c = conditions.current()
        print(json.dumps({
            "run_id_now": state.run_id("status"),
            "halt": state.halt_present(),
            "conditions": c.__dict__,
        }, indent=2, default=str))
        return 0

    if job == "build-site":
        files = dashboard.render_site()
        print(f"rendered {len(files)} files to site/")
        return 0

    result = pipeline.run(job)
    print(json.dumps(result, default=str))
    return 1 if result.get("degraded") else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
