"""Shared look: neutral dark surfaces, one accent, status color on small marks only."""
from __future__ import annotations

from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from engine.explain import Explanation
from engine.rules import Flag, fmt

COLORS = {
    "page": "#0a0a0a",
    "tile": "#171717",
    "hover": "#262626",
    "text": "#fafafa",
    "muted": "#a1a1a1",
    "border": "rgba(255,255,255,.1)",
    "accent": "#3b82f6",
    "green": "#22c55e",
    "baseline": "#525252",
    "high": "#ef4444",
    "medium": "#f59e0b",
    "watch": "#a1a1a1",
}
SEVERITY_WORDS = {"high": "Action needed", "medium": "Heads up", "watch": "Watch"}
ILLUSTRATIVE = "Illustrative data"

CSS = """
<style>
  .stApp { background: #0a0a0a; }
  .block-container { padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1180px; }
  [data-testid="stSidebar"] { background: #0a0a0a; border-right: 1px solid rgba(255,255,255,.1); }
  [data-testid="stHeader"] { background: transparent; }
  h1 { font-size: 1.7rem !important; font-weight: 600 !important; letter-spacing: -.01em; padding-bottom: .2rem !important; }
  h2 { font-size: 1.15rem !important; font-weight: 600 !important; padding-top: 1.2rem !important; }
  h3 { font-size: 1rem !important; font-weight: 600 !important; }
  h4 { font-size: .95rem !important; font-weight: 600 !important; padding: .6rem 0 .2rem !important; }

  /* Tiles: one fill, a 1px border, one radius. */
  [data-testid="stVerticalBlockBorderWrapper"] {
    background: #171717; border: 1px solid rgba(255,255,255,.1) !important; border-radius: 10px;
  }
  .fd-tile { background: #171717; border: 1px solid rgba(255,255,255,.1); border-radius: 10px; padding: 16px 18px; }
  .fd-tile + .fd-tile { margin-top: 12px; }
  .fd-sub { color: #a1a1a1; font-size: .92rem; margin: -.2rem 0 1rem; }
  .fd-fig-label { color: #a1a1a1; font-size: .82rem; }
  .fd-fig-value { color: #fafafa; font-size: 2.75rem; font-weight: 600; letter-spacing: -.02em; line-height: 1.15;
    font-variant-numeric: tabular-nums; }
  .fd-fig-value.small { font-size: 1.6rem; }
  .fd-fig-sub { color: #a1a1a1; font-size: .82rem; font-variant-numeric: tabular-nums; }
  .fd-badge { display: inline-flex; align-items: center; gap: 6px; height: 22px; padding: 0 8px; border-radius: 6px;
    border: 1px solid rgba(255,255,255,.1); font-size: .74rem; color: #fafafa; white-space: nowrap;
    transition: background-color 120ms ease; }
  .fd-badge:hover { background: #262626; }
  .fd-dot { flex: none; width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
  .fd-flag-head { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 6px; }
  .fd-flag-title { font-weight: 600; font-size: 1rem; color: #fafafa; }
  .fd-flag-nums { font-size: .9rem; color: #fafafa; font-variant-numeric: tabular-nums; margin-bottom: 6px; }
  .fd-flag-text { font-size: .9rem; color: #e5e5e5; line-height: 1.5; }
  .fd-flag-meta { font-size: .78rem; color: #a1a1a1; margin-top: 8px; overflow-wrap: anywhere; }
  .fd-steps { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
  .fd-step-n { color: #a1a1a1; font-size: .78rem; }
  .fd-step-t { font-weight: 600; margin: 2px 0; }
  .fd-note { color: #a1a1a1; font-size: .8rem; }
  .fd-table-wrap { overflow-x: auto; }
  a { color: #fafafa; }
  .stButton > button, .stDownloadButton > button { border-radius: 8px; border: 1px solid rgba(255,255,255,.18);
    background: transparent; transition: background-color 120ms ease; }
  .stButton > button:hover, .stDownloadButton > button:hover { background: #262626; border-color: rgba(255,255,255,.3);
    color: #fafafa; }

  @media (max-width: 640px) {
    .block-container { padding-left: 1rem; padding-right: 1rem; }
    .fd-fig-value { font-size: 2.1rem; }
    .fd-steps { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  }
  @media (prefers-reduced-motion: reduce) {
    * { transition: none !important; animation: none !important; }
  }
</style>
"""


def apply_theme() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def page_header(title: str, subtitle: str = "") -> None:
    st.title(title)
    if subtitle:
        html(f'<div class="fd-sub">{escape(subtitle)}</div>')


def badge(text: str, dot: str | None = None) -> str:
    mark = f'<span class="fd-dot" style="background:{dot}"></span>' if dot else ""
    return f'<span class="fd-badge">{mark}{escape(text)}</span>'


def big_figure_html(label: str, value: str, sub: str = "", small: bool = False) -> str:
    size = " small" if small else ""
    return (
        f'<div class="fd-fig-label">{escape(label)}</div>'
        f'<div class="fd-fig-value{size}">{escape(value)}</div>'
        f'<div class="fd-fig-sub">{escape(sub)}</div>'
    )


def big_figure(label: str, value: str, sub: str = "", small: bool = False) -> None:
    html(big_figure_html(label, value, sub, small))


def tile(body_html: str) -> None:
    html(f'<div class="fd-tile">{body_html}</div>')


def note(text: str) -> None:
    html(f'<div class="fd-note">{escape(text)}</div>')


def axis_format(unit: str) -> dict:
    if unit == "pct":
        return {"tickformat": ".0%"}
    if unit == "usd":
        return {"tickprefix": "$", "tickformat": "~s"}
    if unit == "ratio":
        return {"ticksuffix": "x", "tickformat": ".1f"}
    return {}


def style_fig(fig: go.Figure, title: str = "", height: int = 300, unit: str | None = None) -> go.Figure:
    fig.update_layout(
        title={"text": title, "font": {"size": 14, "color": COLORS["text"]}, "x": 0, "xanchor": "left",
               "y": 1, "yref": "container", "yanchor": "top", "pad": {"t": 10, "l": 8}},
        height=height,
        margin={"l": 8, "r": 8, "t": (44 if title else 12) + (26 if len(fig.data) > 1 else 0), "b": 52},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": COLORS["muted"], "size": 12},
        showlegend=len(fig.data) > 1,
        legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0, "xanchor": "left",
                "bgcolor": "rgba(0,0,0,0)", "font": {"size": 11}},
        hovermode="x unified",
        hoverlabel={"bgcolor": COLORS["tile"], "bordercolor": COLORS["hover"], "font": {"color": COLORS["text"]}},
        bargap=0.35,
    )
    fig.update_xaxes(showgrid=False, linecolor=COLORS["hover"], tickcolor=COLORS["hover"], automargin=True,
                     tickangle=0, nticks=5, tickformat="%b %y")
    fig.update_yaxes(gridcolor=COLORS["hover"], zeroline=False, automargin=True, **(axis_format(unit) if unit else {}))
    fig.add_annotation(text=ILLUSTRATIVE, xref="paper", yref="paper", x=1, y=0, xanchor="right", yanchor="top",
                       yshift=-36, showarrow=False, font={"size": 10, "color": COLORS["baseline"]})
    return fig


def show_fig(fig: go.Figure, key: str | None = None) -> None:
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False}, key=key)


def flag_chart(flag: Flag, height: int = 210) -> go.Figure:
    """The flag's recent history, its limit, and where it is heading."""
    points = [(pd.Timestamp(row["period"]), row["value"]) for row in flag.evidence_rows
              if isinstance(row.get("value"), (int, float))]
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=[p[0] for p in points], y=[p[1] for p in points], name="Actual", mode="lines+markers",
        line={"color": COLORS["accent"], "width": 2}, marker={"size": 5},
    ))
    if flag.kind == "forecast" and flag.date_expected and points:
        fig.add_trace(go.Scatter(
            x=[points[-1][0], pd.Timestamp(flag.date_expected)], y=[points[-1][1], flag.threshold],
            name="At this rate", mode="lines", line={"color": COLORS["accent"], "width": 2, "dash": "dot"},
        ))
    fig.add_hline(y=flag.threshold, line={"color": COLORS["baseline"], "width": 1, "dash": "dash"})
    fig.add_annotation(text=f"Limit {fmt(flag.threshold, flag.unit)}", xref="paper", x=0, xanchor="left",
                       y=flag.threshold, yanchor="bottom", showarrow=False,
                       font={"size": 10, "color": COLORS["muted"]})
    style_fig(fig, height=height, unit=flag.unit)
    fig.update_layout(showlegend=False, margin={"l": 8, "r": 8, "t": 8, "b": 52})
    fig.update_xaxes(nticks=4)
    return fig


def flag_text_html(flag: Flag, exp: Explanation) -> str:
    actual, limit = fmt(flag.actual, flag.unit), fmt(flag.threshold, flag.unit)
    if flag.kind == "forecast":
        numbers = (f"Now {actual} · limit {limit} · expected around "
                   f"{flag.date_expected:%b} {flag.date_expected.day}, {flag.date_expected.year}")
    else:
        numbers = f"{actual} against a {limit} limit"
    return (
        '<div class="fd-flag-head">'
        f'{badge(SEVERITY_WORDS[flag.severity], COLORS[flag.severity])}'
        f'<span class="fd-flag-title">{escape(flag.label)} · {escape(flag.entity)}</span></div>'
        f'<div class="fd-flag-nums">{escape(numbers)}</div>'
        f'<div class="fd-flag-text">{escape(exp.text).replace(chr(10), "<br>")}</div>'
        f'<div class="fd-flag-meta">Owner {escape(exp.owner)} · Suggested: {escape(exp.action)}<br>'
        f'{escape(exp.source_label)}</div>'
    )


def flag_row(flag: Flag, exp: Explanation) -> None:
    with st.container(border=True):
        left, right = st.columns([3, 2], gap="medium")
        with left:
            html(flag_text_html(flag, exp))
        with right:
            show_fig(flag_chart(flag), key=f"flag-chart-{flag.id}")
