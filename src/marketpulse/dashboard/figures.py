"""Plotly figures. Each function turns a comparison into one chart."""

import math

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from marketpulse import analytics
from marketpulse.comparison import Comparison
from marketpulse.config import BASE
from marketpulse.dashboard import theme

LABEL_MARGIN = 104
MIN_ROLLING_POINTS = 5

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


def _style(figure: go.Figure, height: int, *, right: int = LABEL_MARGIN) -> go.Figure:
    figure.update_layout(
        height=height,
        margin={"l": 44, "r": right, "t": 12, "b": 32},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": theme.BODY_FONT, "size": 13, "color": theme.MUTED},
        hoverlabel={
            "bgcolor": theme.RAISED,
            "bordercolor": theme.LINE,
            "font": {"family": theme.BODY_FONT, "size": 14, "color": theme.TEXT},
        },
        hovermode="x unified",
        showlegend=False,
        dragmode=False,
    )
    figure.update_xaxes(
        showgrid=False, zeroline=False, fixedrange=True, hoverformat="%a %d %b %Y", nticks=6
    )
    figure.update_yaxes(gridcolor=theme.LINE, zeroline=False, fixedrange=True, nticks=6)
    return figure


def _lines(
    result: Comparison, table: pd.DataFrame, pattern: str, height: int, scale: float = 1
) -> go.Figure:
    """Three lines, each one named at its right end instead of in a separate legend."""
    figure = go.Figure()
    values = table * scale
    low, high = values.min().min(), values.max().max()
    padding = (high - low) * 0.06 or 1
    low, high = low - padding, high + padding
    ends = [float(values[item.symbol].iloc[-1]) for item in result.series]
    labels = spread(ends, gap=(high - low) * 20 / (height - 44))

    # The index is drawn first so that the two instruments stay on top.
    for item, color in reversed(list(zip(result.series, theme.SERIES, strict=True))):
        figure.add_scatter(
            x=values.index,
            y=values[item.symbol],
            name=item.short,
            mode="lines",
            line={"color": color, "width": 2 if item == result.index else 2.5},
            hovertemplate=f"%{{y:{pattern}}}",
        )
    for item, color, end, label in zip(result.series, theme.SERIES, ends, labels, strict=True):
        figure.add_scatter(
            x=[values.index[-1]],
            y=[end],
            mode="markers",
            marker={"color": color, "size": 9},
            hoverinfo="skip",
            cliponaxis=False,
        )
        figure.add_annotation(
            x=1,
            xref="paper",
            y=label,
            text=item.short,
            showarrow=False,
            xanchor="left",
            xshift=12,
            font={"color": theme.TEXT, "size": 14},
        )
    _style(figure, height)
    figure.update_xaxes(range=[values.index[0], values.index[-1]], **DATE_TICKS)
    return figure.update_yaxes(range=[low, high])


def performance_chart(result: Comparison) -> go.Figure:
    """Base 100 lines of the two instruments and the index."""
    figure = _lines(result, analytics.rebase(result.prices), ".1f", 360)
    return figure.add_hline(y=BASE, line={"color": theme.MUTED, "width": 1, "dash": "dot"})


def pulse_data(result: Comparison) -> tuple[pd.DataFrame, int]:
    """Daily gaps in points, and the height at which bars are cut.

    One exceptional day would flatten every other bar, so the scale covers 98% of them.
    """
    returns = analytics.daily_returns(result.prices)
    excess = analytics.excess_returns(returns, result.index.symbol) * 100
    return excess, max(math.ceil(excess.abs().stack().quantile(0.98)), 1)


def pulse_chart(result: Comparison) -> go.Figure:
    """Daily return of each instrument minus the index: one bar per day."""
    excess, limit = pulse_data(result)
    figure = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08)
    pairs = zip((result.first, result.second), theme.SERIES, strict=False)
    for row, (item, color) in enumerate(pairs, start=1):
        values = excess[item.symbol]
        figure.add_bar(
            x=values.index,
            y=values,
            name=item.short,
            marker={"color": color, "opacity": [1 if v >= 0 else 0.55 for v in values]},
            marker_line_width=0,
            hovertemplate="%{y:+.1f} points against the index",
            row=row,
            col=1,
        )
        figure.add_annotation(
            x=1,
            xref="paper",
            y=0,
            yref=f"y{row if row > 1 else ''}",
            text=item.short,
            showarrow=False,
            xanchor="left",
            xshift=12,
            font={"color": theme.TEXT, "size": 14},
        )
    _style(figure, 190)
    figure.update_layout(bargap=0.25)
    figure.update_xaxes(range=[result.prices.index[0], result.prices.index[-1]], **DATE_TICKS)
    figure.update_yaxes(range=[-limit, limit], showgrid=False, showticklabels=False, zeroline=True)
    return figure.update_yaxes(zerolinecolor=theme.LINE)


def drawdown_chart(result: Comparison) -> go.Figure:
    """Distance from the previous peak."""
    figure = _lines(result, analytics.drawdown(result.prices), ".1f", 300, scale=100)
    return figure.update_yaxes(ticksuffix="%")


def volatility_chart(result: Comparison) -> go.Figure | None:
    """Volatility over a moving month, or None when the period is too short."""
    table = analytics.rolling_volatility(analytics.daily_returns(result.prices))
    if len(table) < MIN_ROLLING_POINTS:
        return None
    return _lines(result, table, ".1f", 300, scale=100).update_yaxes(ticksuffix="%")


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
            textfont={"color": theme.TEXT, "size": 14},
            marker={"color": color, "size": 16},
            cliponaxis=False,
            hovertemplate="Volatility %{x:.1f}%<br>Performance %{y:+.1f}%",
        )
    _style(figure, 400, right=24)
    points = result.metrics.values()
    highest = max(m.performance for m in points) * 100
    lowest = min(m.performance for m in points) * 100
    margin = max((highest - lowest) * 0.25, 2)
    figure.update_layout(hovermode="closest", margin_b=48, margin_l=56)
    figure.update_xaxes(
        title="Annual volatility",
        ticksuffix="%",
        showgrid=True,
        gridcolor=theme.LINE,
        range=[0, max(m.volatility for m in points) * 115],
        hoverformat=".1f",
    )
    return figure.update_yaxes(
        title="Performance", ticksuffix="%", range=[lowest - margin, highest + margin]
    )
