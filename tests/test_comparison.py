"""The shared comparison and its command line report."""

from datetime import datetime

import pandas as pd
import pytest

from marketpulse import analytics, cli
from marketpulse.comparison import Comparison, compare
from marketpulse.config import MARKETS, PERIODS
from marketpulse.providers import PriceHistory

US = MARKETS["us"]


def comparison(final_a, final_b, final_index):
    index = pd.bdate_range("2026-03-02", periods=3)
    prices = pd.DataFrame(
        {"MSFT": [100, 101, final_a], "NVDA": [100, 99, final_b], "^IXIC": [100, 102, final_index]},
        index=index,
        dtype=float,
    )
    return Comparison(
        market=US,
        first=US.get("MSFT"),
        second=US.get("NVDA"),
        period="1M",
        history=PriceHistory(prices, "Test", datetime.now(), True),
        prices=prices,
        metrics=analytics.summarise(prices, "^IXIC"),
    )


@pytest.mark.parametrize(
    ("finals", "headline"),
    [
        ((120, 130, 110), "MSFT and NVDA both beat the NASDAQ"),
        ((105, 101, 110), "MSFT and NVDA both trail the NASDAQ"),
        ((120, 101, 110), "MSFT beats the NASDAQ, NVDA trails it"),
        ((110, 101, 110), "MSFT matches the NASDAQ, NVDA trails it"),
    ],
)
def test_headline(finals, headline):
    assert comparison(*finals).verdict()[0] == headline


def test_detail_gives_the_gap_in_points():
    detail = comparison(120, 101, 110).verdict()[1]
    assert detail == (
        "Over one month, MSFT is 10.0 points ahead of the index and NVDA is 9.0 points behind it."
    )


@pytest.mark.parametrize("market", MARKETS.values(), ids=lambda m: m.key)
@pytest.mark.parametrize("period", PERIODS)
def test_every_market_and_period_works(offline, market, period):
    result = compare(market.key, *market.default_pair, period)
    assert result.prices.notna().all().all()
    assert set(result.metrics) == set(result.prices.columns)
    assert len(result.prices) >= 15


@pytest.mark.parametrize(
    ("pair", "period", "message"),
    [
        (("MSFT", "MSFT"), "1Y", "different"),
        (("MSFT", "^IXIC"), "1Y", "reference"),
        (("MSFT", "NVDA"), "9Y", "period"),
    ],
)
def test_invalid_choices_are_explained(offline, pair, period, message):
    with pytest.raises(ValueError, match=message):
        compare("us", *pair, period)


def test_report_prints_the_same_numbers(offline, capsys, tmp_path):
    target = tmp_path / "prices.csv"
    assert cli.main(["report", "--market", "fr", "--csv", str(target)]) == 0
    output = capsys.readouterr().out
    metrics = compare("fr", "MC.PA", "TTE.PA", "1Y").metrics
    assert f"{metrics['MC.PA'].performance:+.1%}" in output
    assert "Offline snapshot" in output
    assert target.exists()


def test_report_explains_an_unknown_symbol(offline, capsys):
    assert cli.main(["report", "--pair", "MSFT", "NOPE"]) == 1
    assert "NOPE is not listed" in capsys.readouterr().err


def test_rsi_does_not_depend_on_the_period(offline):
    month, year = (
        compare("us", "MSFT", "NVDA", "1M").rsi(),
        compare("us", "MSFT", "NVDA", "1Y").rsi(),
    )
    assert month.notna().all().all()
    assert month.stack().between(0, 100).all()
    pd.testing.assert_frame_equal(month, year.loc[month.index])


def test_var_and_es_always_use_one_year(offline):
    month, year = (compare("us", "MSFT", "NVDA", p).metrics["NVDA"] for p in ("1M", "1Y"))
    assert month.value_at_risk == year.value_at_risk
    assert month.expected_shortfall == year.expected_shortfall
    assert month.volatility != year.volatility
