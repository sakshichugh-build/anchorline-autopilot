import pytest


@pytest.fixture(autouse=True)
def _tmp_data(tmp_path, monkeypatch):
    """Redirect all JSONL state and the HALT file to a tmp dir so tests never touch data/."""
    from autopilot import logging_, state
    monkeypatch.setattr(logging_, "DATA_DIR", tmp_path)
    monkeypatch.setattr(state, "HALT_FILE", tmp_path / "HALT")
    yield
