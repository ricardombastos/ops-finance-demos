"""AgentMail's board: what is measured, and which blocks go on which page. The kit in kit/ draws it.

Everything a visitor can change is either added up from `facts` in the browser or looked up in a table worked out
here, so no formula lives in two places.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from apps.agentmail.pricing import BEFORE_DECEMBER, NOW, Book, bill
from engine.bi import block, board_page, shared_pages
from engine.shell import Ctx
from engine.sources import load_sql

APP = "agentmail"
COUNTS = ["customers", "revenue", "email_cost", "full_cost", "email_profit", "full_profit", "email_losing", "full_losing"]
READINGS = [{"id": "email", "label": "Email cost only"}, {"id": "full", "label": "Full cost"}]


def _both(field: str) -> dict[str, str]:
    return {"email": field, "full": field}


def _each(field: str) -> dict[str, str]:
    return {"email": f"email_{field}", "full": f"full_{field}"}


MEASURES = [
    {"id": "revenue", "label": "Monthly revenue", "unit": "usd", "num": _both("revenue"), "good": "up"},
    {"id": "profit", "label": "Gross profit", "unit": "usd", "num": _each("profit"), "good": "up"},
    {"id": "margin", "label": "Gross margin", "unit": "pct", "num": _each("profit"), "den": _both("revenue"), "good": "up"},
    {"id": "losing", "label": "Paying customers that lose money", "unit": "count", "num": _each("losing"), "good": "down"},
    {"id": "each", "label": "Gross profit per customer", "unit": "price", "num": _each("profit"), "den": _both("customers"), "good": "up"},
    {"id": "cost", "label": "Cost to serve one customer", "unit": "price", "num": _each("cost"), "den": _both("customers"), "good": "down"},
]


def facts(ctx: Ctx) -> pd.DataFrame:
    frame = ctx.source.query(load_sql(APP, "type_month"))
    frame["month"] = pd.to_datetime(frame["period"]).dt.strftime("%Y-%m-%d")
    return frame


def book(ctx: Ctx) -> tuple[pd.Timestamp, Book]:
    """Every paying customer in the latest month, with the bill they got."""
    tables = ctx.source.tables
    use = tables["usage"].merge(tables["accounts"], on="account").merge(tables["invoices"], on=["month", "account"])
    use["month"] = pd.to_datetime(use["month"])
    month = use["month"].max()
    use = use[(use["month"] == month) & (use["amount"] > 0)].reset_index(drop=True)
    return month, Book(use, use["amount"].to_numpy(), tables["unit_costs"].iloc[0].to_dict())


# ---------- what a price change does ----------

CEILINGS = [50, 100, 150, np.inf]
INBOX = [0.5, 1.0, 1.5, 2.0, 2.5]
STARTUP = [150, 175, 200, 225, 250]
SWITCH = [0.25, 0.5, 0.75, 1.0]
LEAVE = [0.25, 0.5, 1.0]
CALLS = [
    {"name": "Do it", "tone": "go", "text": "Better than today's prices, even if both guesses below are off."},
    {"name": "Test it first", "tone": "wait", "text": "Likely better, but it depends on how customers react."},
    {"name": "Leave it", "tone": "stop", "text": "This earns less than today's prices."},
    {"name": "Today's prices", "tone": "wait", "text": "Nothing changes, and customers can still move to a cheaper plan."},
]
_PLAN = "With Developer inboxes capped at {ceiling}, an extra inbox at {inbox} and Startup at {startup}, "
for _call, _rest in zip(CALLS, [
    "gross profit is about {value} a month against today's prices (range {low} to {high}).",
    "gross profit is about {value} a month against today's prices, but the range runs from {low} to {high}. Try it on new customers first.",
    "gross profit is about {value} a month against today's prices (range {low} to {high}). Keep what is there.",
    "nothing changes. Pick a ceiling or a price to compare.",
]):
    _call["note"] = _PLAN + _rest


def verdict(value: float, low: float, same: bool) -> int:
    return 3 if same else 0 if round(low) > 0 else 1 if round(value) > 0 else 2


def prices(rows: Book, month: str) -> dict:
    """Every price list a visitor can ask about, worked out ahead. Order: ceiling, inbox, Startup, switch, leave."""
    today = rows.reprice(NOW)
    cells = []
    for ceiling in CEILINGS:
        for inbox in INBOX:
            for startup in STARTUP:
                new = rows.reprice(NOW.moved(inbox=inbox, startup=startup), ceiling)
                same = ceiling == np.inf and inbox == NOW.inbox and startup == NOW.startup.base
                for switch in SWITCH:
                    for leave in LEAVE:
                        found, low, high = new.against(today, switch, leave)
                        cells.append([round(found.profit), round(low), round(high), verdict(found.profit, low, same),
                                      round(found.switched, 1), round(found.left, 1)])
    before, after = int(rows.cheaper_on_developer(BEFORE_DECEMBER).sum()), int(rows.cheaper_on_developer(NOW).sum())
    return block(
        "whatif", month=month, calls=CALLS, cells=cells,
        why=(f"With extra inboxes at $1, {after} of {int(rows.on_startup.sum())} Startup customers would pay less on Developer with add-ons. "
             f"At the old $2 it was {before}."),
        axes=[
            {"id": "ceiling", "label": "Most inboxes on Developer", "control": "choice", "default": CEILINGS.index(100),
             "options": [{"value": None if value == np.inf else value, "label": "No ceiling" if value == np.inf else str(value)} for value in CEILINGS]},
            {"id": "inbox", "label": "Extra inbox", "control": "slider", "default": INBOX.index(NOW.inbox),
             "options": [{"value": value, "label": f"${value:.2f}"} for value in INBOX]},
            {"id": "startup", "label": "Startup plan", "control": "slider", "default": STARTUP.index(200),
             "options": [{"value": value, "label": f"${value}"} for value in STARTUP]},
            {"id": "switch", "label": "Take the cheaper plan when there is one", "control": "slider", "default": SWITCH.index(0.5),
             "options": [{"value": value, "label": f"{value:.0%}"} for value in SWITCH]},
            {"id": "leave", "label": "Leave if their bill doubles", "control": "slider", "default": LEAVE.index(0.5),
             "options": [{"value": value, "label": f"{value:.0%}"} for value in LEAVE]},
        ],
        chart={"x": "startup", "title": "Gross profit a month against today's prices, by Startup price"},
        figures=[{"label": "Gross profit a month", "unit": "usd", "signed": True}, {"label": "Move to Developer", "unit": "count"},
                 {"label": "Leave", "unit": "count"}],
        range_label="Range",
        method=[
            "With a ceiling at 100, inbox 101 takes a bill from $110 to $200. Growing customers may leave there, and that is not counted.",
            "Each customer is billed again on both plans, with the add-ons their own use needs.",
            "Developer has no SOC 2 report and stops at 10 GB, so customers past that stay on Startup.",
            "AgentMail says each plan has a ceiling on extra inboxes. The number is not public, so today's prices assume none.",
            "The two reactions are guesses. The range moves both: 25 points more or fewer switch, and half or twice as many leave.",
            "A lower price brings no new customers here, which makes price cuts look worse than they may be.",
        ],
    )


# ---------- which plan fits one customer ----------

INBOXES = [10, 25, 50, 75, 100, 125, 150, 175, 200, 250, 300]
SENDS = [10_000, 20_000, 30_000, 40_000, 50_000, 75_000, 100_000, 150_000]
FITS = [
    {"name": "Developer is cheaper", "tone": "wait", "text": "This customer has no price reason to be on Startup.",
     "note": "At {inboxes} inboxes and {sends} sends a month, with an extra inbox at {price}, Developer with add-ons costs {low} and Startup costs {high}."},
    {"name": "Startup is cheaper", "tone": "go", "text": "Startup wins on price alone.",
     "note": "At {inboxes} inboxes and {sends} sends a month, with an extra inbox at {price}, Startup costs {low} and Developer with add-ons costs {high}."},
    {"name": "Same price", "tone": "go", "text": "Both plans cost the same here, and Startup includes more.",
     "note": "At {inboxes} inboxes and {sends} sends a month, with an extra inbox at {price}, both plans cost {value}."},
]


def plan_bills(inboxes: int, sends: int, price) -> tuple[float, float]:
    use = pd.DataFrame([{"inboxes": inboxes, "domains": 1, "seats": 1, "sent": sends}])
    return float(bill(price.developer, use, price)[0]), float(bill(price.startup, use, price)[0])


def plan_check() -> dict:
    cells = []
    for price in (BEFORE_DECEMBER, NOW):
        for sends in SENDS:
            for inboxes in INBOXES:
                developer, startup = plan_bills(inboxes, sends, price)
                call = 2 if developer == startup else 0 if developer < startup else 1
                cells.append([min(developer, startup), min(developer, startup), max(developer, startup), call, developer, startup])
    return block(
        "whatif", month="Plan prices are public", calls=FITS, cells=cells,
        axes=[
            {"id": "price", "label": "Extra inbox", "control": "choice", "default": 1,
             "options": [{"value": 2, "label": "$2 (until December)"}, {"value": 1, "label": "$1 (now)"}]},
            {"id": "sends", "label": "Emails sent a month", "control": "slider", "default": 0,
             "options": [{"value": value, "label": f"{value:,}"} for value in SENDS]},
            {"id": "inboxes", "label": "Inboxes", "control": "slider", "default": INBOXES.index(150),
             "options": [{"value": value, "label": str(value)} for value in INBOXES]},
        ],
        chart={"x": "inboxes", "title": "Cheaper bill by number of inboxes, with the dearer plan above it"},
        figures=[{"label": "Cheaper bill", "unit": "usd"}, {"label": "On Developer", "unit": "usd"}, {"label": "On Startup", "unit": "usd"}],
        range_label="Cheaper to dearer",
        method=[
            "Public monthly prices, read on December 27, 2026.",
            "Startup includes 150,000 sends here, as in the docs. The pricing page lists 15,000 a day and no separate monthly cap.",
            "One domain and one seat. Past Developer's 10 GB of storage, or with a need for the SOC 2 report, Startup is the only choice.",
            "No ceiling on Developer inboxes, because the number is not public.",
        ],
    )


# ---------- the board ----------

def build(ctx: Ctx) -> dict:
    frame = facts(ctx)
    month, rows = book(ctx)
    explore, agent, about = shared_pages()
    return {
        "facts": [{"month": row["month"], "entity": row["entity"], **{name: float(row[name]) for name in COUNTS}}
                  for row in frame.to_dict("records")],
        "entities": sorted(frame["entity"].unique().tolist()),
        "entity_label": "Customer type",
        "readings": READINGS,
        "measures": MEASURES,
        "pages": [
            board_page(
                "overview", "Overview", "home",
                block("hero", measure="each", measures=["revenue", "profit", "margin", "losing"],
                      headline={"email": "{leader} looks best on email cost", "full": "{leader} earns the most per customer"},
                      board={"label": "Profit per customer"}),
                block("rank", 7, measure="each", ghost="Storage, support and card fees",
                      title={"same": "{leader} earns the most per customer", "email": "{leader} leads on email cost alone",
                             "full": "{leader} leads once every cost counts"}),
                block("attention", 5),
                block("rank", 7, measure="cost",
                      title={"same": "{last}: the highest cost to serve", "email": "{last}: the highest email cost",
                             "full": "{last}: the highest cost to serve"}),
                block("rank", 5, measure="losing", title=dict.fromkeys(("same", "email", "full"), "Customers at a loss, by type")),
            ),
            explore,
            board_page("prices", "Change prices", "tag", prices(rows, f"{month:%B %Y}")),
            board_page("plans", "Compare plans", "check", plan_check()),
            agent,
            about,
        ],
    }
