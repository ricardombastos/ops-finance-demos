"""Screens that only make sense for this business. Everything generic lives in engine/pages_common.py."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import replace

import pandas as pd
import streamlit as st

from apps.lance.rollout import HOTELS_PER_PAIR_MONTH, INSTALL_COST, MOST_PAIRS, PRESETS, draft_memo, plan, verdict
from engine import charts, ui
from engine.pages_common import short_label
from engine.rules import fmt
from engine.shell import Ctx
from engine.sources import load_sql

APP = "lance"


def _query(ctx: Ctx, name: str) -> pd.DataFrame:
    frame = ctx.source.query(load_sql(APP, name))
    if "period" in frame:
        frame["period"] = pd.to_datetime(frame["period"])
    return frame


def _vendor_share(ctx: Ctx) -> float:
    costs = _query(ctx, "vendor_costs")
    return float(costs[costs["period"] == costs["period"].max()]["value"].sum())


def _day(value) -> str:
    return f"{value:%b} {value.day}"


# ---------- Weekly brief ----------

def _shared_accounts(ctx: Ctx) -> list[tuple[str, list]]:
    """Hotel groups with more than one warning. Each owner sees only their own, so nobody sees the account."""
    found = defaultdict(list)
    groups = {rule.id for rule in ctx.rules if rule.entity_label == "Hotel group"}
    for item in ctx.tracked:
        if item.rule_id in groups and item.status != "ok":
            found[item.entity].append(item)
    return [(name, items) for name, items in found.items() if len(items) > 1]


def _warning_card(item, rule) -> str:
    word = "limit" if rule.op == ">" else "floor"
    where = f"reaches the {word} around {_day(item.date_expected)}" if item.date_expected else f"past the {word}"
    return charts.trend_card(short_label(rule), item.history, rule.unit, limit=item.limit,
                             breach="above" if rule.op == ">" else "below", status=item.status,
                             landing=item.date_expected if item.status == "forecast" else None,
                             takeaway=f"{short_label(rule)}: {where}")


def draft_brief(ctx: Ctx, company: pd.DataFrame, vendor_share: float) -> str:
    """The Monday note for the CEO. Every figure and every ask comes from the data and the flags."""
    now, before = company.iloc[-1], company.iloc[-2]
    lines = [
        f"# Week of {ctx.cfg.as_of:%B} {ctx.cfg.as_of.day}",
        "",
        "## Where we are",
        f"- {int(now['live'])} hotels live, up from {int(before['live'])} a month earlier. {int(now['waiting'])} signed and waiting.",
        f"- {fmt(now['billed'], 'usd')} billed in {now['period']:%B}, up from {fmt(before['billed'], 'usd')}."
        if now["billed"] > before["billed"] else
        f"- {fmt(now['billed'], 'usd')} billed in {now['period']:%B}, against {fmt(before['billed'], 'usd')} the month before.",
        f"- Vendors take {fmt(vendor_share, 'pct')} of that.",
    ]
    if ctx.result.flags:
        lines += ["", "## Needs a decision"]
        rules = {rule.id: rule for rule in ctx.rules}
        for flag in ctx.result.flags:
            rule = rules[flag.rule_id]
            when = f"on pace to cross it around {_day(flag.date_expected)}" if flag.kind == "forecast" else "already past it"
            word = "limit" if flag.op == ">" else "floor"
            lines.append(f"- **{flag.entity}, {short_label(rule).lower()}.** {fmt(flag.actual, flag.unit)} against a "
                         f"{word} of {fmt(flag.threshold, flag.unit)}, {when}. {flag.action}. {flag.owner}")
    for name, items in _shared_accounts(ctx):
        often = "twice" if len(items) == 2 else f"{len(items)} times"
        lines += ["", "## One conversation", f"- {name} appears {often} above. Make it one call, with one person leading."]
    return "\n".join([*lines, "", "_Drafted from the flagged data. All figures are illustrative._"])


def brief(ctx: Ctx) -> None:
    ui.page_header("Weekly brief")
    company = _query(ctx, "company_by_month")
    vendor_share = _vendor_share(ctx)

    def series(column: str) -> list:
        return list(company[["period", column]].itertuples(index=False, name=None))

    ui.chart(charts.mini_grid([
        charts.mini_card("Hotels live", series("live"), "count"),
        charts.mini_card("Billed this month", series("billed"), "usd"),
        charts.mini_card("Waiting to go live", series("waiting"), "count"),
    ]))

    rules = {rule.id: rule for rule in ctx.rules}
    for name, items in _shared_accounts(ctx):
        owners = {rules[item.rule_id].owner for item in items}
        ui.section(f"{name} has {len(items)} warnings with {len(owners)} owner{'' if len(owners) == 1 else 's'}", "One call, not two")
        for column, item in zip(st.columns(len(items), gap="medium"), items):
            with column:
                ui.chart(_warning_card(item, rules[item.rule_id]))
        ui.note("They moved in the same months. That does not show one caused the other.")

    ui.section("Hotel groups", f"{company['period'].iloc[-1]:%B %Y}")
    groups = _query(ctx, "group_summary").set_index("hotel_group")
    ui.table(pd.DataFrame({
        "Live": groups["live"].map(lambda v: fmt(v, "count")),
        "Waiting": groups["waiting"].map(lambda v: fmt(v, "count")),
        "Billed": groups["billed"].map(lambda v: fmt(v, "usd") if pd.notna(v) else ""),
        "Calls resolved": groups["resolved_share"].map(lambda v: fmt(v, "pct") if pd.notna(v) else ""),
        "Late invoices": groups["late_share"].map(lambda v: fmt(v, "pct") if pd.notna(v) else ""),
    }), index_label="Group")

    ui.section("Note to the CEO")
    memo = draft_brief(ctx, company, vendor_share)
    st.markdown(memo.split("\n", 1)[1].replace("\n## ", "\n#### "))
    st.download_button("Download note", memo, "weekly-brief.md", "text/markdown", on_click="ignore")


# ---------- New hotel group ----------

VERDICT_TONE = {"Commit": "go", "Phase it": "wait", "Move the date": "stop"}
NUMBERS = {1: "One pair", 2: "Two pairs", 3: "Three pairs", 4: "Four pairs"}


def _crew_title(result, promised: int) -> str:
    if result.pairs_needed > MOST_PAIRS:
        return f"Even {MOST_PAIRS} install pairs miss week {promised}"
    if result.pairs_needed == 1:
        return f"One install pair makes week {promised}"
    return f"It takes {NUMBERS[result.pairs_needed].lower().replace('pair', 'install pair')} to make week {promised}"


# One small hotel in the same line as the drawing on Monitor.
HOTEL = ('<svg viewBox="0 0 44 50" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linejoin="round" aria-hidden="true">'
         '<path d="M4 12h36v38H4zM2 9h40v3H2zM14 9V4h16v5M9 17h6v7H9zM19 17h6v7h-6zM29 17h6v7h-6zM9 29h6v7H9zM19 29h6v7h-6zM29 29h6v7h-6z'
         'M17 50V41h10v9M22 41v9"/></svg>')


def street_html(on_time: int, hotels: int, week: int) -> str:
    """Every hotel in the group, one drawing each: ink when it is live by the promised week, faint when it is not."""
    across = hotels if hotels <= 16 else -(-hotels // (2 if hotels <= 40 else 3))
    across = max(across, 8)
    drawn = "".join(f'<div class="ln-hotel{"" if index < on_time else " late"}">{HOTEL}</div>' for index in range(hotels))
    late = hotels - on_time
    key = [f"<span><b>{on_time}</b> live by week {week}</span>"] + ([f"<span><b>{late}</b> later</span>"] if late else [])
    label = f"{on_time} of {hotels} hotels live by week {week}"
    return (f'<div class="ln-street" role="img" aria-label="{label}"><div class="ln-hotels" style="--ln-w:{100 / across:.4f}%">{drawn}</div>'
            f'<div class="ln-key">{"".join(key)}</div></div>')


def rollout(ctx: Ctx) -> None:
    """Top to bottom at one width: the answer, what it assumes, what would change it, the memo."""
    ui.page_header("New hotel group")
    labels = [preset.name for preset in PRESETS]
    picked = st.segmented_control("Group", labels, default=labels[0], label_visibility="collapsed", key="ro-group")
    key = labels.index(picked) if picked in labels else 0
    preset = PRESETS[key]
    waiting = int(_query(ctx, "company_by_month")["waiting"].iloc[-1])

    answer = st.empty()  # both filled below, once the sliders are read
    street = st.empty()
    with ui.card("rollout"):
        ui.section("Can we promise this date?", f"{waiting} hotel{'' if waiting == 1 else 's'} already waiting")
        one, two, three, four = st.columns(4, gap="medium")
        with one:
            hotels = ui.slider("Hotels", 1, 60, preset.hotels, key=f"ro-h-{key}")
        with two:
            weeks = ui.slider("Promised in", 2, 26, preset.promised_weeks, key=f"ro-w-{key}", show=lambda v: f"{v} weeks")
        with three:
            pairs = ui.slider("Install pairs", 1, MOST_PAIRS, preset.pairs, key=f"ro-p-{key}")
        with four:
            price = ui.slider("Price a month", 2_000, 5_000, int(preset.monthly_price), 100, key=f"ro-m-{key}",
                              show=lambda v: f"${v:,}")

    group = replace(preset, hotels=hotels, promised_weeks=weeks, pairs=pairs, monthly_price=float(price), waiting=waiting,
                    vendor_share=_vendor_share(ctx))
    result = plan(group)
    call = verdict(result)
    answer.markdown(ui.answer_html(call, VERDICT_TONE[call], [
        ("Live on time", f"{result.on_time} of {hotels}", f"By week {weeks}"),
        ("Last hotel live", f"Week {-int(-result.weeks // 1)}", f"Promised week {weeks}"),
        ("New revenue", fmt(result.monthly_revenue, "usd"), "A month, all live"),
    ]), unsafe_allow_html=True)

    street.markdown(street_html(result.on_time, hotels, weeks), unsafe_allow_html=True)

    rows = [{"name": NUMBERS[count], "value": needed, "limit": float(weeks), "status": "now" if needed > weeks else "ok"}
            for count, needed in result.weeks_by_pairs.items()]
    ui.chart(f'<div class="fd-next">{charts.meter_card(_crew_title(result, weeks), rows, "weeks", "Weeks until the last hotel is live")}</div>')

    ui.section("Memo")
    memo = draft_memo(group, result)
    st.markdown(memo.split("\n", 1)[1].replace("\n## ", "\n#### "))
    st.download_button("Download memo", memo, "hotel-group-memo.md", "text/markdown", on_click="ignore")
    with st.expander("How the model works"):
        st.markdown(
            f"- Install crews travel in pairs, and a pair finishes {HOTELS_PER_PAIR_MONTH} hotels a month (my assumption).\n"
            "- Hotels already signed and waiting go first. No other group signs in the meantime.\n"
            f"- An install costs ${INSTALL_COST:,} in crew time and travel (my assumption).\n"
            "- A hotel is billed once it is live, and vendors keep their current share of revenue."
        )
