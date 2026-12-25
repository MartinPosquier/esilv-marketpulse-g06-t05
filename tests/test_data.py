"""Data acquisition: normalisation, cache and offline fallback."""

from datetime import datetime

import numpy as np
import pandas as pd
import pytest

from marketpulse import loader
from marketpulse.config import MARKETS
from marketpulse.providers import PriceHistory, ProviderError, SampleProvider, YahooProvider
from marketpulse.providers.base import normalise

US = MARKETS["us"]


def table(symbols=US.symbols, days=5):
    index = pd.date_range("2026-01-05", periods=days, name="date")
    return pd.DataFrame({s: np.arange(100.0, 100 + days) for s in symbols}, index=index)


class FakeProvider:
    def __init__(self, error=None):
        self.error, self.calls = error, 0

    def fetch(self, market):
        self.calls += 1
        if self.error:
            raise self.error
        return PriceHistory(table(market.symbols), "Yahoo Finance", datetime.now(), True)


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("MARKETPULSE_CACHE", str(tmp_path))
    monkeypatch.delenv("MARKETPULSE_OFFLINE", raising=False)


def test_normalise_removes_time_zone_duplicates_and_disorder():
    index = pd.DatetimeIndex(["2026-01-06", "2026-01-05", "2026-01-06"], tz="Europe/Paris")
    result = normalise(pd.DataFrame({"A": [2.0, 1.0, 3.0]}, index=index), ["A"])
    assert result.index.tz is None
    assert result["A"].tolist() == [1.0, 3.0]


def test_normalise_keeps_gaps_instead_of_inventing_prices():
    raw = table(["A", "B"])
    raw.iloc[2, 0] = np.nan
    assert normalise(raw, ["A", "B"])["A"].isna().sum() == 1


def test_normalise_names_the_symbol_without_prices():
    raw = table(["A", "B"])
    raw["B"] = np.nan
    with pytest.raises(ProviderError, match="B"):
        normalise(raw, ["A", "B"])
    with pytest.raises(ProviderError, match="C"):
        normalise(raw, ["A", "C"])


def test_normalise_rejects_a_non_positive_price():
    raw = table(["A"])
    raw.iloc[0, 0] = 0
    with pytest.raises(ProviderError, match="positive"):
        normalise(raw, ["A"])


@pytest.mark.parametrize("market", MARKETS.values(), ids=lambda m: m.key)
def test_snapshot_covers_one_year(market):
    history = SampleProvider().fetch(market)
    assert list(history.prices.columns) == market.symbols
    assert history.prices.index[-1] - history.prices.index[0] >= pd.Timedelta(days=365)
    assert not history.is_live


def test_second_load_uses_the_cache_and_refresh_ignores_it():
    live = FakeProvider()
    loader.load_prices(US, live=live)
    cached = loader.load_prices(US, live=live)
    assert live.calls == 1
    pd.testing.assert_frame_equal(cached.prices, table(), check_freq=False)
    loader.load_prices(US, live=live, refresh=True)
    assert live.calls == 2


def test_damaged_cache_is_downloaded_again(tmp_path):
    (tmp_path / "us.csv").write_text("not,a,price\n1,2,3\n")
    live = FakeProvider()
    assert loader.load_prices(US, live=live).is_live
    assert live.calls == 1


def test_yahoo_failure_falls_back_to_the_labelled_snapshot():
    history = loader.load_prices(US, live=FakeProvider(ProviderError("down")))
    assert not history.is_live
    assert "Offline" in history.source


def test_offline_mode_never_calls_the_network(monkeypatch):
    monkeypatch.setenv("MARKETPULSE_OFFLINE", "1")
    live = FakeProvider()
    assert not loader.load_prices(US, live=live).is_live
    assert live.calls == 0


def test_yahoo_errors_become_provider_errors(monkeypatch):
    def broken(*args, **kwargs):
        raise ConnectionError("no route")

    monkeypatch.setattr("marketpulse.providers.yahoo.yf.download", broken)
    with pytest.raises(ProviderError, match="unreachable"):
        YahooProvider().fetch(US)


@pytest.mark.network
@pytest.mark.parametrize("market", MARKETS.values(), ids=lambda m: m.key)
def test_yahoo_returns_one_year(market):
    prices = YahooProvider().fetch(market).prices
    assert prices.index[-1] - prices.index[0] >= pd.Timedelta(days=365)
