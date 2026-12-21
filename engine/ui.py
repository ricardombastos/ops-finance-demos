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

PALETTES = {
    "dark": {
        "page": "#0a0a0a", "tile": "#171717", "hover": "#262626", "text": "#fafafa", "soft": "#d4d4d4",
        "muted": "#a1a1a1", "faint": "#737373", "border": "rgba(255,255,255,.1)",
        "border-strong": "rgba(255,255,255,.2)", "line": "rgba(255,255,255,.08)", "wash": "rgba(255,255,255,.03)",
        "accent": "#8db6de", "accent-ink": "#8db6de", "ahead": "#8db6de", "brick": "#e5938c", "baseline": "#525252",
        "card": "#171717", "data": "#e5e5e5",
        "button": "#fafafa", "on-button": "#0a0a0a",
    },
    "light": {
        "page": "#ffffff", "tile": "#fafafa", "hover": "#f0f0f0", "text": "#0a0a0a", "soft": "#262626",
        "muted": "#525252", "faint": "#737373", "border": "rgba(0,0,0,.1)",
        "border-strong": "rgba(0,0,0,.22)", "line": "rgba(0,0,0,.08)", "wash": "rgba(0,0,0,.025)",
        "accent": "#2a5f93", "accent-ink": "#2a5f93", "ahead": "#2a5f93", "brick": "#a63d36", "baseline": "#a3a3a3",
        "card": "#f5f5f5", "data": "#262626",
        "button": "#0a0a0a", "on-button": "#ffffff",
    },
}


def mode() -> str:
    """Light unless the viewer turned on the Dark switch in the sidebar."""
    try:
        return "dark" if st.session_state.get("fd-dark") else "light"
    except Exception:
        return "light"


_BRAND: dict = {}


def set_brand(brand: dict | None) -> None:
    """A demo's company look: per-mode color overrides plus heading font and corner radius."""
    global _BRAND
    _BRAND = dict(brand or {})


def palette(kind: str | None = None) -> dict[str, str]:
    kind = kind or mode()
    base = dict(PALETTES[kind])
    base.update({key: value for key, value in (_BRAND.get(kind) or {}).items() if key in base})
    return base


class _Palette(dict):
    """Reads like a dict of the dark palette, but hands back the active mode's color."""

    def __getitem__(self, key: str) -> str:
        return palette()[key]


COLORS = _Palette(PALETTES["light"])
ILLUSTRATIVE = "Illustrative data"
FONT = "Geist, -apple-system, 'Segoe UI', sans-serif"
KIND_WORDS = {"now": "Past limit", "forecast": "At this rate"}
NUMBER_WORDS = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve"]

CSS = """
<style>
  @import url('https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600&family=Instrument+Sans:wght@500;600&display=swap');

  html, body, .stApp, .stApp p, .stApp li, .stApp label, .stApp button, .stApp input, .stApp textarea {
    font-family: Geist, -apple-system, 'Segoe UI', sans-serif; font-variant-numeric: tabular-nums; letter-spacing: -.011em;
  }
  .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] { background: var(--fd-page); color: var(--fd-text); }
  .block-container { padding-top: 3.2rem; padding-bottom: 4rem; max-width: 1080px; }
  [data-testid="stHeader"] { background: var(--fd-page); border-bottom: 1px solid var(--fd-line); }
  [data-testid="stDecoration"], [data-testid="stStatusWidget"] { display: none; }

  /* Type: titles in Instrument Sans, six sizes, sentence case. */
  h1, h2, h3, h4, .fd-headline, .fd-fig-value, .fd-brand { font-family: var(--fd-heading) !important; }
  h1 { font-size: 32px !important; font-weight: var(--fd-heading-weight) !important; letter-spacing: -.04em; padding: 0 0 8px !important; }
  h2 { font-size: 14px !important; font-weight: 600 !important; padding: 0 !important; margin: 0 !important; }
  h3 { font-size: 16px !important; font-weight: 600 !important; padding: 12px 0 4px !important; }
  h4 { font-size: 14px !important; font-weight: 600 !important; padding: 12px 0 2px !important; }
  [data-testid="stHeadingWithActionElements"] a, [data-testid="stHeaderActionElements"] { display: none !important; }
  .stApp p, .stApp li { font-size: 14px; line-height: 1.55; }

  /* Top strip: what this is, as of when, on what data. */
  .fd-strip { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 12px; font-size: 13px; color: var(--fd-muted); }
  .fd-brand { color: var(--fd-text); font-weight: 600; font-size: 14px; }
  .fd-sep { color: var(--fd-baseline); }

  .fd-eyebrow { color: var(--fd-muted); font-size: 13px; margin-bottom: 8px; }
  .fd-headline { font-size: 30px; line-height: 1.2; font-weight: var(--fd-heading-weight); letter-spacing: -.015em; color: var(--fd-text);
    max-width: 22ch; margin: 0 0 4px; }
  .fd-sub { color: var(--fd-muted); font-size: 14px; margin: 0 0 8px; max-width: 72ch; }
  .fd-note { color: var(--fd-faint); font-size: 12px; line-height: 1.5; max-width: 72ch; }

  /* A section is a thin line and a small title. No box. */
  .fd-section { display: flex; align-items: baseline; justify-content: space-between; gap: 16px;
    border-top: 1px solid var(--fd-line); padding-top: 16px; margin-top: 32px; margin-bottom: 8px; }
  .fd-section-title { font-family: var(--fd-heading); font-size: 14px; font-weight: 600; color: var(--fd-text); }
  .fd-section-note { color: var(--fd-faint); font-size: 12px; text-align: right; }

  /* Key figures: one strip, one size. */
  .fd-figs { display: grid; grid-template-columns: repeat(auto-fit, minmax(124px, 1fr)); gap: 16px 24px; padding: 8px 0 20px; }
  .fd-fig-label { color: var(--fd-muted); font-size: 12px; }
  .fd-fig-value { color: var(--fd-text); font-size: 24px; font-weight: var(--fd-heading-weight); letter-spacing: -.01em; line-height: 1.3; }
  .fd-fig-sub { color: var(--fd-faint); font-size: 12px; }

  /* Provenance: calculated is blue ink, an assumption has a gray fill. */
  .ink-modeled { color: var(--fd-text); }
  .ink-assumed { background: var(--fd-hover); border-radius: 4px; padding: 0 4px; }
  .fd-legend { color: var(--fd-faint); font-size: 12px; display: flex; flex-wrap: wrap; gap: 4px 16px; }

  /* Flags: rows, not cards. */
  .fd-rows { border-top: 1px solid var(--fd-line); margin-top: 16px; container-type: inline-size; }
  .fd-row { display: grid; grid-template-columns: 104px minmax(0, 1fr) 168px 124px; gap: 16px; align-items: center;
    padding: 14px 0; border-bottom: 1px solid var(--fd-line); transition: background-color 120ms ease; }
  .fd-row:hover { background: var(--fd-wash); }
  .fd-state { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; color: var(--fd-text); white-space: nowrap; }
  .fd-dot { flex: none; width: 8px; height: 8px; border-radius: 50%; display: inline-block; box-sizing: border-box; }
  .fd-dot.now { background: var(--fd-brick); }
  .fd-dot.forecast { border: 1.5px solid var(--fd-ahead); }
  .fd-row-title { font-size: 14px; font-weight: 600; color: var(--fd-text); }
  .fd-row-title span { color: var(--fd-muted); font-weight: 400; }
  .fd-row-text { font-size: 13px; color: var(--fd-soft); line-height: 1.5; margin-top: 2px; }
  .fd-row-meta { font-size: 12px; color: var(--fd-faint); margin-top: 4px; overflow-wrap: anywhere; }
  .fd-row-nums { text-align: right; font-size: 13px; color: var(--fd-muted); line-height: 1.5; }
  .fd-row-nums b { display: block; font-family: var(--fd-heading); font-size: 20px; font-weight: 600; color: var(--fd-text); }
  .fd-row-nums b.over { color: var(--fd-brick); }
  .fd-rows-foot { color: var(--fd-faint); font-size: 12px; padding-top: 8px; }
  .fd-empty { color: var(--fd-muted); font-size: 14px; padding: 16px 0; }

  /* Tables: numbers right, labels left, row lines only. */
  .fd-table-wrap { overflow-x: auto; }
  .fd-table { border-collapse: collapse; width: 100%; font-size: 13px; }
  .fd-table th { text-align: right; font-weight: 500; color: var(--fd-muted); padding: 6px 12px 6px 0; white-space: nowrap;
    border-bottom: 1px solid var(--fd-border); }
  .fd-table td { text-align: right; padding: 7px 12px 7px 0; border-bottom: 1px solid var(--fd-line); white-space: nowrap; }
  .fd-table th:first-child, .fd-table td:first-child { text-align: left; color: var(--fd-muted); }
  .fd-table, .fd-table th, .fd-table td { border-left: 0 !important; border-right: 0 !important; border-top: 0 !important; }
  .fd-table tr { border: 0 !important; background: transparent !important; }
  .fd-table tr:hover td { background: var(--fd-wash); }

  /* Research notes. */
  .fd-fact { display: grid; grid-template-columns: 84px minmax(0, 1fr); gap: 16px; padding: 12px 0;
    border-bottom: 1px solid var(--fd-line); }
  .fd-kind { font-size: 12px; color: var(--fd-muted); padding-top: 2px; }
  .fd-steps { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px 32px; padding: 8px 0; }
  .fd-step-n { color: var(--fd-faint); font-size: 12px; }
  .fd-step-t { font-weight: 600; font-size: 14px; }
  .fd-verdict { display: inline-flex; align-items: center; gap: 8px; font-size: 13px; color: var(--fd-text); margin-bottom: 4px; }

  /* Streamlit controls, made plain. Buttons are ink, not color. */
  [data-testid="stVerticalBlockBorderWrapper"] { border-color: var(--fd-border) !important; border-radius: 8px; }
  .stButton > button, .stDownloadButton > button, [data-testid="stPopover"] button {
    border-radius: var(--fd-radius); border: 1px solid var(--fd-border-strong); background: transparent; color: var(--fd-text);
    font-size: 13px; min-height: 32px; padding: 2px 12px; transition: background-color 120ms ease; }
  .stButton > button:hover, .stDownloadButton > button:hover, [data-testid="stPopover"] button:hover {
    background: var(--fd-hover); border-color: var(--fd-border-strong); color: var(--fd-text); }
  .stButton > button[kind="primary"] { background: var(--fd-button); color: var(--fd-on-button); border-color: var(--fd-button); }
  .stButton > button[kind="primary"] p, .stButton > button[kind="primary"] [data-testid="stIconMaterial"] {
    color: var(--fd-on-button) !important; }
  [data-testid="stPlotlyChart"] { background: var(--fd-tile); border: 1px solid var(--fd-border);
    border-radius: var(--fd-card-radius); box-shadow: 0 2px 12px rgba(32,32,39,.04); padding: 0; overflow: hidden; }
  .stButton > button[kind="primary"]:hover { background: var(--fd-button); color: var(--fd-on-button); opacity: .9; }
  [data-testid="stExpander"] details { border: 0; border-bottom: 1px solid var(--fd-line); border-radius: 0; }
  [data-testid="stExpander"] summary { padding-left: 0; font-size: 13px; color: var(--fd-muted); }
  [data-testid="stWidgetLabel"] p { font-size: 12px !important; color: var(--fd-muted); }
  [data-testid="stSlider"] [data-testid="stSliderThumbValue"] { font-size: 12px; color: var(--fd-text); }
  [data-testid="stCaptionContainer"] p { font-size: 12px !important; color: var(--fd-faint); }
  .stApp a, .stApp a:visited { color: var(--fd-text) !important; text-underline-offset: 3px; }


  /* Sidebar: the list of what is tracked. It recedes behind the page. */
  [data-testid="stSidebar"] { background: var(--fd-tile); border-right: 1px solid var(--fd-line); }
  [data-testid="stSidebarNav"] a span, [data-testid="stSidebarNavLink"] span { font-size: 13px; }
  [data-testid="stNavSectionHeader"] { font-size: 12px; color: var(--fd-faint); text-transform: none; letter-spacing: 0; }
  .fd-side-brand { font-family: var(--fd-heading); font-weight: 600; font-size: 14px; color: var(--fd-text); }
  .fd-side-sub { color: var(--fd-faint); font-size: 12px; line-height: 1.45; margin-top: 2px; }

  /* Run badge and key tiles. */
  .fd-badge { display: inline-flex; align-items: center; gap: 8px; font-size: 12px; color: var(--fd-muted); }
  .fd-badge b { color: var(--fd-text); font-weight: 500; }
  .fd-topline { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; margin-bottom: 12px; }
  .fd-tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(124px, 1fr)); gap: 12px; padding: 8px 0 4px; }
  .fd-tile { background: var(--fd-tile); border: 1px solid var(--fd-border); box-shadow: 0 2px 12px rgba(32,32,39,.04); border-radius: var(--fd-card-radius);
    padding: 18px 20px; transition: transform 150ms ease-out, box-shadow 150ms ease-out; }
  .fd-tile:hover { transform: translateY(-2px); box-shadow: 0 2px 12px rgba(32,32,39,.08); }
  .fd-tile-value { font-family: var(--fd-heading); font-size: 32px; font-weight: var(--fd-heading-weight);
    letter-spacing: -.04em; line-height: 1.1; color: var(--fd-text); font-variant-numeric: normal;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .fd-tile-label { display: flex; align-items: center; gap: 6px; color: var(--fd-muted); font-size: 13px; margin-top: 6px; }
  .fd-icon { flex: none; vertical-align: -3px; }
  .fd-icon-now { color: var(--fd-brick); } .fd-icon-forecast { color: var(--fd-ahead); } .fd-icon-ok { color: var(--fd-faint); }
  .fd-panel { background: var(--fd-tile); border: 1px solid var(--fd-border); border-radius: var(--fd-card-radius);
    box-shadow: 0 2px 12px rgba(32,32,39,.04); padding: 4px 24px 14px; margin-top: 12px; }
  .fd-panel .fd-rows { border-top: 0; margin-top: 0; }
  .fd-panel .fd-row:hover { background: transparent; }
  .fd-panel .fd-row:last-child { border-bottom: 0; }
  .fd-panel .fd-rows-foot { padding-bottom: 4px; }

  /* Sliders: label left, value right, a thick filled track and a round white handle. */
  .fd-slider-head { display: flex; align-items: baseline; justify-content: space-between; gap: 12px;
    font-size: 13px; color: var(--fd-muted); margin-bottom: -10px; }
  .fd-slider-head b { font-family: var(--fd-heading); font-size: 15px; font-weight: var(--fd-heading-weight);
    color: var(--fd-text); letter-spacing: -.02em; }
  .fd-slider-note { color: var(--fd-faint); margin-left: 8px; font-size: 12px; }
  [data-testid="stSlider"] { padding-bottom: 6px; }
  [data-testid="stSlider"] [role="group"] > div > div:first-child { height: 6px !important; border-radius: 3px;
    background: linear-gradient(to right, var(--fd-accent) var(--fd-pct, 50%), var(--fd-hover) var(--fd-pct, 50%)) !important; }
  [data-testid="stSlider"] [role="group"] > div > div:nth-child(2) { width: 18px !important; height: 18px !important;
    background: white !important; border: 1px solid var(--fd-border-strong); border-radius: 50%;
    box-shadow: 0 1px 3px rgba(0,0,0,.18), 0 3px 8px rgba(0,0,0,.10);
    transition: transform 180ms cubic-bezier(.23,1,.32,1), box-shadow 180ms cubic-bezier(.23,1,.32,1); }
  [data-testid="stSlider"] [role="group"] > div > div:nth-child(2):hover,
  [data-testid="stSlider"] [role="group"] > div > div:nth-child(2):focus-within { transform: scale(1.12);
    box-shadow: 0 0 0 5px color-mix(in srgb, var(--fd-accent) 18%, transparent), 0 1px 3px rgba(0,0,0,.18); }
  [data-testid="stSliderThumbValue"], [data-testid="stSliderTickBar"] { display: none !important; }
  .fd-dot.ok { background: var(--fd-baseline); }
  .fd-table td .fd-state { justify-content: flex-start; }
  .fd-table td.fd-left, .fd-table th.fd-left { text-align: left; }
  .fd-table td.fd-strong { color: var(--fd-text); font-weight: 500; }
  .fd-table td.fd-over { color: var(--fd-brick); }
  .fd-table td svg { vertical-align: middle; }
  .fd-log { display: grid; grid-template-columns: 28px minmax(0, 1fr); align-items: start; gap: 16px; padding: 10px 0;
    border-bottom: 1px solid var(--fd-line); font-size: 13px; }
  .fd-log-step { color: var(--fd-muted); padding-top: 1px; }
  .fd-log-step span { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
  .fd-log-text { color: var(--fd-soft); }

  @container (max-width: 640px) {
    .fd-row { grid-template-columns: minmax(0, 1fr) auto; gap: 8px 12px; }
    .fd-row .fd-row-state { grid-column: 1 / -1; }
    .fd-row .fd-spark { display: none; }
  }
  /* Streamlit's own parts take the same colors, so nothing can disagree with the page. */
  [data-testid="stSidebarNavLink"] span, [data-testid="stSidebarNavLink"] p { color: var(--fd-soft) !important; }
  [data-testid="stSidebarNavLink"][aria-current="page"] { background: var(--fd-hover) !important; }
  [data-testid="stSidebarNavLink"][aria-current="page"] span { color: var(--fd-text) !important; }
  [data-testid="stPopoverBody"], div[data-baseweb="popover"] > div { background: var(--fd-tile) !important;
    color: var(--fd-text) !important; border: 1px solid var(--fd-border); border-radius: 8px; }
  .stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4 { color: var(--fd-text); }
  [data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] svg, [data-testid="stExpandSidebarButton"] svg { color: var(--fd-muted); fill: var(--fd-muted); }
  [data-testid="stExpander"] summary:hover, [data-testid="stExpander"] summary p { color: var(--fd-muted) !important; }
  [data-testid="stCode"] pre, .stCode pre { background: var(--fd-tile) !important; border: 1px solid var(--fd-line); }

  /* Streamlit's own controls take the page's colors in both modes. */
  [data-baseweb="select"] > div { background: var(--fd-tile) !important; border-color: var(--fd-border) !important; }
  [data-baseweb="select"] *, [data-baseweb="menu"] li, [role="listbox"] li { color: var(--fd-text) !important; }
  [data-baseweb="popover"] ul, [data-baseweb="menu"], [role="listbox"] { background: var(--fd-tile) !important; }
  [data-testid="stCode"] pre, [data-testid="stCode"] code, [data-testid="stCode"] span { background: transparent !important; color: var(--fd-soft) !important; }
  [data-testid="stCode"] { background: var(--fd-card) !important; border-radius: 8px; }
  [data-testid="stFileUploaderDropzone"] { background: var(--fd-card) !important; color: var(--fd-text) !important; }
  [data-testid="stButtonGroup"] button { border-color: var(--fd-border) !important; background: transparent !important; }
  [data-testid="stButtonGroup"] button p { color: var(--fd-muted) !important; }
  [data-testid="stButtonGroup"] button[aria-checked="true"] { background: var(--fd-card) !important;
    border-color: var(--fd-border-strong) !important; }
  [data-testid="stButtonGroup"] button[aria-checked="true"] p { color: var(--fd-text) !important; font-weight: 500; }
  /* The brand color lives on controls and marks, never on chart series. */
  [data-testid="stButtonGroup"] button[aria-checked="true"] { box-shadow: inset 0 -2px 0 var(--fd-accent); }
  [data-testid="stSidebarNavLink"][aria-current="page"] [data-testid="stIconMaterial"] { color: var(--fd-accent) !important; }
  .fd-side-brand::before { content: ""; display: inline-block; width: 8px; height: 8px; border-radius: 2px;
    background: var(--fd-accent); margin-right: 8px; vertical-align: 1px; }
  .fd-badge .fd-icon { color: var(--fd-accent); }
  [data-testid="stNavSectionHeader"] { font-size: 12px; color: var(--fd-faint); text-transform: none; letter-spacing: 0; }
  .fd-side-brand { font-family: var(--fd-heading); font-weight: 600; font-size: 14px; color: var(--fd-text); }
  .fd-side-sub { color: var(--fd-faint); font-size: 12px; line-height: 1.45; margin-top: 2px; }

  /* Run badge and key tiles. */
  .fd-badge { display: inline-flex; align-items: center; gap: 8px; font-size: 12px; color: var(--fd-muted); }
  .fd-badge b { color: var(--fd-text); font-weight: 500; }
  .fd-topline { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; margin-bottom: 12px; }
  .fd-tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(124px, 1fr)); gap: 12px; padding: 8px 0 4px; }
  .fd-tile { background: var(--fd-tile); border: 1px solid var(--fd-border); box-shadow: 0 2px 12px rgba(32,32,39,.04); border-radius: var(--fd-card-radius);
    padding: 18px 20px; transition: transform 150ms ease-out, box-shadow 150ms ease-out; }
  .fd-tile:hover { transform: translateY(-2px); box-shadow: 0 2px 12px rgba(32,32,39,.08); }
  .fd-tile-value { font-family: var(--fd-heading); font-size: 32px; font-weight: var(--fd-heading-weight);
    letter-spacing: -.04em; line-height: 1.1; color: var(--fd-text); font-variant-numeric: normal;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .fd-tile-label { display: flex; align-items: center; gap: 6px; color: var(--fd-muted); font-size: 13px; margin-top: 6px; }
  .fd-icon { flex: none; vertical-align: -3px; }
  .fd-icon-now { color: var(--fd-brick); } .fd-icon-forecast { color: var(--fd-ahead); } .fd-icon-ok { color: var(--fd-faint); }
  .fd-panel { background: var(--fd-tile); border: 1px solid var(--fd-border); border-radius: var(--fd-card-radius);
    box-shadow: 0 2px 12px rgba(32,32,39,.04); padding: 4px 24px 14px; margin-top: 12px; }
  .fd-panel .fd-rows { border-top: 0; margin-top: 0; }
  .fd-panel .fd-row:hover { background: transparent; }
  .fd-panel .fd-row:last-child { border-bottom: 0; }
  .fd-panel .fd-rows-foot { padding-bottom: 4px; }

  /* Sliders: label left, value right, a thick filled track and a round white handle. */
  .fd-slider-head { display: flex; align-items: baseline; justify-content: space-between; gap: 12px;
    font-size: 13px; color: var(--fd-muted); margin-bottom: -10px; }
  .fd-slider-head b { font-family: var(--fd-heading); font-size: 15px; font-weight: var(--fd-heading-weight);
    color: var(--fd-text); letter-spacing: -.02em; }
  .fd-slider-note { color: var(--fd-faint); margin-left: 8px; font-size: 12px; }
  [data-testid="stSlider"] { padding-bottom: 6px; }
  [data-testid="stSlider"] [role="group"] > div > div:first-child { height: 6px !important; border-radius: 3px;
    background: linear-gradient(to right, var(--fd-accent) var(--fd-pct, 50%), var(--fd-hover) var(--fd-pct, 50%)) !important; }
  [data-testid="stSlider"] [role="group"] > div > div:nth-child(2) { width: 18px !important; height: 18px !important;
    background: white !important; border: 1px solid var(--fd-border-strong); border-radius: 50%;
    box-shadow: 0 1px 3px rgba(0,0,0,.18), 0 3px 8px rgba(0,0,0,.10);
    transition: transform 180ms cubic-bezier(.23,1,.32,1), box-shadow 180ms cubic-bezier(.23,1,.32,1); }
  [data-testid="stSlider"] [role="group"] > div > div:nth-child(2):hover,
  [data-testid="stSlider"] [role="group"] > div > div:nth-child(2):focus-within { transform: scale(1.12);
    box-shadow: 0 0 0 5px color-mix(in srgb, var(--fd-accent) 18%, transparent), 0 1px 3px rgba(0,0,0,.18); }
  [data-testid="stSliderThumbValue"], [data-testid="stSliderTickBar"] { display: none !important; }
  .fd-dot.ok { background: var(--fd-baseline); }
  .fd-table td .fd-state { justify-content: flex-start; }
  .fd-table td.fd-left, .fd-table th.fd-left { text-align: left; }
  .fd-table td.fd-strong { color: var(--fd-text); font-weight: 500; }
  .fd-table td.fd-over { color: var(--fd-brick); }
  .fd-table td svg { vertical-align: middle; }
  .fd-log { display: grid; grid-template-columns: 28px minmax(0, 1fr); align-items: start; gap: 16px; padding: 10px 0;
    border-bottom: 1px solid var(--fd-line); font-size: 13px; }
  .fd-log-step { color: var(--fd-muted); padding-top: 1px; }
  .fd-log-step span { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
  .fd-log-text { color: var(--fd-soft); }

  @container (max-width: 640px) {
    .fd-row { grid-template-columns: minmax(0, 1fr) auto; gap: 8px 12px; }
    .fd-row .fd-row-state { grid-column: 1 / -1; }
    .fd-row .fd-spark { display: none; }
  }
  /* Streamlit's own parts take the same colors, so nothing can disagree with the page. */
  [data-testid="stSidebarNavLink"] span, [data-testid="stSidebarNavLink"] p { color: var(--fd-soft) !important; }
  [data-testid="stSidebarNavLink"][aria-current="page"] { background: var(--fd-hover) !important; }
  [data-testid="stSidebarNavLink"][aria-current="page"] span { color: var(--fd-text) !important; }
  [data-testid="stPopoverBody"], div[data-baseweb="popover"] > div { background: var(--fd-tile) !important;
    color: var(--fd-text) !important; border: 1px solid var(--fd-border); border-radius: 8px; }
  .stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4 { color: var(--fd-text); }
  [data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] svg, [data-testid="stExpandSidebarButton"] svg { color: var(--fd-muted); fill: var(--fd-muted); }
  [data-testid="stExpander"] summary:hover, [data-testid="stExpander"] summary p { color: var(--fd-muted) !important; }
  [data-testid="stCode"] pre, .stCode pre { background: var(--fd-tile) !important; border: 1px solid var(--fd-line); }

  /* Streamlit's own controls take the page's colors in both modes. */
  [data-baseweb="select"] > div { background: var(--fd-tile) !important; border-color: var(--fd-border) !important; }
  [data-baseweb="select"] *, [data-baseweb="menu"] li, [role="listbox"] li { color: var(--fd-text) !important; }
  [data-baseweb="popover"] ul, [data-baseweb="menu"], [role="listbox"] { background: var(--fd-tile) !important; }
  [data-testid="stCode"] pre, [data-testid="stCode"] code, [data-testid="stCode"] span { background: transparent !important; color: var(--fd-soft) !important; }
  [data-testid="stCode"] { background: var(--fd-card) !important; border-radius: 8px; }
  [data-testid="stFileUploaderDropzone"] { background: var(--fd-card) !important; color: var(--fd-text) !important; }
  [data-testid="stBaseButton-segmented_control"], [data-testid="stBaseButton-segmented_controlActive"] {
    border-color: var(--fd-border) !important; background: transparent !important; color: var(--fd-muted) !important; }
  [data-testid="stBaseButton-segmented_controlActive"] { background: var(--fd-card) !important; border-color: var(--fd-border-strong) !important; }
  [data-testid="stBaseButton-segmented_controlActive"] p { color: var(--fd-text) !important; font-weight: 500; }
  [data-testid="stBaseButton-segmented_control"] p { color: var(--fd-muted) !important; }
  [data-testid="stNavSectionHeader"], [data-testid="stSidebarNavSeparator"] { color: var(--fd-faint) !important; }
  [data-testid="stSidebarNavLink"] [data-testid="stIconMaterial"] { color: var(--fd-muted) !important; }
  [data-testid="stWidgetLabel"] p, [data-testid="stToggle"] p { color: var(--fd-muted) !important; }

  [data-testid="stSidebar"] hr { border-color: var(--fd-line) !important; background: var(--fd-line) !important; }

  /* Motion: hover only. Nothing fades in or follows the scroll. */

  @media (max-width: 720px) {
    .block-container { padding-left: 1rem; padding-right: 1rem; }
    .fd-headline { font-size: 24px; }
    .fd-steps { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .fd-fact { grid-template-columns: minmax(0, 1fr); gap: 2px; }
  }
  @media (prefers-reduced-motion: reduce) {
    * { transition: none !important; animation: none !important; }
  }
</style>
"""


def _declarations(kind: str) -> str:
    return " ".join(f"--fd-{name}: {value};" for name, value in palette(kind).items())


def variables_css(kind: str | None = None) -> str:
    """Color and shape variables for one mode (the active one when none is given)."""
    heading = _BRAND.get("heading_font") or "Instrument Sans"
    shared = (f"--fd-heading: '{heading}', Geist, sans-serif; "
              f"--fd-heading-weight: {_BRAND.get('heading_weight') or 600}; "
              f"--fd-radius: {_BRAND.get('radius') or '8px'}; "
              f"--fd-card-radius: {_BRAND.get('card_radius') or '10px'};")
    return f"<style>:root {{{_declarations(kind or mode())} {shared}}}</style>"


def apply_theme() -> None:
    st.markdown(variables_css() + CSS, unsafe_allow_html=True)


# ---------- icons: one set, 24 box, 1.5 stroke, drawn at 16px ----------

ICONS = {
    "alert": "M12 9v4m0 4h.01M10.3 3.9 2.6 17.2A2 2 0 0 0 4.3 20h15.4a2 2 0 0 0 1.7-2.8L13.7 3.9a2 2 0 0 0-3.4 0Z",
    "trend": "M3 17l6-6 4 4 8-8M15 7h6v6",
    "check": "M20 6 9 17l-5-5",
    "database": "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3Zm0 0v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6",
    "search": "M11 19a8 8 0 1 1 0-16 8 8 0 0 1 0 16Zm10 2-4.3-4.3",
    "flag": "M4 21V4m0 0h13l-2 4 2 4H4",
    "pen": "M4 20h4L19 9l-4-4L4 16v4Zm9.5-13.5 4 4",
    "message": "M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12Z",
    "pause": "M9 5v14M15 5v14",
    "clock": "M12 21a9 9 0 1 1 0-18 9 9 0 0 1 0 18Zm0-14v5l3 2",
    "layers": "m12 3 9 5-9 5-9-5 9-5Zm-9 9 9 5 9-5M3 16l9 5 9-5",
}
STATUS_ICONS = {"now": "alert", "forecast": "trend", "ok": "check"}
STEP_ICONS = {"Load": "database", "Check": "search", "Flag": "flag", "Explain": "pen", "Draft": "message",
              "Hold": "pause"}


def icon_html(name: str, tone: str = "") -> str:
    tone_class = f" fd-icon-{tone}" if tone else ""
    return (f'<svg class="fd-icon{tone_class}" width="16" height="16" viewBox="0 0 24 24" fill="none" '
            f'stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" '
            f'aria-hidden="true"><path d="{ICONS[name]}"/></svg>')


def slider_css(key: str, share: float) -> str:
    """Fills one slider's track up to its value. Streamlit gives each keyed widget a st-key-<key> class."""
    pct = min(max(share, 0.0), 1.0) * 100
    return f"<style>.st-key-{key} {{ --fd-pct: {pct:.1f}%; }}</style>"


def slider(label: str, low, high, value, step=None, *, key: str, show=str, note: str = ""):
    """A slider with its label on the left and the chosen value on the right, in the page's own type."""
    head = st.empty()
    args = (low, high, value) if step is None else (low, high, value, step)
    chosen = st.slider(label, *args, key=key, label_visibility="collapsed")
    span = (high - low) or 1
    extra = f'<span class="fd-slider-note">{escape(note)}</span>' if note else ""
    head.markdown(
        slider_css(key, (chosen - low) / span)
        + f'<div class="fd-slider-head"><span>{escape(label)}{extra}</span><b>{escape(show(chosen))}</b></div>',
        unsafe_allow_html=True,
    )
    return chosen


def panel_html(inner: str) -> str:
    """The block that needs attention: a raised card in the page's own colors."""
    return f'<div class="fd-panel">{inner}</div>'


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
    """Kept for older pages: calculated figures no longer wear a color, so there is nothing to explain."""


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

def spark_svg(values: list[float], limit: float, kind: str = "ok", label: str = "",
              width: int = 168, height: int = 40) -> str:
    """Recent history against the limit. `forecast` adds the dotted path to the limit."""
    values = [float(value) for value in values]
    if not values:
        return ""
    ahead = kind == "forecast"
    low, high = min(values + [limit]), max(values + [limit])
    span = (high - low) or 1.0
    history_width = width * (0.68 if ahead else 1.0) - 4

    def y(value: float) -> float:
        return round(height - 5 - (value - low) / span * (height - 10), 1)

    step = history_width / max(len(values) - 1, 1)
    points = [(round(2 + index * step, 1), y(value)) for index, value in enumerate(values)]
    color = {"now": "var(--fd-brick)", "forecast": "var(--fd-ahead)"}.get(kind, "var(--fd-muted)")
    parts = [
        f'<svg class="fd-spark" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="{escape(label)}">',
        f'<line x1="0" x2="{width}" y1="{y(limit)}" y2="{y(limit)}" stroke="var(--fd-brick)" stroke-opacity="0.45" '
        'stroke-width="1"/>',
        f'<polyline fill="none" stroke="{color}" stroke-width="1.75" stroke-linejoin="round" stroke-linecap="round" '
        f'points="{" ".join(f"{px},{py}" for px, py in points)}"/>',
    ]
    last_x, last_y = points[-1]
    if ahead:
        parts.append(f'<line x1="{last_x}" y1="{last_y}" x2="{width - 3}" y2="{y(limit)}" stroke="{color}" '
                     'stroke-width="1.75" stroke-dasharray="1 4" stroke-linecap="round"/>')
    parts.append(f'<circle cx="{last_x}" cy="{last_y}" r="2.5" fill="{color}"/></svg>')
    return "".join(parts)


def sparkline_svg(flag: Flag, width: int = 168, height: int = 40) -> str:
    values = [row["value"] for row in flag.evidence_rows if isinstance(row.get("value"), (int, float))]
    return spark_svg(values, flag.threshold, flag.kind,
                     f"{flag.label} for {flag.entity}, recent trend against its limit", width, height)


def _flag_row(flag: Flag, exp: Explanation) -> str:
    actual, limit = fmt(flag.actual, flag.unit), fmt(flag.threshold, flag.unit)
    if flag.kind == "forecast" and flag.date_expected:
        when = f"limit {limit} around {flag.date_expected:%b} {flag.date_expected.day}"
    else:
        when = f"limit {limit}"
    over = ' class="over"' if flag.kind == "now" else ""
    return (
        '<div class="fd-row">'
        f'<div class="fd-row-state">{status_html(flag.kind)}</div>'
        f'<div><div class="fd-row-title">{escape(flag.entity)} <span>{escape(flag.label)}</span></div>'
        f'<div class="fd-row-text">{escape(exp.text).replace(chr(10), " ")}</div>'
        f'<div class="fd-row-meta">{escape(exp.owner)}</div></div>'
        f'{sparkline_svg(flag)}'
        f'<div class="fd-row-nums"><b{over}>{escape(actual)}</b>{escape(when)}</div>'
        '</div>'
    )


def flag_rows_html(flags: list[Flag], explanations: dict[str, Explanation]) -> str:
    if not flags:
        return '<div class="fd-empty">Nothing is past a limit, and nothing is on pace to be.</div>'
    rows = "".join(_flag_row(flag, explanations[flag.id]) for flag in flags)
    return f'<div class="fd-rows">{rows}</div><div class="fd-rows-foot">{ILLUSTRATIVE}</div>'


def flag_rows(flags: list[Flag], explanations: dict[str, Explanation]) -> None:
    html(flag_rows_html(flags, explanations))


# ---------- monitor ----------

STATUS_WORDS = {"now": "Past limit", "forecast": "At this rate", "ok": "Within limit"}


def status_html(kind: str) -> str:
    return f'<span class="fd-state">{icon_html(STATUS_ICONS[kind], kind)}{STATUS_WORDS[kind]}</span>'


def badge_html(parts: list[str]) -> str:
    return f'<span class="fd-badge">{icon_html("clock")}<span>{escape(" · ".join(parts))}</span></span>'


def tiles_html(items: list[tuple]) -> str:
    """items: (label, value) or (label, value, status). The number first, a short label under it."""
    tiles = []
    for label, value, *rest in items:
        kind = rest[0] if rest and rest[0] in STATUS_ICONS else ""
        mark = icon_html(STATUS_ICONS[kind], kind) if kind else ""
        tiles.append(f'<div class="fd-tile"><div class="fd-tile-value">{escape(str(value))}</div>'
                     f'<div class="fd-tile-label">{mark}{escape(label)}</div></div>')
    return '<div class="fd-tiles">' + "".join(tiles) + "</div>"


def tiles(items: list[tuple]) -> None:
    html(tiles_html(items))


def room_text(headroom: float) -> str:
    share = abs(headroom) * 100
    return f"{share:.0f}% over" if headroom < 0 else f"{share:.0f}% left"


def tracked_table_html(tracked: list, show_metric: bool = True) -> str:
    """Every series being watched: status in words, value, limit, room left, and its trend."""
    head = '<th class="fd-left">Status</th>' + ('<th class="fd-left">Metric</th>' if show_metric else "")
    head += '<th class="fd-left">Item</th><th>Now</th><th>Limit</th><th>Room</th><th>Last 12 months</th>'
    body = []
    for item in tracked:
        when = f" · {item.date_expected:%b} {item.date_expected.day}" if item.date_expected else ""
        metric = f'<td class="fd-left">{escape(item.label)}</td>' if show_metric else ""
        over = " fd-over" if item.status == "now" else ""
        body.append(
            f'<tr><td class="fd-left">{status_html(item.status)}</td>{metric}'
            f'<td class="fd-left fd-strong">{escape(item.entity)}</td>'
            f'<td class="fd-strong{over}">{escape(fmt(item.actual, item.unit))}</td>'
            f'<td>{"under" if item.op == ">" else "over"} {escape(fmt(item.limit, item.unit))}</td>'
            f'<td class="{over.strip()}">{room_text(item.headroom)}{escape(when)}</td>'
            f'<td>{spark_svg([value for _, value in item.history], item.limit, item.status, f"{item.entity} trend", 120, 28)}</td></tr>'
        )
    return f'<div class="fd-table-wrap"><table class="fd-table"><tr>{head}</tr>{"".join(body)}</table></div>'


def runs_table_html(runs: list) -> str:
    """Newest first. What each run checked, what it found, and what changed since the run before."""
    head = ('<th class="fd-left">Run</th><th>Series checked</th><th>Past limit</th><th>At this rate</th>'
            '<th class="fd-left">Change since the run before</th>')
    body = []
    for run in reversed(runs):
        changes = [f"New: {name}" for name in run.new] + [f"Cleared: {name}" for name in run.cleared]
        body.append(
            f'<tr><td class="fd-left fd-strong">{run.as_of:%b} {run.as_of.day}, {run.as_of.year}</td>'
            f'<td>{run.checked}</td><td class="{"fd-over" if run.now else ""}">{run.now}</td><td>{run.forecast}</td>'
            f'<td class="fd-left" style="white-space:normal">{escape("; ".join(changes)) or "No change"}</td></tr>'
        )
    return f'<div class="fd-table-wrap"><table class="fd-table"><tr>{head}</tr>{"".join(body)}</table></div>'


def log_html(lines: list[tuple[str, str]]) -> str:
    return "".join(
        f'<div class="fd-log"><div class="fd-log-step" title="{escape(step)}">{icon_html(STEP_ICONS.get(step, "check"))}'
        f'<span>{escape(step)}</span></div><div class="fd-log-text">{escape(text)}</div></div>'
        for step, text in lines)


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
    many = len([trace for trace in fig.data if trace.showlegend is not False]) > 1
    fig.update_layout(
        title={"text": title, "font": {"size": 13, "color": COLORS["muted"], "family": FONT}, "x": 0, "xanchor": "left",
               "y": 1, "yref": "container", "yanchor": "top", "pad": {"t": 8, "l": 16}},
        height=height,
        margin={"l": 16, "r": 28, "t": (34 if title else 12) + (24 if many else 0), "b": 52},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": COLORS["muted"], "size": 12, "family": FONT},
        showlegend=many,
        legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0, "xanchor": "left",
                "bgcolor": "rgba(0,0,0,0)", "font": {"size": 12, "color": COLORS["soft"]}},
        hovermode="x unified",
        hoverlabel={"bgcolor": COLORS["tile"], "bordercolor": COLORS["hover"],
                    "font": {"color": COLORS["text"], "family": FONT}},
        bargap=0.4,
        barcornerradius=4,
    )
    fig.update_xaxes(showgrid=False, linecolor=COLORS["border-strong"], tickcolor="rgba(0,0,0,0)", automargin=True,
                     tickangle=0, nticks=5, tickformat="%b %Y", tickfont={"color": COLORS["muted"]})
    fig.update_yaxes(gridcolor=COLORS["line"], zeroline=False, automargin=True, tickfont={"color": COLORS["muted"]},
                     **(axis_format(unit) if unit else {}))
    fig.add_annotation(text=ILLUSTRATIVE, xref="paper", yref="paper", x=1, y=0, xanchor="right", yanchor="top",
                       yshift=-32, showarrow=False, font={"size": 10, "color": COLORS["faint"]})
    return fig


def month_ticks(fig: go.Figure, days, extra=None, most: int = 6) -> go.Figure:
    """Ticks on the data points themselves, named for the month each one measures (data is month-end, so a
    default date axis would label August's point "Sep"). The year shows on the first tick and whenever it changes.
    `extra` adds one dated tick, for where a projection lands."""
    days = sorted({pd.Timestamp(day) for day in days})
    stride = max(1, -(-len(days) // most))
    picked = days[::-1][::stride][::-1]
    text = [f"{day:%b %Y}" if index == 0 or day.year != picked[index - 1].year else f"{day:%b}"
            for index, day in enumerate(picked)]
    if extra is not None:
        stamp = pd.Timestamp(extra)
        picked, text = picked + [stamp], text + [f"{stamp:%b} {stamp.day}"]
    fig.update_xaxes(tickmode="array", tickvals=picked, ticktext=text, ticklabeloverflow="allow")
    return fig


def tint(color: str, alpha: float) -> str:
    """A hex color as rgba, for soft fills."""
    red, green, blue = (int(color.lstrip("#")[index:index + 2], 16) for index in (0, 2, 4))
    return f"rgba({red},{green},{blue},{alpha})"


def _extent(fig: go.Figure, value: float) -> tuple[float, float]:
    """Lowest and highest y the figure draws, with the limit included. Stacked bars count as their totals."""
    lows, highs, stacks = [value], [value], {}
    stacked = fig.layout.barmode == "stack"
    for trace in fig.data:
        ys = [float(y) for y in (trace.y if trace.y is not None else []) if y is not None]
        if not ys:
            continue
        if trace.type == "bar" and stacked:
            for x, y in zip(trace.x, ys):
                stacks[x] = stacks.get(x, 0.0) + y
        else:
            lows.append(min(ys)), highs.append(max(ys))
    if stacks:
        lows.append(min(stacks.values())), highs.append(max(stacks.values()))
    return min(lows), max(highs)


def limit_line(fig: go.Figure, value: float, label: str, breach: str = "above") -> go.Figure:
    """A ceiling or floor, shown as the zone it guards: a soft shaded band on the far side of the limit with a
    thin solid edge, named and numbered inside the band. `breach` says which side is out of bounds."""
    low, high = _extent(fig, value)
    pad = (high - low or abs(high) or 1.0) * 0.15
    bars = any(trace.type == "bar" for trace in fig.data)
    low, high = (0 if bars and low >= 0 else low - pad), high + pad
    fig.update_yaxes(range=[low, high])  # fixed, so the zone fills to the plot edge without stretching the axis
    far = high if breach == "above" else low
    fig.add_shape(type="rect", xref="paper", x0=0, x1=1, yref="y", y0=value, y1=far, layer="below",
                  fillcolor=tint(COLORS["brick"], 0.08), line={"width": 0})
    fig.add_shape(type="line", xref="paper", x0=0, x1=1, yref="y", y0=value, y1=value, layer="below",
                  line={"color": tint(COLORS["brick"], 0.55), "width": 1})
    fig.add_annotation(text=label, xref="paper", x=0, y=value, xanchor="left", xshift=6,
                       yanchor="bottom" if breach == "above" else "top", yshift=3 if breach == "above" else -3,
                       showarrow=False, font={"size": 11, "color": COLORS["muted"], "family": FONT})
    return fig


def end_label(fig: go.Figure, x, y: float, text: str, quiet: bool = False) -> go.Figure:
    """Names a line at its latest point, in text ink. `quiet` is for context lines."""
    fig.add_annotation(text=text, x=x, y=y, xanchor="left" if quiet else "right", yanchor="bottom", yshift=4 if quiet else 6,
                       showarrow=False,
                       font={"size": 11 if quiet else 12, "color": COLORS["muted" if quiet else "text"], "family": FONT})
    return fig


MARKER = {"size": 8}


def marker(color: str) -> dict:
    """End dots are 8px with a ring in the page color, so they stay clear where lines cross."""
    return {"size": 8, "color": color, "line": {"width": 2, "color": COLORS["page"]}}


def show_fig(fig: go.Figure, key: str | None = None) -> None:
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False}, key=key, theme=None)
