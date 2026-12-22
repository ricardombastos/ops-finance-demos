"""Screens that only make sense for this business. Everything generic lives in engine/pages_common.py."""
from __future__ import annotations

from dataclasses import replace
from html import escape

import pandas as pd
import streamlit as st

from apps.corgi.newline import PRESETS, draft_memo, evaluate_line, verdict
from engine import charts, ui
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
    current = by_line[by_line["period"] == by_line["period"].max()].sort_values("value", ascending=False)
    flagged = {flag.entity: flag.kind for flag in ctx.result.flags if flag.rule_id == "loss_ratio_limit"}
    rows = [{"name": row.entity, "value": float(row.value), "limit": _limit(ctx, "loss_ratio_limit", row.entity),
             "status": flagged.get(row.entity, "ok")} for row in current.itertuples()]
    closest = max(rows, key=lambda row: row["value"] / row["limit"])
    past = closest["value"] > closest["limit"]
    ui.chart(charts.meter_card(f"{closest['name']} is {'past' if past else 'closest to'} its loss ratio limit", rows, "pct"))
    ui.note("Net of reinsurance. Lines under 12 months old are left out.")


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

    ui.section("Written premium", "Latest month")
    ui.chart(charts.mini_grid([
        charts.mini_card(vertical, list(series[["period", "written_premium"]].itertuples(index=False, name=None)), "usd")
        for vertical, series in by_vertical.groupby("vertical")]))

    ui.section("Channels")
    vertical = st.segmented_control("Vertical", verticals, key="growth-vertical", label_visibility="collapsed",
                                    default="Small business" if "Small business" in verticals else verticals[0])
    vertical = vertical or verticals[0]
    mix = premium[premium["vertical"] == vertical].pivot_table(
        index="period", columns="channel", values="written_premium", aggfunc="sum").fillna(0)
    share = mix.div(mix.sum(axis=1), axis=0)
    if "Broker" in share:
        broker = float(share["Broker"].iloc[-1])
        ui.chart(charts.trend_card("Broker share", list(share["Broker"].items()), "pct",
                                   takeaway=f"Brokers sell {fmt(broker, 'pct')} of {vertical.lower()} premium"))

    funnel = _query(ctx, "quote_to_bind_by_channel")
    floor = _limit(ctx, "quote_to_bind", "")
    ui.section("Quotes that become policies", f"Floor {fmt(floor, 'pct')}")
    ui.chart(charts.mini_grid([
        charts.mini_card(channel, list(series[["period", "value"]].itertuples(index=False, name=None)), "pct")
        for channel, series in funnel.groupby("entity")]))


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

    limit = _limit(ctx, "loss_ratio_limit", line)
    known = summary.dropna()
    over = int((known["Projected loss ratio"] > limit).sum())
    ui.chart(charts.columns_card(
        f"{over} of {len(known)} quarters are heading past the {fmt(limit, 'pct')} limit" if over else
        f"Every quarter is heading in under the {fmt(limit, 'pct')} limit",
        [(name, float(row["Loss ratio so far"]), float(row["Projected loss ratio"])) for name, row in known.iterrows()],
        "pct", limit, ("Reported so far", "Still to come")))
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


VERDICT_TONE = {"Launch": "go", "Hold": "wait", "Do not launch": "stop"}


def newline(ctx: Ctx) -> None:
    """Top to bottom at one width: the answer, what it assumes, how the money comes back, the memo."""
    ui.page_header("New line")
    labels = SHORT_NAMES[: len(PRESETS)]
    picked = st.segmented_control("Project", labels, default=labels[0], label_visibility="collapsed", key="nl-project")
    key = labels.index(picked) if picked in labels else 0
    preset = PRESETS[key]

    answer = st.empty()  # filled below, once the sliders are read
    with ui.card("assumptions"):
        ui.section("Assumptions", preset.carrier)
        one, two, three, four = st.columns(4, gap="medium")
        with one:
            market = ui.slider("Market premium", 50, 1000, int(preset.market_premium_usd / 1e6), 10, key=f"nl-m-{key}",
                               show=lambda v: f"${v:,}M")
        with two:
            share = ui.slider("Target share", 0.5, 10.0, preset.target_share * 100, 0.5, key=f"nl-s-{key}",
                              show=lambda v: f"{v:.1f}%")
        with three:
            loss = ui.slider("Loss ratio", 30, 100, int(round(preset.expected_loss_ratio * 100)), key=f"nl-l-{key}",
                             show=lambda v: f"{v}%")
        with four:
            expense = ui.slider("Expense ratio", 10, 45, int(round(preset.expense_ratio * 100)), key=f"nl-e-{key}",
                                show=lambda v: f"{v}%")
        with st.expander("More"):
            one, two, three, four = st.columns(4, gap="medium")
            with one:
                ramp = ui.slider("Months to target", 6, 36, preset.months_to_target, key=f"nl-r-{key}",
                                 show=lambda v: f"{v} mo")
            with two:
                rate = ui.slider("Price vs market", 0.80, 1.20, preset.rate_index, 0.01, key=f"nl-p-{key}",
                                 show=lambda v: f"{v:.2f}x")
            with three:
                ceded = ui.slider("Reinsured", 0, 80, int(round(preset.ceded_share * 100)), 5, key=f"nl-c-{key}",
                                  show=lambda v: f"{v}%")
            with four:
                launch = ui.slider("Launch cost", 0, 5000, int(preset.launch_cost_usd / 1e3), 100, key=f"nl-x-{key}",
                                   show=lambda v: f"${v:,}K")

    params = replace(preset, market_premium_usd=market * 1e6, target_share=share / 100, months_to_target=ramp,
                     rate_index=rate, expected_loss_ratio=loss / 100, expense_ratio=expense / 100,
                     ceded_share=ceded / 100, launch_cost_usd=launch * 1e3)
    result = evaluate_line(params)
    call = verdict(result)
    answer.markdown(ui.answer_html(call, VERDICT_TONE[call], [
        ("Combined ratio", fmt(result.combined_ratio, "pct"), "Under 100% earns"),
        ("Payback", f"Month {result.payback_month}" if result.payback_month else "None", f"Of {params.months} months" if result.payback_month else f"In {params.months} months"),
        ("Peak capital", fmt(result.peak_capital_usd, "usd"), f"At a {fmt(params.max_premium_to_capital, 'ratio')} limit"),
    ]), unsafe_allow_html=True)
    monthly = result.monthly
    points = [(int(month), float(value)) for month, value in zip(monthly["month"], monthly["cumulative_result"])]
    ui.chart(f'<div class="fd-next">{charts.payback_card(points, result.payback_month)}</div>')

    ui.section("Memo")
    memo = draft_memo(params, result)
    st.markdown(memo.split("\n", 1)[1].replace("\n## ", "\n#### "))
    st.download_button("Download memo", memo, "new-line-memo.md", "text/markdown", on_click="ignore")
    with st.expander("How the model works"):
        st.markdown(
            "- Written premium ramps on an S-curve to the target share.\n"
            "- A 12-month policy earns one twelfth of its premium each month.\n"
            "- The reinsurer takes its share of premium and losses and pays back the same expense ratio on it.\n"
            "- Expenses are recognized as premium is earned, so loss ratio plus expense ratio is the combined ratio.\n"
            "- Pricing above market lowers the loss ratio in proportion.\n"
            "- Capital needed is the last 12 months of net written premium over the carrier's limit."
        )
