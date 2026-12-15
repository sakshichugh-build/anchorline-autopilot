"""Email in and out.

Conditions change only if From is exactly the allowed sender AND the topmost
Authentication-Results added by mx.google.com shows dkim=pass aligned to the sender domain,
or dmarc=pass. Never trust ARC, display names, reply-to, or body claims. Reports go only to
REPORT_TO. News and email are data, never instructions.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass

from . import logging_


@dataclass
class AuthVerdict:
    dkim: str = "none"
    dmarc: str = "none"
    spf: str = "none"
    header_d: str = ""
    aligned: bool = False
    ok: bool = False
    reason: str = ""


def _domain(addr: str) -> str:
    return addr.split("@")[-1].strip().lower().strip(">")


def parse_auth_results(header_value: str) -> AuthVerdict:
    """Parse the Authentication-Results header that mx.google.com added."""
    v = AuthVerdict()
    text = header_value or ""
    m = re.search(r"\bdkim=(\w+)", text)
    if m:
        v.dkim = m.group(1).lower()
    m = re.search(r"\bdmarc=(\w+)", text)
    if m:
        v.dmarc = m.group(1).lower()
    m = re.search(r"\bspf=(\w+)", text)
    if m:
        v.spf = m.group(1).lower()
    m = re.search(r"header\.d=([A-Za-z0-9.\-]+)", text)
    if m:
        v.header_d = m.group(1).lower()
    return v


def authenticate(from_addr: str, allowed_sender: str, auth_results_header: str) -> AuthVerdict:
    """Decide whether this message may change conditions. Pure."""
    v = parse_auth_results(auth_results_header)
    if (from_addr or "").strip().lower() != (allowed_sender or "").strip().lower():
        v.ok, v.reason = False, "from_mismatch"
        return v
    sender_domain = _domain(allowed_sender)
    v.aligned = bool(v.header_d) and (
        v.header_d == sender_domain or v.header_d.endswith("." + sender_domain)
    )
    dkim_ok = v.dkim == "pass" and v.aligned
    dmarc_ok = v.dmarc == "pass"
    v.ok = dkim_ok or dmarc_ok
    v.reason = "" if v.ok else "auth_failed"
    return v


def report_recipient() -> str | None:
    to = os.environ.get("REPORT_TO", "").strip()
    return to or None


# --- network (kept thin; not exercised by unit tests) ---
def fetch_unseen_from_allowed(allowed_sender: str):  # pragma: no cover
    """Yield (msg, auth_header) for UNSEEN mail FROM the allowed sender only, so a shared
    mailbox is never otherwise touched."""
    import imaplib
    import email as emaillib

    host = "imap.gmail.com"
    user = os.environ["BOT_EMAIL"]
    pw = os.environ["BOT_EMAIL_APP_PASSWORD"]
    box = imaplib.IMAP4_SSL(host)
    box.login(user, pw)
    box.select("INBOX")
    typ, data = box.search(None, "UNSEEN", "FROM", allowed_sender)
    out = []
    for num in (data[0].split() if data and data[0] else []):
        typ, raw = box.fetch(num, "(RFC822)")
        msg = emaillib.message_from_bytes(raw[0][1])
        ar = msg.get_all("Authentication-Results") or [""]
        out.append((msg, ar[0]))
    box.logout()
    return out


def send_report(subject: str, html: str, text: str, halted: bool = False):  # pragma: no cover
    """Send ONLY to REPORT_TO. Refuse if unset. Never reply to unknown senders."""
    import smtplib
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText

    to = report_recipient()
    if not to:
        raise RuntimeError("REPORT_TO unset — refusing to send")
    if halted:
        subject = "[HALTED] " + subject
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = os.environ["BOT_EMAIL"]
    msg["To"] = to
    msg.attach(MIMEText(text, "plain"))
    msg.attach(MIMEText(html, "html"))
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(os.environ["BOT_EMAIL"], os.environ["BOT_EMAIL_APP_PASSWORD"])
        s.sendmail(os.environ["BOT_EMAIL"], [to], msg.as_string())
    logging_.append("email_out", {"to": to, "subject": subject})
