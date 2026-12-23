"""Screens that only make sense for this business. Everything generic lives in engine/pages_common.py."""
from __future__ import annotations

from dataclasses import replace

import pandas as pd
import streamlit as st

from apps.pika.growth import (STEPS, TESTS, Channel, Reading, Test, diagnose as split_cost, move_budget, move_verdict,
                              read_test)
from engine import charts, ui
from engine.rules import fmt
from engine.shell import Ctx
from engine.sources import load_sql

APP = "pika"
MONTHS_BACK = 6


def _query(ctx: Ctx, name: str) -> pd.DataFrame:
    frame = ctx.source.query(load_sql(APP, name))
    frame["period"] = pd.to_datetime(frame["period"])
    return frame


def _money(value: float) -> str:
    """Whole dollars, with the sign in front."""
    return f"{'-' if value < 0 else ''}${abs(value):,.0f}"


def _signed(value: float) -> str:
    return _money(value) if round(value) <= 0 else f"+{_money(value)}"


# ---------- Next dollar ----------

def _channels(ctx: Ctx) -> tuple[pd.Timestamp, list[Channel]]:
    """The latest month, best return first."""
    frame = _query(ctx, "ad_return")
    month = frame["period"].max()
    rows = [Channel(row.entity, float(row.spend), float(row.revenue), float(row.squares), int(row.payments),
                    float(row.reported) * float(row.spend))
            for row in frame[frame["period"] == month].dropna().itertuples()]
    return month, sorted(rows, key=lambda row: row.value, reverse=True)


def draft_recap(month, channels: list[Channel], source: Channel, move, call: str, fade: float) -> str:
    """The short note a founder can act on. Every figure comes from the table above it."""
    best = channels[0]
    looked_best = max(channels, key=lambda row: row.reported_value)
    lines = [f"# Ad budget, {month:%B %Y}", ""]
    if looked_best.name != best.name:
        lines += [f"**{looked_best.name} looks best in the reports, but it is not.** Some of its payments were sent twice. "
                  f"Counted once, it returns {fmt(looked_best.value, 'ratio')} and not {fmt(looked_best.reported_value, 'ratio')}. "
                  f"{best.name} returns {fmt(best.value, 'ratio')}.", ""]
    else:
        lines += [f"**{best.name} returns the most:** {fmt(best.value, 'ratio')} on each ad dollar.", ""]
    change = f"about {_signed(move.revenue)} a month in first payments (95% range {_signed(move.low)} to {_signed(move.high)})"
    lines += {
        "Move it": [f"**Do:** move {_money(move.amount)} a month from {source.name} to {best.name}. Expect {change}."],
        "Test it first": [f"**Do:** try {_money(move.amount)} for two weeks before moving it for good. The estimate is {change}, "
                          "so it could still be luck."],
        "Leave it": [f"**Do:** leave the budget where it is. Moving {_money(move.amount)} gives {change}."],
    }[call]
    if call == "Move it" and looked_best.name not in (best.name, source.name):
        other = move_budget(source, looked_best, move.amount, fade)
        lines += ["", f"The same money sent to {looked_best.name} would bring about {_signed(other.revenue)}."]
    return "\n".join([*lines, "", "_Drafted from the inputs above. All figures are illustrative._"])


MOVE_TONE = {"Move it": "go", "Test it first": "wait", "Leave it": "stop"}


def next_dollar(ctx: Ctx) -> None:
    """Top to bottom: the answer, why the reports disagree, what would change it, the note."""
    ui.page_header("Next dollar")
    month, channels = _channels(ctx)
    if len(channels) < 2:
        ui.html('<div class="fd-empty">This screen compares channels, so it needs at least two.</div>')
        return
    best, source = channels[0], channels[-1]
    looked_best = max(channels, key=lambda row: row.reported_value)

    answer = st.empty()  # filled below, once the sliders are read
    rows = [(row.name, row.value, row.reported_value) for row in channels]
    title = (f"{looked_best.name} looks best until each payment is counted once" if looked_best.name != best.name
             else f"{best.name} returns the most per ad dollar")
    floor = next(rule for rule in ctx.rules if rule.id == "ad_return").limit_for("", ctx.overrides)
    ui.chart(charts.columns_card(title, rows, "ratio", floor, ("Counted once", "Counted twice"), limit_name="Floor",
                                 total_word="reported", rest="gc-solid" if ui.mode() == "dark" else "gc-marked"))

    with ui.card("move"):
        ui.section("Move budget", f"From {source.name} to {best.name}")
        one, two = st.columns(2, gap="medium")
        with one:
            amount = ui.slider("Each month", 1_000, 10_000, 5_000, 500, key="nd-amount", show=_money)
        with two:
            fade = ui.slider("Extra spend works", 0.4, 1.0, 0.7, 0.05, key="nd-fade", show=lambda v: f"{(2**v - 1) * 100:.0f}%",
                             note="as well, when a budget doubles")
    amount = min(amount, source.spend * 0.9)
    move = move_budget(source, best, amount, fade)
    call = move_verdict(move)
    answer.markdown(ui.answer_html(call, MOVE_TONE[call], [
        ("Next dollar goes to", best.name, f"Returns {fmt(best.value, 'ratio')}"),
        ("Taken from", source.name, f"Returns {fmt(source.value, 'ratio')}"),
        ("First payments a month", _signed(move.revenue), f"{_signed(move.low)} to {_signed(move.high)}"),
    ]), unsafe_allow_html=True)

    ui.section("By channel", f"{month:%B %Y}")
    ui.table(pd.DataFrame({
        "Spend": [fmt(row.spend, "usd") for row in channels],
        "Paying users": [fmt(row.payers, "count") for row in channels],
        "Cost of one": [_money(row.spend / row.payers) for row in channels],
        "Reported": [fmt(row.reported_value, "ratio") for row in channels],
        "Counted once": [fmt(row.value, "ratio") for row in channels],
        "95% range": ["{:.2f}x to {:.2f}x".format(*row.range_95()) for row in channels],
    }, index=[row.name for row in channels]), index_label="Channel")
    ui.note("Return is first payments only. Renewals come on top, so under 1.00x is not a loss.")

    ui.section("Note for the team")
    memo = draft_recap(month, channels, source, move, call, fade)
    st.markdown(memo.split("\n", 1)[1].replace("$", "\\$"))
    st.download_button("Download note", memo, "ad-budget.md", "text/markdown", on_click="ignore")
    with st.expander("How the model works"):
        st.markdown(
            "- A payment counts once, matched on its payment ID, even if the browser and the server both sent it.\n"
            "- Extra spend brings less each time. The slider sets how much a doubled budget would add (my assumption).\n"
            "- The 95% range covers luck in how many people pay and which plan they pick. It does not cover a change in the market.\n"
            "- \"Move it\" needs the whole range above zero. If only the middle is above zero, the answer is to test."
        )


# ---------- Diagnose ----------

ADVICE = {
    "view_price": "Views cost more. Check audience overlap and the auction before touching the ads.",
    "click_rate": "Fewer people click. New ads come first. The page and the product are doing their part.",
    "signup_rate": "People still click, then leave. Fix the page before paying for more visits.",
    "paid_rate": "People still sign up, then do not pay. Look at the first video and the plans page, not the ads.",
}


def _step_value(name: str, value: float) -> str:
    return f"${value:.2f}" if name == "view_price" else fmt(value, "rate") if name == "click_rate" else fmt(value, "pct")


def diagnose(ctx: Ctx) -> None:
    """One channel at a time: did the ad, the page or the product change what a paying user costs?"""
    ui.page_header("Diagnose")
    frame = _query(ctx, "cost_steps").dropna()
    months = sorted(frame["period"].unique())
    now, then = months[-1], months[max(len(months) - 1 - MONTHS_BACK, 0)]
    results = {}
    for channel, group in frame.groupby("entity"):
        by_month = group.set_index("period")
        if now in by_month.index and then in by_month.index:
            before, after = by_month.loc[then, list(STEPS)].to_dict(), by_month.loc[now, list(STEPS)].to_dict()
            results[channel] = (split_cost(before, after), before, after, by_month)
    names = sorted(results, key=lambda name: results[name][0].change, reverse=True)
    picked = st.segmented_control("Channel", names, default=names[0], label_visibility="collapsed", key="dg-channel") or names[0]
    result, before, after, by_month = results[picked]
    since = f"{pd.Timestamp(then):%B}"

    if result.cause:
        share = result.effects[result.cause] / result.change
        reason = ("Main cause", f"{min(share, 1) * 100:.0f}%", "Share of the change")
        call = STEPS[result.cause][0]
    else:
        reason = ("Main cause", "None", "The cost moved less than 5%")
        call = "Steady"
    tone = "go" if not result.cause or result.change < 0 else "stop"
    ui.html(ui.answer_html(call, tone, [
        ("Cost of a paying user", _money(result.after), f"{_money(result.before)} in {since}"),
        ("Change", _signed(result.change), f"Since {since}"),
        reason,
    ]))
    if result.cause and result.change > 0:
        ui.note(ADVICE[result.cause])

    ui.chart(charts.mini_grid([
        charts.mini_card(STEPS[name][1], list(by_month[name].items()), unit)
        for name, unit in (("click_rate", "rate"), ("signup_rate", "pct"), ("paid_rate", "pct"))
    ]))
    ui.section("Where the change came from", picked)
    ui.table(pd.DataFrame({
        "Measured by": [STEPS[name][1] for name in STEPS],
        since: [_step_value(name, before[name]) for name in STEPS],
        "Now": [_step_value(name, after[name]) for name in STEPS],
        "Effect on cost": [f"{result.effects[name]:+.2f}".replace("+", "+$").replace("-", "-$") for name in STEPS],
    }, index=[STEPS[name][0] for name in STEPS]), index_label="Step")
    ui.note(f"The four effects add up to the full change, {_signed(result.change)}. They show where the cost moved, not why.")


# ---------- A/B check ----------

TEST_TONE = {"Ship B": "go", "Keep A": "stop", "No winner": "wait", "Keep running": "wait", "Fix the split": "stop"}


def _chance(value: float) -> str:
    return "<0.1%" if value < 0.001 else f"{value * 100:.1f}%"


def explain_test(test: Test, reading: Reading, smallest_lift: float) -> str:
    share = test.visitors_a / (test.visitors_a + test.visitors_b)
    short = max(reading.needed - min(test.visitors_a, test.visitors_b), 0)
    often = _chance(reading.chance).replace("<", "less than ")
    return {
        "Fix the split": f"Version A got {share * 100:.1f}% of visitors when it should get half. A fair split would almost never land there, "
                         "so some visitors are missing. Any winner here could come from who is missing.",
        "Keep running": f"A {smallest_lift * 100:.0f}% lift needs {reading.needed:,} visitors per version, so each side needs {short:,} more. "
                        + ("The lead passes the usual 5% test today. Early leads often do, then shrink." if reading.chance < 0.05
                           else "There is no clear lead yet."),
        "No winner": f"The test is big enough to catch a {smallest_lift * 100:.0f}% lift and did not find one. Pick the version that is easier to run.",
        "Ship B": f"The split is fair, the test is big enough, and luck alone would give a gap this wide {often} of the time.",
        "Keep A": f"The split is fair, the test is big enough, and B does worse. Luck alone would give a gap this wide {often} of the time.",
    }[reading.verdict]


def ab_check(ctx: Ctx) -> None:
    """Three questions in the order they matter: is the split sound, is it big enough, is it more than luck."""
    ui.page_header("A/B check")
    labels = [test.name for test in TESTS]
    picked = st.segmented_control("Example", labels, default=labels[0], label_visibility="collapsed", key="ab-test")
    key = labels.index(picked) if picked in labels else 0
    preset = TESTS[key]

    answer = st.empty()
    with ui.card("ab"):
        ui.section("The test", "Visitors and sign-up rate per version")
        left, right = st.columns(2, gap="medium")
        with left:
            visitors_a = ui.slider("Visitors, A", 500, 40_000, preset.visitors_a, 10, key=f"ab-va-{key}", show=lambda v: f"{v:,}")
            rate_a = ui.slider("Sign up, A", 1.0, 40.0, preset.rate_a * 100, 0.1, key=f"ab-ra-{key}", show=lambda v: f"{v:.1f}%")
        with right:
            visitors_b = ui.slider("Visitors, B", 500, 40_000, preset.visitors_b, 10, key=f"ab-vb-{key}", show=lambda v: f"{v:,}")
            rate_b = ui.slider("Sign up, B", 1.0, 40.0, preset.rate_b * 100, 0.1, key=f"ab-rb-{key}", show=lambda v: f"{v:.1f}%")
        smallest = ui.slider("Smallest lift worth having", 3, 30, 10, key=f"ab-lift-{key}", show=lambda v: f"{v}%") / 100

    test = replace(preset, visitors_a=visitors_a, visitors_b=visitors_b, rate_a=rate_a / 100, rate_b=rate_b / 100)
    reading = read_test(test, smallest)
    answer.markdown(ui.answer_html(reading.verdict, TEST_TONE[reading.verdict], [
        ("B against A", f"{reading.lift * 100:+.1f}%", f"{reading.low * 100:+.1f} to {reading.high * 100:+.1f} points"),
        ("Chance it is luck alone", _chance(reading.chance), "Under 5% passes"),
        ("Visitors per version", f"{min(visitors_a, visitors_b):,}", f"{reading.needed:,} needed"),
    ]) + f'<div class="fd-note" style="margin:12px 0">{explain_test(test, reading, smallest)}</div>', unsafe_allow_html=True)

    fair = reading.verdict != "Fix the split"
    enough = min(visitors_a, visitors_b) >= reading.needed
    ui.section("Checks, in this order")
    ui.table(pd.DataFrame({
        "Reading": [f"{visitors_a:,} and {visitors_b:,}", f"{min(visitors_a, visitors_b):,} of {reading.needed:,}", _chance(reading.chance)],
        "Result": ["Pass" if fair else "Fail", "Pass" if enough else "Not yet", "Pass" if reading.chance < 0.05 else "Not shown"],
    }, index=["Is the split fair?", "Is it big enough?", "Is it more than luck?"]), index_label="Question")
    ui.note(f"{charts.ILLUSTRATIVE}. Later checks do not count until the earlier ones pass.")
    with st.expander("How the math works"):
        st.markdown(
            "- Fair split: a chi-square test against half and half. Under a 0.1% chance is treated as a fault.\n"
            "- Big enough: visitors needed to catch the smallest lift four times out of five, at 95% confidence.\n"
            "- More than luck: a two-sided test on the two sign-up rates. The range is the 95% interval of the difference.\n"
            "- Set the smallest lift before the test starts. Changing it after seeing the result defeats the check."
        )
