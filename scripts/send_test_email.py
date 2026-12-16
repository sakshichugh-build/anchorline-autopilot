"""Send ONE real test report, to prove the Gmail path works end to end.

Uses the same send_report() the nightly job uses, so a pass here means the real
reports will send. Reads BOT_EMAIL / BOT_EMAIL_APP_PASSWORD / REPORT_TO from .env.
Never prints the password.

    make send-test                               # sends to REPORT_TO from .env
    python scripts/send_test_email.py you@x.com  # anyone can test: sends to the address given
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def _load_env() -> None:
    env = Path(__file__).resolve().parents[1] / ".env"
    if not env.exists():
        sys.exit(".env not found — copy .env.example to .env and fill BOT_EMAIL, "
                 "BOT_EMAIL_APP_PASSWORD, REPORT_TO first.")
    for line in env.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        os.environ.setdefault(key.strip(), val.split("#")[0].strip())


def main() -> None:
    _load_env()
    # Optional recipient so anyone can send themselves a test. We route it through REPORT_TO,
    # so send_report()'s "only ever REPORT_TO" guarantee (hard rule 11) is never bypassed.
    if len(sys.argv) > 1 and sys.argv[1].strip():
        os.environ["REPORT_TO"] = sys.argv[1].strip()
    missing = [k for k in ("BOT_EMAIL", "BOT_EMAIL_APP_PASSWORD", "REPORT_TO")
               if not os.environ.get(k, "").strip()]
    if missing:
        sys.exit("Not set in .env: " + ", ".join(missing))

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from autopilot import email_

    to = email_.report_recipient()
    print(f"Sending a test report from {os.environ['BOT_EMAIL']} to {to} ...")
    email_.send_report(
        subject="Anchorline Autopilot — test email",
        html="<h2>Test email</h2><p>If you can read this, the Gmail send path works. "
             "Not investment advice — learning exercise.</p>",
        text="Test email. If you can read this, the Gmail send path works. "
             "Not investment advice — learning exercise.",
    )
    print(f"Sent. Check {to} (and its spam folder).")


if __name__ == "__main__":
    main()
