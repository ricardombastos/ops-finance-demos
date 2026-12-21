"""Shared look: one flat surface, quiet chrome, full contrast kept for the numbers.

Rules this file holds to (from the house taste rules and the Vector design system):
- Neutral grays only. One calm blue for data and what is calculated, one brick for what is
  past a limit. No green, no amber. Color never carries meaning alone: a word sits beside it.
- Lines only where they show structure. No box around every block.
- Figures are static and tabular, and figures in one group share one size.
- What is calculated is blue ink. What is an assumption you can move has a gray fill.
"""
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
    "faint": "#737373",
    "border": "rgba(255,255,255,.1)",
    "line": "rgba(255,255,255,.08)",
    "accent": "#8db6de",
    "brick": "#e5938c",
    "baseline": "#525252",
}
ILLUSTRATIVE = "Illustrative data"
FONT = "Geist, -apple-system, 'Segoe UI', sans-serif"
KIND_WORDS = {"now": "Past limit", "forecast": "At this rate"}
NUMBER_WORDS = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve"]

CSS = """
<style>
  @import url('https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600&family=Instrument+Sans:wght@500;600&display=swap');

  html, body, .stApp, .stApp p, .stApp li, .stApp label, .stApp button, .stApp input, .stApp textarea {
    font-family: Geist, -apple-system, 'Segoe UI', sans-serif; font-variant-numeric: tabular-nums;
  }
  .stApp { background: #0a0a0a; color: #fafafa; }
  .block-container { padding-top: 4.2rem; padding-bottom: 4rem; max-width: 1040px; }
  [data-testid="stHeader"] { background: rgba(10,10,10,.92); border-bottom: 1px solid rgba(255,255,255,.08); }
  [data-testid="stSidebar"] { background: #0a0a0a; border-right: 1px solid rgba(255,255,255,.08); }
  [data-testid="stDecoration"], [data-testid="stStatusWidget"] { display: none; }

  /* Type: titles in Instrument Sans, six sizes, sentence case. */
  h1, h2, h3, h4, .fd-headline, .fd-fig-value, .fd-brand { font-family: 'Instrument Sans', Geist, sans-serif !important; }
  h1 { font-size: 24px !important; font-weight: 600 !important; letter-spacing: -.01em; padding: 0 0 4px !important; }
  h2 { font-size: 14px !important; font-weight: 600 !important; padding: 0 !important; margin: 0 !important; }
  h3 { font-size: 16px !important; font-weight: 600 !important; padding: 12px 0 4px !important; }
  h4 { font-size: 14px !important; font-weight: 600 !important; padding: 12px 0 2px !important; }
  [data-testid="stHeadingWithActionElements"] a, [data-testid="stHeaderActionElements"] { display: none !important; }
  .stApp p, .stApp li { font-size: 14px; line-height: 1.55; }

  /* Top strip: what this is, as of when, on what data. */
  .fd-strip { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 12px; font-size: 13px; color: #a1a1a1; }
  .fd-brand { color: #fafafa; font-weight: 600; font-size: 14px; }
  .fd-sep { color: #525252; }

  .fd-eyebrow { color: #a1a1a1; font-size: 13px; margin-bottom: 8px; }
  .fd-headline { font-size: 30px; line-height: 1.2; font-weight: 600; letter-spacing: -.015em; color: #fafafa;
    max-width: 22ch; margin: 0 0 4px; }
  .fd-sub { color: #a1a1a1; font-size: 14px; margin: 0 0 8px; max-width: 72ch; }
  .fd-note { color: #737373; font-size: 12px; line-height: 1.5; max-width: 72ch; }

  /* A section is a thin line and a small title. No box. */
  .fd-section { display: flex; align-items: baseline; justify-content: space-between; gap: 16px;
    border-top: 1px solid rgba(255,255,255,.08); padding-top: 16px; margin-top: 32px; margin-bottom: 8px; }
  .fd-section-title { font-family: 'Instrument Sans', Geist, sans-serif; font-size: 14px; font-weight: 600; color: #fafafa; }
  .fd-section-note { color: #737373; font-size: 12px; text-align: right; }

  /* Key figures: one strip, one size. */
  .fd-figs { display: grid; grid-template-columns: repeat(auto-fit, minmax(124px, 1fr)); gap: 16px 24px; padding: 8px 0 20px; }
  .fd-fig-label { color: #a1a1a1; font-size: 12px; }
  .fd-fig-value { color: #fafafa; font-size: 24px; font-weight: 600; letter-spacing: -.01em; line-height: 1.3; }
  .fd-fig-sub { color: #737373; font-size: 12px; }

  /* Provenance: calculated is blue ink, an assumption has a gray fill. */
  .ink-modeled { color: #8db6de; }
  .ink-assumed { background: #262626; border-radius: 4px; padding: 0 4px; }
  .fd-legend { color: #737373; font-size: 12px; display: flex; flex-wrap: wrap; gap: 4px 16px; }

  /* Flags: rows, not cards. */
  .fd-rows { border-top: 1px solid rgba(255,255,255,.08); margin-top: 16px; }
  .fd-row { display: grid; grid-template-columns: 104px minmax(0, 1fr) 168px 124px; gap: 16px; align-items: center;
    padding: 14px 0; border-bottom: 1px solid rgba(255,255,255,.08); transition: background-color 120ms ease; }
  .fd-row:hover { background: rgba(255,255,255,.02); }
  .fd-state { display: flex; align-items: center; gap: 8px; font-size: 12px; color: #fafafa; white-space: nowrap; }
  .fd-dot { flex: none; width: 8px; height: 8px; border-radius: 50%; display: inline-block; box-sizing: border-box; }
  .fd-dot.now { background: #e5938c; }
  .fd-dot.forecast { border: 1.5px solid #8db6de; }
  .fd-row-title { font-size: 14px; font-weight: 600; color: #fafafa; }
  .fd-row-title span { color: #a1a1a1; font-weight: 400; }
  .fd-row-text { font-size: 13px; color: #d4d4d4; line-height: 1.5; margin-top: 2px; }
  .fd-row-meta { font-size: 12px; color: #737373; margin-top: 4px; overflow-wrap: anywhere; }
  .fd-row-nums { text-align: right; font-size: 13px; color: #a1a1a1; line-height: 1.5; }
  .fd-row-nums b { display: block; font-family: 'Instrument Sans', Geist, sans-serif; font-size: 20px; font-weight: 600; color: #fafafa; }
  .fd-row-nums b.over { color: #e5938c; }
  .fd-rows-foot { color: #737373; font-size: 12px; padding-top: 8px; }
  .fd-empty { color: #a1a1a1; font-size: 14px; padding: 16px 0; }

  /* Tables: numbers right, labels left, row lines only. */
  .fd-table-wrap { overflow-x: auto; }
  .fd-table { border-collapse: collapse; width: 100%; font-size: 13px; }
  .fd-table th { text-align: right; font-weight: 500; color: #a1a1a1; padding: 6px 12px 6px 0; white-space: nowrap;
    border-bottom: 1px solid rgba(255,255,255,.1); }
  .fd-table td { text-align: right; padding: 7px 12px 7px 0; border-bottom: 1px solid rgba(255,255,255,.06); white-space: nowrap; }
  .fd-table th:first-child, .fd-table td:first-child { text-align: left; color: #a1a1a1; }
  .fd-table tr:hover td { background: rgba(255,255,255,.02); }

  /* Research notes. */
  .fd-fact { display: grid; grid-template-columns: 84px minmax(0, 1fr); gap: 16px; padding: 12px 0;
    border-bottom: 1px solid rgba(255,255,255,.06); }
  .fd-kind { font-size: 12px; color: #a1a1a1; padding-top: 2px; }
  .fd-steps { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px 32px; padding: 8px 0; }
  .fd-step-n { color: #737373; font-size: 12px; }
  .fd-step-t { font-weight: 600; font-size: 14px; }
  .fd-verdict { display: inline-flex; align-items: center; gap: 8px; font-size: 13px; color: #fafafa; margin-bottom: 4px; }

  /* Streamlit controls, made plain. Buttons are ink, not color. */
  [data-testid="stVerticalBlockBorderWrapper"] { border-color: rgba(255,255,255,.1) !important; border-radius: 8px; }
  .stButton > button, .stDownloadButton > button, [data-testid="stPopover"] button {
    border-radius: 8px; border: 1px solid rgba(255,255,255,.14); background: transparent; color: #fafafa;
    font-size: 13px; min-height: 32px; padding: 2px 12px; transition: background-color 120ms ease; }
  .stButton > button:hover, .stDownloadButton > button:hover, [data-testid="stPopover"] button:hover {
    background: #262626; border-color: rgba(255,255,255,.24); color: #fafafa; }
  .stButton > button[kind="primary"] { background: #fafafa; color: #0a0a0a; border-color: #fafafa; }
  .stButton > button[kind="primary"]:hover { background: #e5e5e5; color: #0a0a0a; }
  [data-testid="stExpander"] details { border: 0; border-bottom: 1px solid rgba(255,255,255,.06); border-radius: 0; }
  [data-testid="stExpander"] summary { padding-left: 0; font-size: 13px; color: #a1a1a1; }
  [data-testid="stWidgetLabel"] p { font-size: 12px !important; color: #a1a1a1; }
  [data-testid="stSlider"] [data-testid="stSliderThumbValue"] { font-size: 12px; color: #fafafa; }
  [data-testid="stCaptionContainer"] p { font-size: 12px !important; color: #737373; }
  .stApp a, .stApp a:visited { color: #fafafa !important; text-underline-offset: 3px; }

  @media (max-width: 720px) {
    .block-container { padding-left: 1rem; padding-right: 1rem; }
    .fd-headline { font-size: 24px; }
    .fd-row { grid-template-columns: minmax(0, 1fr) auto; gap: 8px 12px; }
    .fd-row .fd-state { grid-column: 1 / -1; }
    .fd-row .fd-spark { display: none; }
    .fd-steps { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .fd-fact { grid-template-columns: minmax(0, 1fr); gap: 2px; }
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


# ---------- text blocks ----------

def strip_html(brand: str, parts: list[str]) -> str:
    rest = "".join(f'<span class="fd-sep">/</span><span>{escape(part)}</span>' for part in parts if part)
    return f'<div class="fd-strip"><span class="fd-brand">{escape(brand)}</span>{rest}</div>'


def page_header(title: str, subtitle: str = "") -> None:
    st.title(title)
    if subtitle:
        html(f'<div class="fd-sub">{escape(subtitle)}</div>')


def section(title: str, note: str = "") -> None:
    html(f'<div class="fd-section"><span class="fd-section-title">{escape(title)}</span>'
         f'<span class="fd-section-note">{escape(note)}</span></div>')


def note(text: str) -> None:
    html(f'<div class="fd-note">{escape(text)}</div>')


def legend() -> None:
    html('<div class="fd-legend"><span><span class="ink-modeled">Blue</span> figures are calculated, not reported.</span></div>')


def headline(flags: list[Flag]) -> str:
    """The answer first, in words."""
    def count(n: int) -> str:
        return NUMBER_WORDS[n] if n < len(NUMBER_WORDS) else str(n)

    now = sum(1 for flag in flags if flag.kind == "now")
    ahead = sum(1 for flag in flags if flag.kind == "forecast")
    if not now and not ahead:
        return "Nothing is past a limit, and nothing is on pace to be."
    first = f"{count(now)} limit{' is' if now <= 1 else 's are'} breached."
    if not ahead:
        return first
    return f"{first} {count(ahead)}{' more' if now else ''} will be at this rate."


# ---------- figures ----------

def big_figure_html(label: str, value: str, sub: str = "", ink: str = "") -> str:
    ink_class = f" ink-{ink}" if ink else ""
    return (
        f'<div><div class="fd-fig-label">{escape(label)}</div>'
        f'<div class="fd-fig-value{ink_class}">{escape(value)}</div>'
        f'<div class="fd-fig-sub">{escape(sub)}</div></div>'
    )


def figures_html(items: list[tuple]) -> str:
    """items: (label, value, sub) or (label, value, sub, ink). One strip, one size."""
    return '<div class="fd-figs">' + "".join(big_figure_html(*item) for item in items) + "</div>"


def figures(items: list[tuple]) -> None:
    html(figures_html(items))


def big_figure(label: str, value: str, sub: str = "", ink: str = "") -> None:
    html(big_figure_html(label, value, sub, ink))


# ---------- flags ----------

def sparkline_svg(flag: Flag, width: int = 168, height: int = 40) -> str:
    """Recent history, the limit, and the dotted path to it."""
    values = [float(row["value"]) for row in flag.evidence_rows if isinstance(row.get("value"), (int, float))]
    if not values:
        return ""
    ahead = flag.kind == "forecast"
    low, high = min(values + [flag.threshold]), max(values + [flag.threshold])
    span = (high - low) or 1.0
    history_width = width * (0.68 if ahead else 1.0) - 4

    def y(value: float) -> float:
        return round(height - 5 - (value - low) / span * (height - 10), 1)

    step = history_width / max(len(values) - 1, 1)
    points = [(round(2 + index * step, 1), y(value)) for index, value in enumerate(values)]
    color = COLORS["brick"] if flag.kind == "now" else COLORS["accent"]
    parts = [
        f'<svg class="fd-spark" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="{escape(flag.label)} for {escape(flag.entity)}, recent trend against its limit">',
        f'<line x1="0" x2="{width}" y1="{y(flag.threshold)}" y2="{y(flag.threshold)}" stroke="{COLORS["baseline"]}" '
        'stroke-width="1" stroke-dasharray="3 3"/>',
        f'<polyline fill="none" stroke="{color}" stroke-width="1.75" stroke-linejoin="round" stroke-linecap="round" '
        f'points="{" ".join(f"{px},{py}" for px, py in points)}"/>',
    ]
    last_x, last_y = points[-1]
    if ahead:
        parts.append(f'<line x1="{last_x}" y1="{last_y}" x2="{width - 3}" y2="{y(flag.threshold)}" stroke="{color}" '
                     'stroke-width="1.75" stroke-dasharray="1 4" stroke-linecap="round"/>')
    parts.append(f'<circle cx="{last_x}" cy="{last_y}" r="2.5" fill="{color}"/></svg>')
    return "".join(parts)


def _flag_row(flag: Flag, exp: Explanation) -> str:
    actual, limit = fmt(flag.actual, flag.unit), fmt(flag.threshold, flag.unit)
    if flag.kind == "forecast" and flag.date_expected:
        when = f"limit {limit} around {flag.date_expected:%b} {flag.date_expected.day}"
    else:
        when = f"limit {limit}"
    over = ' class="over"' if flag.kind == "now" else ""
    return (
        '<div class="fd-row">'
        f'<div class="fd-state"><span class="fd-dot {flag.kind}"></span>{KIND_WORDS[flag.kind]}</div>'
        f'<div><div class="fd-row-title">{escape(flag.entity)} <span>{escape(flag.label)}</span></div>'
        f'<div class="fd-row-text">{escape(exp.text).replace(chr(10), " ")}</div>'
        f'<div class="fd-row-meta">{escape(exp.owner)} · {escape(exp.action)}</div></div>'
        f'{sparkline_svg(flag)}'
        f'<div class="fd-row-nums"><b{over}>{escape(actual)}</b>{escape(when)}</div>'
        '</div>'
    )


def flag_rows_html(flags: list[Flag], explanations: dict[str, Explanation]) -> str:
    if not flags:
        return '<div class="fd-empty">Nothing is past a limit, and nothing is on pace to be.</div>'
    rows = "".join(_flag_row(flag, explanations[flag.id]) for flag in flags)
    sources = {explanations[flag.id].source_label for flag in flags}
    foot = f"{ILLUSTRATIVE}. Dashed line is the limit, dotted line is the current pace. Notes: {', '.join(sorted(sources))}."
    return f'<div class="fd-rows">{rows}</div><div class="fd-rows-foot">{escape(foot)}</div>'


def flag_rows(flags: list[Flag], explanations: dict[str, Explanation]) -> None:
    html(flag_rows_html(flags, explanations))


# ---------- tables ----------

def table_html(frame: pd.DataFrame, modeled: list[str] | None = None, index_label: str = "") -> str:
    """A table of already formatted text. Columns in `modeled` are shown as calculated."""
    modeled = set(modeled or [])
    head = f"<tr><th>{escape(index_label)}</th>" + "".join(f"<th>{escape(str(column))}</th>" for column in frame.columns) + "</tr>"
    body = []
    for index, row in frame.iterrows():
        cells = "".join(
            f'<td class="ink-modeled">{escape(str(value))}</td>' if column in modeled else f"<td>{escape(str(value))}</td>"
            for column, value in row.items()
        )
        body.append(f"<tr><td>{escape(str(index))}</td>{cells}</tr>")
    return f'<div class="fd-table-wrap"><table class="fd-table">{head}{"".join(body)}</table></div>'


def table(frame: pd.DataFrame, modeled: list[str] | None = None, index_label: str = "") -> None:
    html(table_html(frame, modeled, index_label))


# ---------- charts ----------

def axis_format(unit: str) -> dict:
    if unit == "pct":
        return {"tickformat": ".0%"}
    if unit == "usd":
        return {"tickprefix": "$", "tickformat": "~s"}
    if unit == "ratio":
        return {"ticksuffix": "x", "tickformat": ".1f"}
    return {}


def style_fig(fig: go.Figure, title: str = "", height: int = 280, unit: str | None = None) -> go.Figure:
    many = len(fig.data) > 1
    fig.update_layout(
        title={"text": title, "font": {"size": 13, "color": COLORS["muted"], "family": FONT}, "x": 0, "xanchor": "left",
               "y": 1, "yref": "container", "yanchor": "top", "pad": {"t": 4, "l": 0}},
        height=height,
        margin={"l": 0, "r": 8, "t": (30 if title else 8) + (24 if many else 0), "b": 48},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": COLORS["muted"], "size": 12, "family": FONT},
        showlegend=many,
        legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0, "xanchor": "left",
                "bgcolor": "rgba(0,0,0,0)", "font": {"size": 12}},
        hovermode="x unified",
        hoverlabel={"bgcolor": COLORS["tile"], "bordercolor": COLORS["hover"],
                    "font": {"color": COLORS["text"], "family": FONT}},
        bargap=0.4,
    )
    fig.update_xaxes(showgrid=False, linecolor="rgba(255,255,255,.12)", tickcolor="rgba(0,0,0,0)", automargin=True,
                     tickangle=0, nticks=5, tickformat="%b %y")
    fig.update_yaxes(gridcolor="rgba(255,255,255,.06)", zeroline=False, automargin=True,
                     **(axis_format(unit) if unit else {}))
    fig.add_annotation(text=ILLUSTRATIVE, xref="paper", yref="paper", x=1, y=0, xanchor="right", yanchor="top",
                       yshift=-32, showarrow=False, font={"size": 10, "color": COLORS["faint"]})
    return fig


def show_fig(fig: go.Figure, key: str | None = None) -> None:
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False}, key=key)
