"""Plotly figures. Each function turns a comparison into one chart."""

import math

import pandas as pd
import plotly.graph_objects as go

from marketpulse import analytics
from marketpulse.comparison import Comparison
from marketpulse.config import BASE
from marketpulse.dashboard import theme

# Room for the price axis and the value tags on its right side.
AXIS_MARGIN = 98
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
    for item, color, end, tag in zip(result.series, theme.SERIES, ends, tags, strict=True):
        figure.add_annotation(
            x=1,
            xref="paper",
            y=tag,
            text=f"{item.short} {end:.1f}{suffix}".replace("-", "\u2212"),
            showarrow=False,
            xanchor="left",
            bgcolor=color,
            borderpad=3,
            xshift=3,
            font={"color": theme.PAGE, "size": 12, "weight": 500},
        )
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


def performance_chart(result: Comparison) -> go.Figure:
    """Base 100 lines, with one pane per instrument for its daily gap with the index.

    The three parts share one time axis, so the crosshair reads the same day everywhere.
    """
    figure = go.Figure()
    height, main_share = 560, 0.7
    limits = _add_lines(
        figure, result, analytics.rebase(result.prices), int((height - 36) * main_share)
    )
    gaps, limit = pulse_data(result)
    for axis, item in (("y2", result.first), ("y3", result.second)):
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
        figure.add_annotation(
            text=f"{item.short} less {result.index.short}, daily, in points (cut at {limit})",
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
        # The line that separates this pane from the one above.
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
    figure.add_hline(y=BASE, line={"color": theme.STRONG, "width": 1})
    pane = {"range": [-limit, limit * 1.9], "tickvals": [-limit, 0, limit], "showgrid": False}
    figure.update_layout(
        yaxis={"domain": [1 - main_share, 1], "range": limits},
        yaxis2={"domain": [0.15, 0.3], **pane},
        yaxis3={"domain": [0, 0.15], **pane},
        hoversubplots="axis",
        bargap=0.3,
    )
    _style(figure, height)
    figure.update_xaxes(
        anchor="y3", range=[result.prices.index[0], result.prices.index[-1]], **DATE_TICKS
    )
    for axis in (figure.layout.yaxis2, figure.layout.yaxis3):
        axis.update(zeroline=True, zerolinecolor=theme.STRONG, ticksuffix="")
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
