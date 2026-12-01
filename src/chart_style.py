"""House chart style (CLAUDE.md 8), from (+234) Money Matters' palette.

White background, navy text #0F1E33, light grey y-gridlines only, orange #D9822B for
the highlight. Categorical series (at most three: the channels) use blue, orange and
aqua, validated with the dataviz palette checker (all pairs pass CVD and normal-vision
checks; orange and aqua are below 3:1 contrast on white, so every chart carries direct
labels and a CSV of its numbers beside the PNG).

    from src.chart_style import base_layout, save, NAVY, ORANGE
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

ROOT = Path(__file__).resolve().parents[1]
EXPORTS = ROOT / "exports"

NAVY = "#0F1E33"          # text, and the single-hue series
BLUE = "#2A6FDB"
ORANGE = "#D9822B"        # highlight
AQUA = "#00b894"
GREY = "#9AA3AE"          # muted marks, reference lines
GRID = "#E6E9ED"
TEXT_2 = "#5B6573"        # subtitles, source line
CHANNEL = {"TikTok": BLUE, "YouTube": ORANGE, "Reddit": AQUA}   # fixed order, never cycled
FONT = "Arial"
WIDTH = 1600

SOCIAL = "Source: public posts on TikTok, YouTube and Reddit via Scrape Atlas"
CBN = "CBN (official exchange rate, NBS inflation via CBN), reused from (+234) Money Matters"
BYLINE = "Analysis: Freedom Oboh"


def source_line(economy: str | None = None, social: bool = True) -> str:
    parts = ([SOCIAL] if social else []) + (economy.split('; ') if economy else [])
    return "<br>".join(parts) + " · " + BYLINE


def base_layout(fig: go.Figure, title: str, subtitle: str, source: str, n: str | None = None,
                height: int = 900) -> go.Figure:
    """Title states the finding; subtitle gives the measure; n and source sit at the foot."""
    foot = (f"{n}<br>" if n else "") + source
    import textwrap
    title_lines = textwrap.wrap(title, 78)
    sub_lines = textwrap.wrap(subtitle, 135)
    title = "<br>".join(title_lines)
    subtitle = "<br>".join(sub_lines)
    top = 120 + 40 * len(title_lines) + 26 * len(sub_lines)
    fig.update_layout(
        template="none", paper_bgcolor="white", plot_bgcolor="white",
        font=dict(family=FONT, size=22, color=NAVY), width=WIDTH, height=height,
        title=dict(text=f"<b>{title}</b><br><span style='font-size:20px;color:{TEXT_2}'>{subtitle}</span>",
                   x=0.03, xanchor="left", y=1, yanchor="top", yref="container", pad=dict(t=30), font=dict(size=32)),
        margin=dict(l=110, r=70, t=top + 85, b=175),
        legend=dict(orientation="h", x=0.03, xref="container", y=1 - (top + 15) / height, yref="container", xanchor="left", yanchor="top", font=dict(size=19, color=NAVY), itemwidth=40, traceorder="normal"),
        showlegend=True,
    )
    fig.update_xaxes(showgrid=False, showline=True, linecolor=GREY, ticks="outside", tickcolor=GREY,
                     tickfont=dict(size=20, color=TEXT_2))
    fig.update_yaxes(showgrid=True, gridcolor=GRID, zeroline=False, showline=False,
                     tickfont=dict(size=20, color=TEXT_2), title_font=dict(size=20, color=TEXT_2))
    fig.add_annotation(text=foot, xref="paper", yref="paper", x=0, y=0, yshift=-62, xanchor="left", yanchor="top",
                       showarrow=False, font=dict(size=17, color=TEXT_2), align="left")
    return fig


def legend_key(fig: go.Figure, label: str, color: str, kind: str = "square", dash: str = "solid") -> go.Figure:
    """A legend entry with no data: says what a colour, line or marker means."""
    if kind == "line":
        tr = go.Scatter(x=[None], y=[None], mode="lines", name=label, line=dict(color=color, width=3, dash=dash))
    elif kind == "dot":
        tr = go.Scatter(x=[None], y=[None], mode="markers", name=label, marker=dict(color=color, size=14))
    else:
        tr = go.Scatter(x=[None], y=[None], mode="markers", name=label,
                        marker=dict(color=color, size=18, symbol="square"))
    fig.add_trace(tr)
    return fig


def show_legend(fig: go.Figure) -> go.Figure:
    """Legend on, data traces hidden from it unless they were named on purpose."""
    for tr in fig.data:
        if tr.x is not None and len(tr.x) == 1 and tr.x[0] is None:
            tr.showlegend = True
        elif tr.showlegend is None:
            tr.showlegend = False
    fig.update_layout(showlegend=True)
    return fig


def save(fig: go.Figure, name: str, table: pd.DataFrame) -> Path:
    """PNG at 1600 px wide plus the numbers behind it as CSV (the table view)."""
    EXPORTS.mkdir(exist_ok=True)
    png = EXPORTS / f"{name}.png"
    fig.write_image(png, width=WIDTH, height=fig.layout.height or 900, scale=1)
    table.to_csv(EXPORTS / f"{name}.csv", index=False)
    return png
