"""Hard rule 10: no secrets or the allowed sender address in committed files or the site."""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKIP_DIRS = {".venv", ".git", "node_modules", ".pytest_cache", "tests", "data", "__pycache__"}
TEXT_EXT = {".py", ".md", ".yaml", ".yml", ".csv", ".html", ".js", ".toml", ".json", ".txt",
            ".example", ".cfg", ".ini", ""}

# Built from parts so the literal never sits in a committed file (including this one).
SENDER_NEEDLE = "squad_1" + "@" + "pg27.mesaschool.co"

KEY_PATTERNS = [
    re.compile(r"\b(?:sk|pk|ak|rk)-[A-Za-z0-9]{16,}\b", re.I),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{20,}\b"),
    re.compile(r"\bgh[opsu]_[A-Za-z0-9]{20,}\b"),
]


def _files():
    for p in ROOT.rglob("*"):
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.is_file() and p.suffix in TEXT_EXT:
            yield p


def test_no_allowed_sender_address_committed():
    for p in _files():
        assert SENDER_NEEDLE not in p.read_text(errors="ignore"), f"sender address in {p}"


def test_no_key_shaped_strings_committed():
    for p in _files():
        text = p.read_text(errors="ignore")
        for pat in KEY_PATTERNS:
            assert not pat.search(text), f"key-shaped string in {p}"


def test_env_is_gitignored():
    assert ".env" in (ROOT / ".gitignore").read_text()


# --- data/ is committed to the PUBLIC repo, so the machine-written logs there get their own
# scan (the source-tree scan above skips data/). Redaction should leave no real address or
# key; reserved example domains (RFC 2606) are allowed — the seed uses spoof@example.com to
# show a rejected sender. ---
EMAIL_PAT = re.compile(r"[A-Za-z0-9._%+\-]+@([A-Za-z0-9.\-]+\.[A-Za-z]{2,})")
_EXAMPLE_DOMAINS = {"example.com", "example.org", "example.net"}


def _data_files():
    d = ROOT / "data"
    if d.is_dir():
        for p in sorted(d.glob("*.jsonl")) + sorted(d.glob("*.json")):
            yield p


def test_no_real_email_in_committed_data():
    for p in _data_files():
        for m in EMAIL_PAT.finditer(p.read_text(errors="ignore")):
            dom = m.group(1).lower()
            assert dom in _EXAMPLE_DOMAINS or dom.endswith(".example"), \
                f"real email {m.group(0)} committed in {p}"


def test_no_secrets_in_committed_data():
    for p in _data_files():
        text = p.read_text(errors="ignore")
        assert SENDER_NEEDLE not in text, f"sender address in {p}"
        for pat in KEY_PATTERNS:
            assert not pat.search(text), f"key-shaped string in {p}"


def test_redact_strips_any_email_env_independent():
    """data/ is committed to the public repo, so no address may reach a log — even one that is
    not the configured REPORT_TO/ALLOWED_SENDER (a different recipient, an inbound sender in an
    error). Redaction must not depend on an env var being set."""
    from autopilot import logging_
    out = logging_.redact("to=sakshic3@gmail.com from=a.b+x@sub.example.co.uk ok")
    assert "@" not in out and "gmail" not in out and "example" not in out


def test_append_does_not_store_an_email():
    from autopilot import logging_
    rec = logging_.append("email_out", {"to": "sakshic3@gmail.com", "subject": "x"})
    assert rec["to"] == "***"
