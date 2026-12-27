"""Pika's board: what is measured, and which blocks go on which page. The kit in kit/ draws it.

Everything a visitor can change is either added up from `facts` in the browser or looked up in a table worked out
here, so no formula lives in two places. The A/B check is the one exception, and a test compares both versions.
"""
from __future__ import annotations

import pandas as pd

from apps.pika.growth import STEPS, TESTS, Channel, diagnose, move_budget, move_verdict
from engine.bi import block, board_page, shared_pages
from engine.rules import fmt
from engine.shell import Ctx
from engine.sources import load_sql

APP = "pika"
MONTHS_BACK = 6
COUNTS = ["spend", "views", "clicks", "visits", "signups", "paid", "reported_paid", "revenue", "reported"]

READINGS = [{"id": "reported", "label": "As reported"}, {"id": "once", "label": "Counted once"}]
MEASURES = [
    {"id": "spend", "label": "Ad spend", "unit": "usd", "num": {"once": "spend", "reported": "spend"}},
    {"id": "payers", "label": "Paying users", "unit": "count", "num": {"once": "paid", "reported": "reported_paid"}, "good": "up"},
    {"id": "revenue", "label": "First payments", "unit": "usd", "num": {"once": "revenue", "reported": "reported"}, "good": "up"},
    {"id": "return", "label": "Return per ad dollar", "unit": "ratio", "good": "up",
     "num": {"once": "revenue", "reported": "reported"}, "den": {"once": "spend", "reported": "spend"}},
    {"id": "cost", "label": "Cost of a paying user", "unit": "usd", "good": "down",
     "num": {"once": "spend", "reported": "spend"}, "den": {"once": "paid", "reported": "reported_paid"}},
]
ADVICE = {
    "view_price": "Views cost more. Check the auction and audience overlap before touching the ads.",
    "click_rate": "Fewer people click. New ads come first.",
    "signup_rate": "People click, then leave. Fix the page before paying for more visits.",
    "paid_rate": "People sign up, then do not pay. Look at the first video and the plans page.",
}
FLOW = [
    {"id": "view_price", "label": STEPS["view_price"][0], "detail": STEPS["view_price"][1], "icon": "tag", "unit": "price", "invert": True},
    {"id": "click_rate", "label": STEPS["click_rate"][0], "detail": STEPS["click_rate"][1], "icon": "click", "unit": "rate"},
    {"id": "signup_rate", "label": STEPS["signup_rate"][0], "detail": STEPS["signup_rate"][1], "icon": "page", "unit": "pct"},
    {"id": "paid_rate", "label": STEPS["paid_rate"][0], "detail": STEPS["paid_rate"][1], "icon": "product", "unit": "pct"},
]
CALLS = [
    {"name": "Move it", "tone": "go", "text": "The whole 95% range is above zero.",
     "note": "Move {amount} a month from {from} to {to}. Expect about {value} a month in first payments (95% range {low} to {high})."},
    {"name": "Test it first", "tone": "wait", "text": "Likely better, but it could still be luck.",
     "note": "Try {amount} for two weeks before moving it for good. The estimate is about {value} a month in first payments "
             "(95% range {low} to {high}), so it could still be luck."},
    {"name": "Leave it", "tone": "stop", "text": "This move is not expected to pay.",
     "note": "Leave the budget where it is. Moving {amount} from {from} to {to} gives about {value} a month in first payments "
             "(95% range {low} to {high})."},
]


def facts(ctx: Ctx) -> pd.DataFrame:
    frame = ctx.source.query(load_sql(APP, "channel_month"))
    frame["month"] = pd.to_datetime(frame["period"]).dt.strftime("%Y-%m-%d")
    return frame


def channels(ctx: Ctx) -> tuple[pd.Timestamp, list[Channel]]:
    """The latest month, best return first."""
    frame = ctx.source.query(load_sql(APP, "ad_return"))
    frame["period"] = pd.to_datetime(frame["period"])
    month = frame["period"].max()
    rows = [Channel(row.entity, float(row.spend), float(row.revenue), float(row.squares), int(row.payments),
                    float(row.reported) * float(row.spend)) for row in frame[frame["period"] == month].dropna().itertuples()]
    return month, sorted(rows, key=lambda row: row.value, reverse=True)


# ---------- where the cost went ----------

def _steps(row) -> dict[str, float] | None:
    if min(row.views, row.clicks, row.visits, row.signups, row.paid) <= 0:
        return None
    # Clicks and visits are the same people here; using clicks keeps the four steps multiplying to the cost exactly.
    return {"view_price": row.spend * 1000 / row.views, "click_rate": row.clicks * 1000 / row.views,
            "signup_rate": row.signups / row.clicks, "paid_rate": row.paid / row.signups}


def splits(frame: pd.DataFrame) -> dict:
    """For every channel (and all of them together) and month: what each step did to the cost since six months before."""
    everything = frame.groupby("month", as_index=False)[COUNTS].sum().assign(entity="All")
    result: dict = {}
    for entity, group in pd.concat([frame, everything]).groupby("entity"):
        rows = {row.month: _steps(row) for row in group.sort_values("month").itertuples()}
        months = [month for month, steps in rows.items() if steps]
        result[entity] = {}
        for position, month in enumerate(months):
            then = months[max(position - MONTHS_BACK, 0)]
            if then == month:
                continue
            found = diagnose(rows[then], rows[month])
            # The steps are per 1,000 views on both sides, so their product is the cost of one paying user.
            result[entity][month] = {
                "since": then, "before": round(found.before, 4), "after": round(found.after, 4), "cause": found.cause,
                "steps": {name: [round(rows[then][name], 6), round(rows[month][name], 6)] for name in STEPS},
                "effects": {name: round(value, 4) for name, value in found.effects.items()},
            }
    return result


# ---------- the budget table ----------

AMOUNTS = list(range(1_000, 10_001, 500))
FADES = [0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]


def budget(rows: list[Channel], month: str) -> dict | None:
    """Every move a visitor can ask about, worked out ahead. Order: from, to, amount, how well extra spend works."""
    if len(rows) < 2:
        return None
    names = [call["name"] for call in CALLS]
    cells = []
    for source in rows:
        for target in rows:
            for amount in AMOUNTS:
                for fade in FADES:
                    if source is target or amount > source.spend * 0.9:
                        cells.append(None)
                        continue
                    move = move_budget(source, target, amount, fade)
                    cells.append([round(move.revenue), round(move.low), round(move.high), names.index(move_verdict(move)),
                                  round(move.payers, 1)])
    options = [{"value": row.name, "label": row.name} for row in rows]
    best, looks = rows[0], max(rows, key=lambda row: row.reported_value)
    why = (f"{looks.name} looks best in the reports at {fmt(looks.reported_value, 'ratio')}, but some of its payments were sent twice. "
           f"Counted once it returns {fmt(looks.value, 'ratio')}, and {best.name} returns {fmt(best.value, 'ratio')}."
           if looks is not best else f"{best.name} returns the most, {fmt(best.value, 'ratio')} on each ad dollar.")
    return block(
        "whatif", month=month, why=why, calls=CALLS, cells=cells,
        axes=[
            {"id": "from", "label": "Take from", "control": "choice", "options": options, "default": len(rows) - 1, "swaps_with": "to"},
            {"id": "to", "label": "Give to", "control": "choice", "options": options, "default": 0, "swaps_with": "from"},
            {"id": "amount", "label": "Each month", "control": "slider", "default": AMOUNTS.index(5_000),
             "options": [{"value": value, "label": f"${value:,}", "short": f"${value / 1000:g}K"} for value in AMOUNTS]},
            {"id": "fade", "label": "Doubling a budget adds", "control": "slider", "default": FADES.index(0.7),
             "options": [{"value": value, "label": f"{(2**value - 1) * 100:.0f}%"} for value in FADES]},
        ],
        chart={"x": "amount", "title": "First payments a month, by size of the move"},
        figures=[{"label": "First payments a month", "unit": "usd", "signed": True}, {"label": "Paying users a month", "unit": "count", "signed": True}],
        range_label="95% range", empty="{from} does not spend enough for a move this large.",
        method=[
            "A payment counts once, matched on its payment ID.",
            "Extra spend brings less each time. The slider sets how much a doubled budget would add (my assumption).",
            "The 95% range covers luck in how many people pay and which plan they pick. It does not cover a change in the market.",
            "Return is first payments only. Renewals come on top, so under 1.00x is not a loss.",
        ],
    )


# ---------- the board ----------

def build(ctx: Ctx) -> dict:
    frame = facts(ctx)
    month, rows = channels(ctx)
    split = splits(frame)
    explore, agent, about = shared_pages()
    return {
        "facts": [{"month": row["month"], "entity": row["entity"], **{name: float(row[name]) for name in COUNTS}}
                  for row in frame.to_dict("records")],
        "entities": sorted(frame["entity"].unique().tolist()),
        "entity_label": "Channel",
        "readings": READINGS,
        "measures": MEASURES,
        "pages": [
            board_page(
                "overview", "Overview", "home",
                block("hero", measure="return", measures=["spend", "payers", "cost", "return"],
                      headline={"reported": "{leader} looks best", "once": "{leader} earns the next dollar"},
                      board={"label": "Per ad dollar"}),
                block("rank", 7, measure="return", rule="ad_return", ghost="Counted twice",
                      title={"same": "{leader} returns the most per ad dollar",
                             "reported": "{leader} leads, but some of its payments count twice",
                             "once": "{leader} leads once each payment counts once"}),
                block("attention", 5),
                block("flow", steps=FLOW, splits=split, advice=ADVICE, result="Cost of a paying user",
                      note="each payment counted once"),
            ),
            explore,
            board_page("budget", "Budget", "budget", budget(rows, f"{month:%B %Y}")),
            board_page("test", "A/B test", "test", block(
                "abtest", version_label="Sign up", presets=[
                    {"name": test.name, "a": test.visitors_a, "b": test.visitors_b, "rate_a": test.rate_a, "rate_b": test.rate_b}
                    for test in TESTS])),
            agent,
            about,
        ],
    }
