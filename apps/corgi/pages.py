"""Screens that only make sense for this business. Everything generic lives in engine/pages_common.py."""
from __future__ import annotations

from dataclasses import replace

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from apps.corgi.newline import PRESETS, draft_memo, evaluate_line, verdict
from engine import pages_common as common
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


# ---------- Overview ----------

def overview(ctx: Ctx) -> None:
    ui.page_header(ctx.cfg.display_title, ctx.cfg.subtitle)

    portfolio = _query(ctx, "overview_loss_ratio").dropna()
    latest = float(portfolio["value"].iloc[-1])
    year_ago = float(portfolio["value"].iloc[-13]) if len(portfolio) > 13 else latest
    by_line = _query(ctx, "loss_ratio_by_line")
    current = by_line[by_line["period"] == by_line["period"].max()].sort_values("value")
    flagged = {flag.entity for flag in ctx.result.flags if flag.rule_id == "loss_ratio_limit"}

    left, right = st.columns([2, 3], gap="medium")
    with left:
        with st.container(border=True):
            gap = latest - PLAN_LOSS_RATIO
            side = "above" if gap > 0 else "below"
            ui.big_figure("Net loss ratio, last 3 months", fmt(latest, "pct"),
                          f"Plan {fmt(PLAN_LOSS_RATIO, 'pct')} · {abs(gap) * 100:.1f} points {side} plan · "
                          f"{fmt(year_ago, 'pct')} a year ago")
            trend = go.Figure(go.Scatter(x=portfolio["period"], y=portfolio["value"], mode="lines",
                                         line={"color": ui.COLORS["accent"], "width": 2}, name="Net loss ratio"))
            trend.add_hline(y=PLAN_LOSS_RATIO, line={"color": ui.COLORS["baseline"], "width": 1, "dash": "dash"})
            ui.style_fig(trend, height=190, unit="pct")
            trend.update_xaxes(nticks=4)
            ui.show_fig(trend, key="overview-trend")
        ui.note("Net of the share ceded to the group captive. The dashed line is plan.")
    with right:
        with st.container(border=True):
            limits = [_limit(ctx, "loss_ratio_limit", line) for line in current["entity"]]
            bars = go.Figure(go.Bar(
                x=current["value"], y=current["entity"], orientation="h", name="Loss ratio",
                marker={"color": [ui.COLORS["accent"] if line in flagged else ui.COLORS["baseline"]
                                  for line in current["entity"]]},
                hovertemplate="%{y}: %{x:.1%}<extra></extra>",
            ))
            bars.add_trace(go.Scatter(
                x=limits, y=current["entity"], mode="markers", name="Limit",
                marker={"symbol": "line-ns", "size": 16, "line": {"width": 2, "color": ui.COLORS["text"]}},
                hovertemplate="Limit %{x:.0%}<extra></extra>",
            ))
            ui.style_fig(bars, "Net loss ratio by line, against each line's limit", height=330)
            bars.update_layout(hovermode="closest", showlegend=False)
            bars.update_xaxes(tickformat=".0%", showgrid=True, gridcolor=ui.COLORS["hover"])
            bars.update_yaxes(showgrid=False)
            ui.show_fig(bars, key="overview-lines")
        ui.note("White ticks are limits. A blue bar is a line with a flag. Lines with under 12 months of "
                "history are left out.")

    st.header("Three things to know this week")
    common.top_flags(ctx)

    premium = _query(ctx, "premium_by_vertical_channel")
    last_12 = premium[premium["period"] > premium["period"].max() - pd.DateOffset(months=12)]
    capital = _query(ctx, "premium_to_capital")
    capital_now = capital[capital["period"] == capital["period"].max()]
    st.header("The book")
    first, second, third = st.columns(3)
    with first:
        with st.container(border=True):
            ui.big_figure("Written premium", fmt(last_12["written_premium"].sum(), "usd"),
                          "Last 12 months, all carriers", small=True)
    with second:
        with st.container(border=True):
            broker = last_12[last_12["channel"] == "Broker"]["written_premium"].sum() / last_12["written_premium"].sum()
            ui.big_figure("Through brokers", fmt(broker, "pct"), "Share of that premium", small=True)
    with third:
        with st.container(border=True):
            tightest = capital_now.sort_values("value").iloc[-1]
            ui.big_figure("Premium to capital", fmt(float(tightest["value"]), "ratio"),
                          f"{tightest['entity']}, limit "
                          f"{fmt(_limit(ctx, 'premium_to_capital', tightest['entity']), 'ratio')}", small=True)


# ---------- Growth and mix ----------

def growth(ctx: Ctx) -> None:
    ui.page_header("Growth and mix", "Where premium comes from, and how the route to the customer is shifting.")
    premium = _query(ctx, "premium_by_vertical_channel")
    by_vertical = premium.groupby(["period", "vertical"], as_index=False)["written_premium"].sum()

    st.header("Written premium by vertical")
    verticals = sorted(by_vertical["vertical"].unique())
    for column, vertical in zip(st.columns(len(verticals)), verticals):
        series = by_vertical[by_vertical["vertical"] == vertical]
        with column:
            with st.container(border=True):
                ui.big_figure(vertical, fmt(float(series["written_premium"].iloc[-1]), "usd"), "Latest month",
                              small=True)
                line = go.Figure(go.Scatter(x=series["period"], y=series["written_premium"], mode="lines",
                                            line={"color": ui.COLORS["accent"], "width": 2}, name=vertical))
                ui.style_fig(line, height=170, unit="usd")
                line.update_xaxes(nticks=3)
                ui.show_fig(line, key=f"growth-{vertical}")

    st.header("Channel mix")
    left, right = st.columns(2, gap="medium")
    with left:
        with st.container(border=True):
            vertical = st.selectbox("Vertical", verticals, index=verticals.index("Small business")
                                    if "Small business" in verticals else 0)
            mix = premium[premium["vertical"] == vertical].pivot_table(
                index="period", columns="channel", values="written_premium", aggfunc="sum").fillna(0)
            share = mix.div(mix.sum(axis=1), axis=0)
            fig = go.Figure()
            if "Broker" in share:
                fig.add_trace(go.Scatter(x=share.index, y=share["Broker"], name="Broker", mode="lines+markers",
                                         line={"color": ui.COLORS["accent"], "width": 2}))
            direct = share.drop(columns=[c for c in ("Broker",) if c in share]).sum(axis=1)
            fig.add_trace(go.Scatter(x=share.index, y=direct, name="Direct and partner", mode="lines+markers",
                                     line={"color": ui.COLORS["baseline"], "width": 2}))
            ui.show_fig(ui.style_fig(fig, "Share of written premium", unit="pct"), key="growth-mix")
    with right:
        with st.container(border=True):
            funnel = _query(ctx, "quote_to_bind_by_channel")
            palette = {"Broker": ui.COLORS["accent"], "Direct": ui.COLORS["green"], "Partner": ui.COLORS["baseline"]}
            fig = go.Figure()
            for channel, series in funnel.groupby("entity"):
                fig.add_trace(go.Scatter(x=series["period"], y=series["value"], name=channel, mode="lines",
                                         line={"color": palette.get(channel, ui.COLORS["baseline"]), "width": 2}))
            fig.add_hline(y=_limit(ctx, "quote_to_bind", ""),
                          line={"color": ui.COLORS["baseline"], "width": 1, "dash": "dash"})
            ui.show_fig(ui.style_fig(fig, "Quote-to-bind rate by channel", unit="pct"), key="growth-funnel")
            ui.note("The dashed line is the floor that raises a flag.")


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
    ui.page_header("Claims development", "Recent quarters always look better than they are, because claims are "
                                         "still coming in. This projects each quarter to where it should land.")
    lines = sorted(_query(ctx, "claims_triangle")["line"].unique())
    line = st.selectbox("Line", lines, index=lines.index("Cyber") if "Cyber" in lines else 0)
    triangle = _triangle(ctx, line)
    if triangle.shape[0] < 3 or triangle.shape[1] < 2:
        ui.tile('<div class="fd-flag-text">Not enough history on this line to project it yet.</div>')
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
    first, second, third = st.columns(3)
    with first:
        with st.container(border=True):
            ui.big_figure(f"{quarter}, reported so far", fmt(float(newest["Loss ratio so far"]), "pct"),
                          "What the books show today", small=True)
    with second:
        with st.container(border=True):
            ui.big_figure(f"{quarter}, projected final", fmt(float(newest["Projected loss ratio"]), "pct"),
                          f"Limit {fmt(_limit(ctx, 'loss_ratio_limit', line), 'pct')}", small=True)
    with third:
        with st.container(border=True):
            ui.big_figure("Still to be reported", fmt(float(newest["Projected final"] - newest["Reported so far"]), "usd"),
                          f"Losses from {quarter} not in the books yet", small=True)

    with st.container(border=True):
        fig = go.Figure()
        fig.add_trace(go.Bar(x=summary.index, y=summary["Loss ratio so far"], name="Reported so far",
                             marker={"color": ui.COLORS["baseline"]}))
        fig.add_trace(go.Scatter(x=summary.index, y=summary["Projected loss ratio"], name="Projected final",
                                 mode="lines+markers", line={"color": ui.COLORS["accent"], "width": 2}))
        fig.add_hline(y=_limit(ctx, "loss_ratio_limit", line),
                      line={"color": ui.COLORS["baseline"], "width": 1, "dash": "dash"})
        ui.style_fig(fig, f"{line}: loss ratio by the quarter the loss happened", height=340, unit="pct")
        fig.update_xaxes(type="category", tickformat=None, nticks=len(summary))
        ui.show_fig(fig, key="claims-chart")
    ui.note("Before reinsurance, through the last complete quarter. The dashed line is the line's limit. "
            "The gap between bar and line is what has not been reported yet.")

    st.header("By quarter")
    shown = summary.copy()
    for column in ("Earned premium", "Reported so far", "Projected final"):
        shown[column] = shown[column].map(lambda v: fmt(v, "usd") if pd.notna(v) else "")
    for column in ("Loss ratio so far", "Projected loss ratio"):
        shown[column] = shown[column].map(lambda v: fmt(v, "pct") if pd.notna(v) else "")
    st.dataframe(shown, width="stretch")

    st.header("Claims triangle")
    ui.note("Reported losses to date. Rows are the quarter the loss happened, columns are quarters since then.")
    display = triangle.copy()
    display.columns = [f"Q+{int(column)}" for column in display.columns]
    st.dataframe(display.map(lambda v: fmt(v, "usd") if pd.notna(v) else ""), width="stretch")


# ---------- New-line evaluation ----------

def newline(ctx: Ctx) -> None:
    ui.page_header("New-line evaluation", "Should we launch this? Move the assumptions and read the answer.")
    names = [preset.name for preset in PRESETS]
    preset = PRESETS[names.index(st.selectbox("Project", names))]
    key = names.index(preset.name)

    with st.container(border=True):
        a, b, c, d = st.columns(4)
        market = a.slider("Market premium ($M)", 50, 1000, int(preset.market_premium_usd / 1e6), 10, key=f"nl-m-{key}")
        share = b.slider("Target share", 0.5, 10.0, preset.target_share * 100, 0.5, format="%.1f%%", key=f"nl-s-{key}")
        ramp = c.slider("Months to target", 6, 36, preset.months_to_target, key=f"nl-r-{key}")
        rate = d.slider("Price vs market", 0.80, 1.20, preset.rate_index, 0.01, key=f"nl-p-{key}")
        e, f, g, h = st.columns(4)
        loss = e.slider("Expected loss ratio", 30, 100, int(round(preset.expected_loss_ratio * 100)), format="%d%%",
                        key=f"nl-l-{key}")
        expense = f.slider("Expense ratio", 10, 45, int(round(preset.expense_ratio * 100)), format="%d%%",
                           key=f"nl-e-{key}")
        ceded = g.slider("Ceded to reinsurer", 0, 80, int(round(preset.ceded_share * 100)), 5, format="%d%%",
                         key=f"nl-c-{key}")
        launch = h.slider("Launch cost ($K)", 0, 5000, int(preset.launch_cost_usd / 1e3), 100, key=f"nl-x-{key}")

    params = replace(preset, market_premium_usd=market * 1e6, target_share=share / 100, months_to_target=ramp,
                     rate_index=rate, expected_loss_ratio=loss / 100, expense_ratio=expense / 100,
                     ceded_share=ceded / 100, launch_cost_usd=launch * 1e3)
    result = evaluate_line(params)
    call = verdict(result)
    dot = {"Launch": ui.COLORS["green"], "Hold": ui.COLORS["medium"], "Do not launch": ui.COLORS["high"]}[call]

    left, right = st.columns([2, 3], gap="medium")
    with left:
        with st.container(border=True):
            ui.html(ui.badge(call, dot))
            ui.big_figure("Combined ratio over 3 years", fmt(result.combined_ratio, "pct"),
                          "Under 100% means the line makes an underwriting profit")
        first, second = st.columns(2)
        with first:
            with st.container(border=True):
                ui.big_figure("Payback", f"Month {result.payback_month}" if result.payback_month else "36+ mo",
                              "When cumulative result turns positive", small=True)
        with second:
            with st.container(border=True):
                ui.big_figure("Peak capital", fmt(result.peak_capital_usd, "usd"),
                              f"At a {fmt(params.max_premium_to_capital, 'ratio')} limit", small=True)
    with right:
        with st.container(border=True):
            monthly = result.monthly
            fig = go.Figure(go.Scatter(x=monthly["month"], y=monthly["cumulative_result"], mode="lines",
                                       name="Cumulative result", line={"color": ui.COLORS["accent"], "width": 2}))
            fig.add_hline(y=0, line={"color": ui.COLORS["baseline"], "width": 1, "dash": "dash"})
            if result.payback_month:
                fig.add_trace(go.Scatter(x=[result.payback_month], y=[0], mode="markers", name="Payback",
                                         marker={"color": ui.COLORS["green"], "size": 9}))
            ui.style_fig(fig, "Cumulative underwriting result by month", height=330, unit="usd")
            fig.update_layout(showlegend=False)
            fig.update_xaxes(title_text="Months since launch")
            ui.show_fig(fig, key="newline-chart")

    st.header("Memo")
    memo = draft_memo(params, result)
    with st.container(border=True):
        st.markdown(memo.replace("# ", "### ", 1).replace("\n## ", "\n#### "))
    st.download_button("Download memo", memo, "new-line-memo.md", "text/markdown")
    with st.expander("Model assumptions"):
        st.markdown(
            "- Written premium ramps on an S-curve to the target share.\n"
            "- A 12-month policy earns one twelfth of its premium each month.\n"
            "- The reinsurer takes its share of premium and losses and pays back the same expense ratio on it.\n"
            "- Pricing above market lowers the loss ratio in proportion.\n"
            "- Capital needed is the last 12 months of net written premium over the carrier's limit."
        )
