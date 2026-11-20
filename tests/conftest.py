"""Shared fixtures."""

import pytest


@pytest.fixture(autouse=True)
def isolated_fetch_cache(tmp_path, monkeypatch):
    """Keep every test out of the user's real fetch cache, and online by default."""
    from resnyn import config

    monkeypatch.setattr(config, "CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setattr(config, "CACHE_MAX_AGE_HOURS", 24.0)
    monkeypatch.setattr(config, "OFFLINE", False)
    return tmp_path / "cache"
