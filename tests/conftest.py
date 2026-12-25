"""Tests never use the network: they read the offline snapshot."""

import pytest


@pytest.fixture
def offline(monkeypatch, tmp_path):
    monkeypatch.setenv("MARKETPULSE_OFFLINE", "1")
    monkeypatch.setenv("MARKETPULSE_CACHE", str(tmp_path))
