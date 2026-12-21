"""Screens that only make sense for this business. Everything generic lives in engine/pages_common.py."""
from __future__ import annotations

from dataclasses import replace
from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from apps.corgi.newline import PRESETS, draft_memo, evaluate_line, verdict
from engine import ui
from engine.rules import fmt
from engine.shell import Ctx
from engine.sources import load_sql

PLAN_LOSS_RATIO = 0.58
APP = "corgi"


def _query(ctx: Ctx, name: str) -> pd.DataFrame:
    frame = ctx.source.query(load_sql(APP, name))
    for column in ("period", "accident_quarter", "calendar_quarter"):
        if column in frame:
            frame[column] = pd.to_datetime(frame[column])
    return frame


def _limit(ctx: Ctx, rule_id: str, entity: str) -> float:
    rule = next(rule for rule in ctx.rules if rule.id == rule_id)
    return rule.limit_for(entity, ctx.overrides)


# ---------- Portfolio ----------

def book(ctx: Ctx) -> None:
    portfolio = _query(ctx, "overview_loss_ratio").dropna()
    latest = float(portfolio["value"].iloc[-1])
    premium = _query(ctx, "premium_by_vertical_channel")
    last_12 = premium[premium["period"] > premium["period"].max() - pd.DateOffset(months=12)]
    broker = last_12[last_12["channel"] == "Broker"]["written_premium"].sum() / last_12["written_premium"].sum()
    capital = _query(ctx, "premium_to_capital")
    tightest = capital[capital["period"] == capital["period"].max()].sort_values("value").iloc[-1]

    ui.figures([
        ("Net loss ratio, 3 months", fmt(latest, "pct"), f"Plan {fmt(PLAN_LOSS_RATIO, 'pct')}"),
        ("Written premium, 12 months", fmt(last_12["written_premium"].sum(), "usd"), "All carriers"),
        ("Through brokers", fmt(broker, "pct"), "Share of that premium"),
        ("Premium to capital", fmt(float(tightest["value"]), "ratio"),
         f"{tightest['entity']}, limit {fmt(_limit(ctx, 'premium_to_capital', tightest['entity']), 'ratio')}"),
    ])

    by_line = _query(ctx, "loss_ratio_by_line")
    current = by_line[by_line["period"] == by_line["period"].max()].sort_values("value")
    flagged = {flag.entity for flag in ctx.result.flags if flag.rule_id == "loss_ratio_limit"}
    limits = [_limit(ctx, "loss_ratio_limit", line) for line in current["entity"]]
    ui.section("Loss ratio by line", "Tick = limit")
    bars = go.Figure(go.Bar(
        x=current["value"], y=current["entity"], orientation="h", name="Loss ratio",
        marker={"color": [ui.COLORS["ahead"] if line in flagged else ui.COLORS["baseline"]
                          for line in current["entity"]]},
        text=[fmt(value, "pct") for value in current["value"]], textposition="inside", insidetextanchor="end",
        textfont={"color": "#191918", "size": 12}, cliponaxis=False,
        hovertemplate="%{y}: %{x:.1%}<extra></extra>",
    ))
    bars.add_trace(go.Scatter(
        x=limits, y=current["entity"], mode="markers", name="Limit",
        marker={"symbol": "line-ns", "size": 14, "line": {"width": 2, "color": ui.COLORS["text"]}},
        hovertemplate="Limit %{x:.0%}<extra></extra>",
    ))
    ui.style_fig(bars, height=320)
    bars.update_layout(hovermode="closest", showlegend=False, annotations=[], margin={"t": 12, "r": 48, "b": 12})
    bars.update_xaxes(tickformat=".0%", showgrid=False, showticklabels=False, showline=False, range=[0, 0.85])
    bars.update_yaxes(showgrid=False, tickfont={"color": ui.COLORS["text"]})
    ui.show_fig(bars, key="overview-lines")
    ui.note("Illustrative data. Net of reinsurance. Lines under 12 months old are left out.")


def portfolio(ctx: Ctx) -> None:
    ui.page_header("Portfolio")
    views = ["Book", "Growth", "Claims"]
    view = st.segmented_control("View", views, default="Book", label_visibility="collapsed", key="portfolio-view")
    if view == "Claims":
        claims(ctx)
    elif view == "Growth":
        growth(ctx)
    else:
        book(ctx)


def growth(ctx: Ctx) -> None:
    premium = _query(ctx, "premium_by_vertical_channel")
    by_vertical = premium.groupby(["period", "vertical"], as_index=False)["written_premium"].sum()
    verticals = sorted(by_vertical["vertical"].unique())

    ui.section("Written premium", f"Latest month, trend since {by_vertical['period'].min():%b %Y}")
    for column, vertical in zip(st.columns(len(verticals)), verticals):
        series = by_vertical[by_vertical["vertical"] == vertical]
        with column:
            ui.big_figure(vertical, fmt(float(series["written_premium"].iloc[-1]), "usd"))
            line = go.Figure(go.Scatter(x=series["period"], y=series["written_premium"], mode="lines",
                                        line={"color": ui.COLORS["data"], "width": 2}, name=vertical))
            ui.style_fig(line, height=120, unit="usd")
            line.update_xaxes(showticklabels=False)
            line.update_yaxes(showticklabels=False, showgrid=False)
            line.update_layout(annotations=[], margin={"t": 8, "b": 12, "l": 12, "r": 12})
            ui.show_fig(line, key=f"growth-{vertical}")

    ui.section("Channels")
    vertical = st.segmented_control("Vertical", verticals, key="growth-vertical", label_visibility="collapsed",
                                    default="Small business" if "Small business" in verticals else verticals[0])
    vertical = vertical or verticals[0]
    left, right = st.columns(2, gap="large")
    with left:
        mix = premium[premium["vertical"] == vertical].pivot_table(
            index="period", columns="channel", values="written_premium", aggfunc="sum").fillna(0)
        share = mix.div(mix.sum(axis=1), axis=0)
        fig = go.Figure()
        direct = share.drop(columns=[c for c in ("Broker",) if c in share]).sum(axis=1)
        fig.add_trace(go.Scatter(x=share.index, y=direct, name="Direct and partner", mode="lines", showlegend=False,
                                 line={"color": ui.COLORS["baseline"], "width": 2}))
        climbing = direct.iloc[-1] > direct.iloc[0]
        spot = -1 if climbing else 0
        ui.end_label(fig, share.index[spot], float(direct.iloc[spot]), "Direct and partner", quiet=not climbing)
        if "Broker" in share:
            fig.add_trace(go.Scatter(x=share.index, y=share["Broker"], name="Broker", mode="lines", showlegend=False,
                                     line={"color": ui.COLORS["data"], "width": 2}))
            # Name the line where it runs away from the label: at its end when rising, at its start when falling.
            rising = share["Broker"].iloc[-1] > share["Broker"].iloc[0]
            spot = -1 if rising else 0
            ui.end_label(fig, share.index[spot], float(share["Broker"].iloc[spot]), "Broker", quiet=not rising)
        ui.show_fig(ui.month_ticks(ui.style_fig(fig, "Share of written premium", unit="pct"), share.index, most=4), key="growth-mix")
    with right:
        funnel = _query(ctx, "quote_to_bind_by_channel")
        fig = go.Figure()
        for channel, series in funnel.groupby("entity"):
            color = ui.COLORS["data"] if channel == "Broker" else ui.COLORS["baseline"]
            fig.add_trace(go.Scatter(x=series["period"], y=series["value"], name=channel, mode="lines",
                                     showlegend=False, line={"color": color, "width": 2}))
            ui.end_label(fig, series["period"].iloc[0], float(series["value"].iloc[0]), channel, quiet=True)
        floor = _limit(ctx, "quote_to_bind", "")
        ui.limit_line(fig, floor, f"Floor {fmt(floor, 'pct')}", breach="below")
        ui.show_fig(ui.month_ticks(ui.style_fig(fig, "Quote-to-bind rate by channel", unit="pct"), funnel["period"], most=4),
                    key="growth-funnel")


# ---------- Claims development ----------

def chain_ladder(triangle: pd.DataFrame) -> pd.Series:
    """Project each row of a cumulative triangle to its final value.

    Rows are accident periods, columns are development periods, missing cells are the future.
    Uses volume-weighted factors between neighboring columns.
    """
    columns = list(triangle.columns)
    factors = []
    for current, following in zip(columns, columns[1:]):
        both = triangle[[current, following]].dropna()
        base = both[current].sum()
        factors.append(both[following].sum() / base if base else 1.0)
    ultimate = {}
    for index, row in triangle.iterrows():
        known = row.dropna()
        if known.empty:
            continue
        position = columns.index(known.index[-1])
        value = float(known.iloc[-1])
        for factor in factors[position:]:
            value *= factor
        ultimate[index] = value
    return pd.Series(ultimate)


def _triangle(ctx: Ctx, line: str) -> pd.DataFrame:
    cells = _query(ctx, "claims_triangle")
    cells = cells[cells["line"] == line]
    # Keep only complete calendar quarters.
    last_month = pd.Timestamp(ctx.cfg.as_of).to_period("M") - 1
    last_complete = (last_month.asfreq("Q") if last_month.month % 3 == 0 else last_month.asfreq("Q") - 1).start_time
    cells = cells[cells["calendar_quarter"] <= last_complete]
    table = cells.pivot_table(index="accident_quarter", columns="dev_quarter", values="incurred", aggfunc="sum")
    table = table.sort_index().sort_index(axis=1)
    cumulative = table.fillna(0).cumsum(axis=1)
    for position, quarter in enumerate(cumulative.index):
        periods_known = len(cumulative.index) - position
        cumulative.loc[quarter, [c for c in cumulative.columns if c >= periods_known]] = float("nan")
    cumulative.index = [f"{stamp.year} Q{stamp.quarter}" for stamp in cumulative.index]
    return cumulative


def claims(ctx: Ctx) -> None:
    lines = sorted(_query(ctx, "claims_triangle")["line"].unique())
    line = st.selectbox("Line", lines, index=lines.index("Cyber") if "Cyber" in lines else 0)
    triangle = _triangle(ctx, line)
    if triangle.shape[0] < 3 or triangle.shape[1] < 2:
        ui.html('<div class="fd-empty">Not enough history on this line to project it yet.</div>')
        return
    ultimate = chain_ladder(triangle)
    earned = _query(ctx, "earned_by_line_quarter")
    earned = earned[earned["line"] == line].copy()
    earned.index = [f"{stamp.year} Q{stamp.quarter}" for stamp in earned["accident_quarter"]]
    to_date = triangle.apply(lambda row: row.dropna().iloc[-1], axis=1)
    summary = pd.DataFrame({
        "Earned premium": earned["earned_premium"].reindex(triangle.index),
        "Reported so far": to_date,
        "Projected final": ultimate,
    })
    summary["Loss ratio so far"] = summary["Reported so far"] / summary["Earned premium"]
    summary["Projected loss ratio"] = summary["Projected final"] / summary["Earned premium"]

    newest = summary.dropna().iloc[-1]
    quarter = summary.dropna().index[-1]
    ui.section(f"{line}, {quarter}", "Claims are still arriving")
    ui.figures([
        ("Reported so far", fmt(float(newest["Loss ratio so far"]), "pct"), ""),
        ("Projected final", fmt(float(newest["Projected loss ratio"]), "pct"),
         f"Limit {fmt(_limit(ctx, 'loss_ratio_limit', line), 'pct')}", "modeled"),
        ("Still to be reported", fmt(float(newest["Projected final"] - newest["Reported so far"]), "usd"),
         "", "modeled"),
    ])

    fig = go.Figure()
    gap = {"width": 2, "color": ui.COLORS["page"]}
    fig.add_trace(go.Bar(x=summary.index, y=summary["Loss ratio so far"], name="Reported so far",
                         marker={"color": ui.COLORS["baseline"], "line": gap}))
    fig.add_trace(go.Bar(x=summary.index, y=summary["Projected loss ratio"] - summary["Loss ratio so far"],
                         name="Still to come", marker={"color": ui.tint(ui.COLORS["accent"], 0.2), "line": gap}))
    fig.update_layout(barmode="stack", bargap=0.55)
    limit = _limit(ctx, "loss_ratio_limit", line)
    ui.limit_line(fig, limit, f"Limit {fmt(limit, 'pct')}")
    ui.style_fig(fig, "Loss ratio by the quarter the loss happened", height=300, unit="pct")
    fig.update_layout(barmode="stack", bargap=0.55)
    fig.update_xaxes(type="category", tickformat=None, nticks=len(summary))
    ui.show_fig(fig, key="claims-chart")
    ui.note("Before reinsurance.")

    ui.section("By quarter")
    shown = summary.copy()
    for column in ("Earned premium", "Reported so far", "Projected final"):
        shown[column] = shown[column].map(lambda v: fmt(v, "usd") if pd.notna(v) else "")
    for column in ("Loss ratio so far", "Projected loss ratio"):
        shown[column] = shown[column].map(lambda v: fmt(v, "pct") if pd.notna(v) else "")
    shown = shown.rename(columns={"Earned premium": "Earned", "Reported so far": "Reported", "Projected final": "Projected",
                                  "Loss ratio so far": "Ratio so far", "Projected loss ratio": "Projected ratio"})
    ui.table(shown, modeled=["Projected", "Projected ratio"], index_label="Quarter")

    with st.expander("Claims triangle (reported losses by quarters since the loss)"):
        display = triangle.copy()
        display.columns = [f"Q+{int(column)}" for column in display.columns]
        ui.table(display.map(lambda v: fmt(v, "usd") if pd.notna(v) else ""), index_label="Quarter of loss")


# ---------- New-line evaluation ----------

SHORT_NAMES = ["Restaurants, new state", "AI liability add-on", "Motor truck cargo"]


def newline(ctx: Ctx) -> None:
    ui.page_header("New line")
    labels = SHORT_NAMES[: len(PRESETS)]
    picked = st.segmented_control("Project", labels, default=labels[0], label_visibility="collapsed", key="nl-project")
    key = labels.index(picked) if picked in labels else 0
    preset = PRESETS[key]

    controls, answer = st.columns([2, 3], gap="large")
    with controls:
        ui.section("Assumptions", preset.carrier)
        market = ui.slider("Market premium", 50, 1000, int(preset.market_premium_usd / 1e6), 10, key=f"nl-m-{key}",
                           show=lambda v: f"${v:,}M")
        share = ui.slider("Target share", 0.5, 10.0, preset.target_share * 100, 0.5, key=f"nl-s-{key}",
                          show=lambda v: f"{v:.1f}%")
        loss = ui.slider("Loss ratio", 30, 100, int(round(preset.expected_loss_ratio * 100)), key=f"nl-l-{key}",
                         show=lambda v: f"{v}%")
        expense = ui.slider("Expense ratio", 10, 45, int(round(preset.expense_ratio * 100)), key=f"nl-e-{key}",
                            show=lambda v: f"{v}%")
        with st.expander("More"):
            ramp = ui.slider("Months to target", 6, 36, preset.months_to_target, key=f"nl-r-{key}",
                             show=lambda v: f"{v} mo")
            rate = ui.slider("Price vs market", 0.80, 1.20, preset.rate_index, 0.01, key=f"nl-p-{key}",
                             show=lambda v: f"{v:.2f}x")
            ceded = ui.slider("Ceded to reinsurer", 0, 80, int(round(preset.ceded_share * 100)), 5, key=f"nl-c-{key}",
                              show=lambda v: f"{v}%")
            launch = ui.slider("Launch cost", 0, 5000, int(preset.launch_cost_usd / 1e3), 100, key=f"nl-x-{key}",
                               show=lambda v: f"${v:,}K")

    params = replace(preset, market_premium_usd=market * 1e6, target_share=share / 100, months_to_target=ramp,
                     rate_index=rate, expected_loss_ratio=loss / 100, expense_ratio=expense / 100,
                     ceded_share=ceded / 100, launch_cost_usd=launch * 1e3)
    result = evaluate_line(params)
    call = verdict(result)
    dot = "now" if call == "Do not launch" else "forecast"

    with answer:
        ui.section(preset.name)
        ui.html(f'<div class="fd-headline">{ui.icon_html("alert" if dot == "now" else "check", dot)} {escape(call)}</div>')
        ui.figures([
            ("Combined ratio", fmt(result.combined_ratio, "pct"), "", "modeled"),
            ("Payback", f"Month {result.payback_month}" if result.payback_month else "36+ months",
             "", "modeled"),
            ("Peak capital", fmt(result.peak_capital_usd, "usd"),
             f"At a {fmt(params.max_premium_to_capital, 'ratio')} limit", "modeled"),
        ])
        monthly = result.monthly
        fig = go.Figure(go.Scatter(x=monthly["month"], y=monthly["cumulative_result"], mode="lines",
                                   name="Cumulative result", line={"color": ui.COLORS["data"], "width": 2}))
        ui.limit_line(fig, 0, "Break-even", breach="below")
        if result.payback_month:
            fig.add_trace(go.Scatter(x=[result.payback_month], y=[0], mode="markers", name="Payback",
                                     marker=ui.marker(ui.COLORS["text"]), hoverinfo="skip"))
            fig.add_annotation(text=f"Month {result.payback_month}", x=result.payback_month, y=0, xanchor="right", xshift=-10, yshift=12, showarrow=False,
                               font={"size": 12, "color": ui.COLORS["text"]})
        ui.style_fig(fig, "Cumulative result by month", height=260, unit="usd")
        fig.update_layout(showlegend=False, margin={"t": 36})
        fig.update_xaxes(tickformat=None)
        ui.show_fig(fig, key="newline-chart")

    ui.section("Memo")
    memo = draft_memo(params, result)
    st.markdown(memo.split("\n", 1)[1].replace("\n## ", "\n#### "))
    st.download_button("Download memo", memo, "new-line-memo.md", "text/markdown")
    with st.expander("How the model works"):
        st.markdown(
            "- Written premium ramps on an S-curve to the target share.\n"
            "- A 12-month policy earns one twelfth of its premium each month.\n"
            "- The reinsurer takes its share of premium and losses and pays back the same expense ratio on it.\n"
            "- Expenses are recognized as premium is earned, so loss ratio plus expense ratio is the combined ratio.\n"
            "- Pricing above market lowers the loss ratio in proportion.\n"
            "- Capital needed is the last 12 months of net written premium over the carrier's limit."
        )
