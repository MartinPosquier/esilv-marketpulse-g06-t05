"""Plotly figures. Each function turns a comparison into one chart."""

import itertools
import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from marketpulse import analytics
from marketpulse.comparison import Comparison
from marketpulse.config import BASE, Instrument
from marketpulse.dashboard import theme

# Room for the price axis and the value tags on its right side.
AXIS_MARGIN = 98
MIN_ROLLING_POINTS = 5
# Usual reading: oversold below 30, overbought above 70. The range leaves room for the title.
RSI_LIMITS = (30, 70)
RSI_RANGE = (0, 108)

# Short horizontal dates: months over long periods, days over short ones.
DATE_TICKS = {
    "tickangle": 0,
    "tickformatstops": [
        {"dtickrange": [None, "M1"], "value": "%d %b"},
        {"dtickrange": ["M1", None], "value": "%b"},
    ],
}


def spread(values: list[float], gap: float) -> list[float]:
    """Move label positions apart so that two of them are never closer than ``gap``."""
    order = sorted(range(len(values)), key=values.__getitem__)
    placed = [values[i] for i in order]
    for i in range(1, len(placed)):
        placed[i] = max(placed[i], placed[i - 1] + gap)
    shift = (sum(placed) - sum(values)) / len(values)  # keep the group centred
    result = [0.0] * len(values)
    for position, i in zip(placed, order, strict=True):
        result[i] = position - shift
    return result


def _style(figure: go.Figure, height: int) -> go.Figure:
    """Exchange look: flat, thin grid, prices on the right, crosshair on hover."""
    figure.update_layout(
        height=height,
        margin={"l": 1, "r": AXIS_MARGIN, "t": 8, "b": 28},
        paper_bgcolor=theme.PAGE,
        plot_bgcolor=theme.PAGE,
        font={"family": theme.FONT, "size": 12, "color": theme.MUTED},
        hoverlabel={
            "bgcolor": theme.PAGE,
            "bordercolor": theme.STRONG,
            "font": {"family": theme.FONT, "size": 13, "color": theme.INK},
        },
        hovermode="x unified",
        showlegend=False,
        dragmode=False,
    )
    figure.update_xaxes(
        gridcolor=theme.GRID,
        linecolor=theme.STRONG,
        zeroline=False,
        fixedrange=True,
        hoverformat="%a %d %b %Y",
        nticks=8,
        showspikes=True,
        spikemode="across",
        spikesnap="cursor",
        spikethickness=1,
        spikedash="solid",
        spikecolor=theme.STRONG,
    )
    return figure.update_yaxes(
        side="right",
        gridcolor=theme.GRID,
        linecolor=theme.STRONG,
        zeroline=False,
        fixedrange=True,
        nticks=8,
    )


def _add_tags(figure: go.Figure, tags: list[tuple], suffix: str = "", axis: str = "y") -> None:
    """Write each last value on the price axis. A tag is (instrument, colour, value, height)."""
    for item, color, value, height in tags:
        figure.add_annotation(
            x=1,
            xref="paper",
            y=height,
            yref=axis,
            text=f"{item.short} {value:.1f}{suffix}".replace("-", "\u2212"),
            showarrow=False,
            xanchor="left",
            bgcolor=color,
            borderpad=3,
            xshift=3,
            font={"color": theme.PAGE, "size": 12, "weight": 500},
        )


def _add_pane_title(figure: go.Figure, axis: str, text: str) -> None:
    """Name a pane, and draw the line that separates it from the one above."""
    figure.add_annotation(
        text=text,
        x=0,
        xref="paper",
        xanchor="left",
        xshift=4,
        y=1,
        yref=f"{axis} domain",
        yanchor="top",
        showarrow=False,
        font={"color": theme.MUTED, "size": 12},
    )
    figure.add_shape(
        type="line",
        x0=0,
        x1=1,
        xref="paper",
        y0=1,
        y1=1,
        yref=f"{axis} domain",
        line={"color": theme.STRONG, "width": 1},
    )


def _add_lines(
    figure: go.Figure, result: Comparison, values: pd.DataFrame, plot_height: int, suffix: str = ""
) -> tuple[float, float]:
    """Draw the three lines and tag each last value on the price axis.

    The tags name the lines, so there is no separate legend. Returns the vertical range.
    """
    low, high = values.min().min(), values.max().max()
    padding = (high - low) * 0.06 or 1
    low, high = low - padding, high + padding
    ends = [float(values[item.symbol].iloc[-1]) for item in result.series]
    tags = spread(ends, gap=(high - low) * 23 / plot_height)

    # The index is drawn first so that the two instruments stay on top.
    for item, color in reversed(list(zip(result.series, theme.SERIES, strict=True))):
        figure.add_scatter(
            x=values.index,
            y=values[item.symbol],
            name=item.short,
            mode="lines",
            line={"color": color, "width": 1.5 if item == result.index else 2},
            hovertemplate=f"%{{y:.1f}}{suffix}",
        )
    _add_tags(figure, list(zip(result.series, theme.SERIES, ends, tags, strict=True)), suffix)
    return low, high


def _line_chart(result: Comparison, table: pd.DataFrame) -> go.Figure:
    """Three percentages over time."""
    figure = go.Figure()
    height = 300
    limits = _add_lines(figure, result, table * 100, height - 36, suffix="%")
    _style(figure, height)
    figure.update_xaxes(range=[table.index[0], table.index[-1]], **DATE_TICKS)
    return figure.update_yaxes(range=limits, ticksuffix="%")


def pulse_data(result: Comparison) -> tuple[pd.DataFrame, int]:
    """Daily gaps in points, and the height at which bars are cut.

    One exceptional day would flatten every other bar, so the scale covers 98% of them.
    """
    returns = analytics.daily_returns(result.prices)
    excess = analytics.excess_returns(returns, result.index.symbol) * 100
    return excess, max(math.ceil(excess.abs().stack().quantile(0.98)), 1)


def _add_rsi(figure: go.Figure, result: Comparison, axis: str, plot_height: int) -> None:
    """RSI of both instruments, with the usual 30 to 70 band."""
    low, high = RSI_LIMITS
    figure.add_hrect(y0=low, y1=high, yref=axis, fillcolor=theme.BAND, line_width=0, layer="below")
    for level in RSI_LIMITS:
        figure.add_hline(
            y=level, yref=axis, line={"color": theme.STRONG, "width": 1, "dash": "dot"}
        )
    table = result.rsi()
    lines = list(zip(result.series[:2], theme.SERIES, strict=False))
    for item, color in reversed(lines):
        figure.add_scatter(
            x=table.index,
            y=table[item.symbol],
            yaxis=axis,
            name=f"{item.short} RSI",
            mode="lines",
            line={"color": color, "width": 1.5},
            hovertemplate="%{y:.1f}",
        )
    ends = [float(table[item.symbol].iloc[-1]) for item, _ in lines]
    heights = spread(ends, gap=RSI_RANGE[1] * 23 / plot_height)
    tags = zip(lines, ends, heights, strict=True)
    _add_tags(figure, [(*line, end, height) for line, end, height in tags], axis=axis)
    _add_pane_title(figure, axis, f"RSI, 14 days (band from {low} to {high})")


def performance_chart(result: Comparison) -> go.Figure:
    """Base 100 lines, then RSI, then the daily gap of each instrument with the index.

    The panes share one time axis, so the crosshair reads the same day everywhere.
    """
    figure = go.Figure()
    height = 720
    plot = height - 36
    limits = _add_lines(figure, result, analytics.rebase(result.prices), int(plot * 0.54))
    figure.add_hline(y=BASE, line={"color": theme.STRONG, "width": 1})
    _add_rsi(figure, result, "y2", int(plot * 0.22))

    gaps, limit = pulse_data(result)
    for axis, item in (("y3", result.first), ("y4", result.second)):
        values = gaps[item.symbol]
        figure.add_bar(
            x=values.index,
            y=values.clip(-limit, limit),
            customdata=values,
            yaxis=axis,
            name=f"{item.short} less {result.index.short}",
            marker={"color": [theme.UP if v >= 0 else theme.DOWN for v in values]},
            marker_line_width=0,
            hovertemplate="%{customdata:+.1f} points",
        )
        title = f"{item.short} less {result.index.short}, daily, in points (cut at {limit})"
        _add_pane_title(figure, axis, title)

    pane = {"range": [-limit, limit * 1.9], "tickvals": [-limit, 0, limit], "showgrid": False}
    figure.update_layout(
        yaxis={"domain": [0.46, 1], "range": limits},
        yaxis2={
            "domain": [0.24, 0.46],
            "range": RSI_RANGE,
            "tickvals": RSI_LIMITS,
            "showgrid": False,
        },
        yaxis3={"domain": [0.12, 0.24], **pane},
        yaxis4={"domain": [0, 0.12], **pane},
        hoversubplots="axis",
        bargap=0.3,
    )
    _style(figure, height)
    figure.update_xaxes(
        anchor="y4", range=[result.prices.index[0], result.prices.index[-1]], **DATE_TICKS
    )
    for axis in (figure.layout.yaxis3, figure.layout.yaxis4):
        axis.update(zeroline=True, zerolinecolor=theme.STRONG)
    return figure


def drawdown_chart(result: Comparison) -> go.Figure:
    """Distance from the previous peak."""
    return _line_chart(result, analytics.drawdown(result.prices))


def volatility_chart(result: Comparison) -> go.Figure | None:
    """Volatility over a moving month, or None when the period is too short."""
    table = analytics.rolling_volatility(analytics.daily_returns(result.prices))
    if len(table) < MIN_ROLLING_POINTS:
        return None
    return _line_chart(result, table)


def risk_return_chart(result: Comparison) -> go.Figure:
    """Each series placed by its volatility and its performance."""
    figure = go.Figure()
    for item, color in zip(result.series, theme.SERIES, strict=True):
        metrics = result.metrics[item.symbol]
        figure.add_scatter(
            x=[metrics.volatility * 100],
            y=[metrics.performance * 100],
            name=item.name,
            mode="markers+text",
            text=[item.short],
            textposition="top center",
            textfont={"color": theme.INK, "size": 13},
            marker={"color": color, "size": 12},
            cliponaxis=False,
            hovertemplate="Volatility %{x:.1f}%<br>Performance %{y:+.1f}%",
        )
    _style(figure, 380)
    points = result.metrics.values()
    highest = max(m.performance for m in points) * 100
    lowest = min(m.performance for m in points) * 100
    margin = max((highest - lowest) * 0.25, 2)
    figure.update_layout(hovermode="closest", margin_b=48, margin_r=64)
    figure.update_xaxes(
        title="Annual volatility",
        ticksuffix="%",
        showspikes=False,
        range=[0, max(m.volatility for m in points) * 115],
        hoverformat=".1f",
    )
    return figure.update_yaxes(
        title="Performance", ticksuffix="%", range=[lowest - margin, highest + margin]
    )


def distribution_bins(result: Comparison) -> np.ndarray:
    """Bin edges in %, the same for both instruments so that the shapes can be compared.

    The scale depends on the ES: one exceptional day would squeeze all the others.
    """
    worst = max(result.metrics[i.symbol].expected_shortfall for i in result.series[:2]) * 100
    limit = max(math.ceil(worst * 1.6), 2)
    width = 0.5 if limit <= 8 else 1
    return np.arange(-limit, limit + width, width)


def _normal_days(values: pd.Series, x: np.ndarray, width: float) -> np.ndarray:
    """Days expected in a bin of this width if the returns followed a normal law."""
    mean, deviation = values.mean(), values.std()
    density = np.exp(-(((x - mean) / deviation) ** 2) / 2) / (deviation * math.sqrt(2 * math.pi))
    return len(values) * width * density


def distribution_chart(result: Comparison, item: Instrument) -> go.Figure:
    """Histogram of the daily returns over one year, with VaR, ES and the normal law."""
    returns = result.year_returns() * 100
    edges = distribution_bins(result)
    limit, width = edges[-1], edges[1] - edges[0]
    curve = np.linspace(-limit, limit, 201)

    def count(values: pd.Series) -> np.ndarray:
        """Days per bin. Days outside the scale go to the first or the last bin."""
        return np.histogram(values.clip(-limit, limit), edges)[0]

    names = [f"{a:g}% to {b:g}%" for a, b in itertools.pairwise(edges)]
    names[0], names[-1] = f"below {edges[1]:g}%", f"above {edges[-2]:g}%"
    names = [name.replace("-", "\u2212") for name in names]

    values, metrics = returns[item.symbol], result.metrics[item.symbol]
    risk, shortfall = metrics.value_at_risk * 100, metrics.expected_shortfall * 100
    tail = -values >= risk
    figure = go.Figure()
    color = theme.SERIES[result.series.index(item)]
    for days, name, fill, opacity in (
        (values[tail], "tail", theme.DOWN, 1),
        (values[~tail], "other days", color, 0.5),
    ):
        figure.add_bar(
            x=(edges[:-1] + edges[1:]) / 2,
            y=count(days),
            width=width * 0.9,
            name=name,
            customdata=names,
            marker={"color": fill, "opacity": opacity, "line": {"width": 0}},
            hovertemplate="Return %{customdata}<br>%{y} days<extra></extra>",
        )
    figure.add_scatter(
        x=curve,
        y=_normal_days(values, curve, width),
        name="normal law",
        mode="lines",
        line={"color": theme.INK, "width": 1.5, "dash": "dash"},
        hoverinfo="skip",
    )
    # Both labels are on the left of their line, at different heights: they never overlap.
    for label, value, top in (("VaR", risk, 0.98), ("ES", shortfall, 0.84)):
        figure.add_shape(
            type="line",
            x0=-value,
            x1=-value,
            y0=0,
            y1=top,
            yref="paper",
            line={"color": theme.DOWN, "width": 1.5},
        )
        figure.add_annotation(
            x=-value,
            y=top,
            yref="paper",
            yanchor="top",
            xanchor="right",
            text=f"{label} {value:.1f}%",
            showarrow=False,
            font={"color": theme.DOWN, "size": 13, "weight": 600},
        )

    _style(figure, 300)
    highest = max(
        max(count(returns[i.symbol]).max(), _normal_days(returns[i.symbol], curve, width).max())
        for i in result.series[:2]
    )
    figure.update_layout(barmode="stack", hovermode="closest", margin_r=52)
    figure.update_xaxes(range=[-limit, limit], ticksuffix="%", showspikes=False)
    return figure.update_yaxes(range=[0, highest * 1.08], nticks=6, title="Days")
