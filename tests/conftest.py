import pytest

from coppermind import config


@pytest.fixture(autouse=True)
def temp_usage_log(monkeypatch, tmp_path):
    """Point the token-usage log at a temp file in every test, so none writes the real one."""
    path = tmp_path / "copper" / "usage.jsonl"
    monkeypatch.setattr(config, "USAGE_FILE", path)
    return path


@pytest.fixture(autouse=True)
def temp_transcripts(monkeypatch, tmp_path):
    """Point the training-data transcripts at a temp folder, so no test writes the real ones."""
    path = tmp_path / "copper" / "transcripts"
    monkeypatch.setattr(config, "TRANSCRIPTS_DIR", path)
    return path
