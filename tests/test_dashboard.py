"""The interface: every page builds, and the selectors always stay consistent."""

import itertools
import json

import plotly.io as pio
import pytest

from marketpulse.comparison import compare
from marketpulse.config import MARKETS, PERIODS
from marketpulse.dashboard import figures, pages
from marketpulse.dashboard.app import create_app, instrument_options, is_valid, layout


@pytest.fixture
def client(offline):
    return create_app().server.test_client()


def find(component, wanted):
    """Return the component with this id, anywhere in the tree."""
    if getattr(component, "id", None) == wanted:
        return component
    children = getattr(component, "children", None) or []
    for child in children if isinstance(children, (list, tuple)) else [children]:
        found = find(child, wanted)
        if found is not None:  # A component without children is falsy.
            return found
    return None


def call(client, output, inputs, state=(), changed=None):
    """Run one callback the way the browser does."""
    body = {
        "output": output,
        "outputs": [
            dict(zip(("id", "property"), part.rsplit(".", 1), strict=True))
            for part in output.strip(".").split("...")
        ],
        "inputs": [{"id": i, "property": p, "value": v} for i, p, v in inputs],
        "state": [{"id": i, "property": p, "value": v} for i, p, v in state],
        "changedPropIds": [changed] if changed else [],
    }
    if len(body["outputs"]) == 1:
        body["outputs"] = body["outputs"][0]
    return client.post("/_dash-update-component", json=body)


PAGE = (
    "..nav.children...headline.children...detail.children...controls.hidden"
    "...toolbar.hidden...notice.children...quotes.children...page.children...footer.children.."
)
INSTRUMENTS = "..first.options...second.options...first.value...second.value.."


def page_inputs(path, market="us", first="MSFT", second="NVDA", period="1Y"):
    return [
        ("url", "pathname", path),
        ("market", "value", market),
        ("first", "value", first),
        ("second", "value", second),
        ("period", "value", period),
        ("refresh", "n_clicks", None),
    ]


@pytest.mark.parametrize(
    ("path", "text"),
    [
        ("/", "Investment simulator"),
        ("/analytics", "Rolling volatility"),
        ("/data", "Closing prices"),
        ("/about", "How each number is computed"),
        ("/unknown", "Investment simulator"),
    ],
)
def test_every_page_is_served(client, path, text):
    assert client.get(path).status_code == 200
    response = call(client, PAGE, page_inputs(path))
    assert response.status_code == 200
    assert text in response.get_data(as_text=True)


def test_offline_prices_are_announced(client):
    response = call(client, PAGE, page_inputs("/"))
    assert "Showing saved prices" in response.get_data(as_text=True)


def test_dropdowns_start_with_their_value_among_their_options():
    # Without it, Dash clears the value and the page stays empty.
    tree = layout()
    for name in ("first", "second"):
        dropdown = find(tree, name)
        assert dropdown.value in [option["value"] for option in dropdown.options]


def test_changing_market_selects_its_default_pair(client):
    inputs = [("market", "value", "fr"), ("first", "value", "MSFT"), ("second", "value", "NVDA")]
    response = call(client, INSTRUMENTS, inputs, changed="market.value")
    updates = response.get_json()["response"]
    assert (updates["first"]["value"], updates["second"]["value"]) == ("MC.PA", "TTE.PA")


def test_page_waits_while_the_selection_is_not_valid(client):
    for first, second in (("MSFT", "MSFT"), (None, None), ("MC.PA", "TTE.PA")):
        assert call(client, PAGE, page_inputs("/", "us", first, second)).status_code == 204


def test_instrument_already_chosen_is_disabled():
    disabled = [o["value"] for o in instrument_options("us", taken="NVDA") if o["disabled"]]
    assert disabled == ["NVDA"]
    assert not is_valid("us", "NVDA", "NVDA")


def test_simulation_asks_for_a_valid_amount(client):
    state = [(name, prop, value) for name, prop, value in page_inputs("/")[1:5]]
    for amount in (None, 0, -5):
        response = call(client, "simulation.children", [("amount", "value", amount)], state)
        assert "Enter an amount" in response.get_data(as_text=True)


def test_csv_download(client):
    state = [(name, prop, value) for name, prop, value in page_inputs("/data")[1:5]]
    inputs = [("download-button", "n_clicks", 1)]
    response = call(client, "download.data", inputs, state, changed="download-button.n_clicks")
    data = json.loads(response.get_data(as_text=True))["response"]["download"]["data"]
    assert data["filename"] == "marketpulse_msft_nvda_1y.csv"
    assert data["content"].startswith("date,MSFT,NVDA,NASDAQ,MSFT (base 100)")


@pytest.mark.parametrize("market", MARKETS.values(), ids=lambda m: m.key)
@pytest.mark.parametrize("period", PERIODS)
def test_every_chart_is_valid(offline, market, period):
    result = compare(market.key, *market.default_pair, period)
    for name in ("performance", "drawdown", "risk_return"):
        figure = getattr(figures, f"{name}_chart")(result)
        assert len(json.loads(pio.to_json(figure))["data"]) >= 2
    if period == "1M":
        assert figures.volatility_chart(result) is None
    assert pages.analytics_page(result)


def test_price_tags_are_moved_apart_and_keep_their_order():
    placed = figures.spread([10, 10.5, 30], gap=5)
    assert placed == sorted(placed)
    assert min(b - a for a, b in itertools.pairwise(placed)) >= 5 - 1e-9


def test_quotes_show_the_last_close_and_its_change(offline):
    result = compare("us", "MSFT", "NVDA", "1Y")
    text = str(pages.quotes(result)[0])
    last, previous = result.prices["MSFT"].iloc[-1], result.prices["MSFT"].iloc[-2]
    assert f"{last:,.2f}" in text
    assert f"{abs(last - previous):,.2f}" in text


@pytest.mark.parametrize(
    ("value", "expected"), [(0.051, "+5.1%"), (-0.2, "\u221220.0%"), (float("nan"), "n/a")]
)
def test_percent(value, expected):
    assert pages.percent(value, signed=True) == expected


def test_daily_gaps_are_cut_but_the_hover_keeps_the_real_value(offline):
    result = compare("us", "MSFT", "NVDA", "1Y")
    gaps, limit = figures.pulse_data(result)
    bars = [trace for trace in figures.performance_chart(result).data if trace.type == "bar"]
    assert len(bars) == 2
    assert max(abs(value) for bar in bars for value in bar.y) == limit
    assert max(abs(value) for bar in bars for value in bar.customdata) == gaps.abs().max().max()


def test_performance_chart_shows_the_rsi_of_both_instruments(offline):
    result = compare("us", "MSFT", "NVDA", "1M")
    traces = {trace.name: trace for trace in figures.performance_chart(result).data}
    for item in (result.first, result.second):
        assert list(traces[f"{item.short} RSI"].y) == result.rsi()[item.symbol].tolist()


@pytest.mark.parametrize("market", MARKETS.values(), ids=lambda m: m.key)
def test_distribution_counts_every_day_once(offline, market):
    result = compare(market.key, *market.default_pair, "1M")
    returns = result.year_returns()
    for item in (result.first, result.second):
        tail, others, _ = figures.distribution_chart(result, item).data
        losses, risk = -returns[item.symbol], result.metrics[item.symbol].value_at_risk
        assert sum(tail.y) == (losses >= risk).sum()
        assert sum(tail.y) + sum(others.y) == len(returns)
