"""ARQ's board: what is measured, and which blocks go on which page. The kit in kit/ draws it.

Cost and activity are added up from `facts` in the browser. The next offer and the points bill come from offers.py.
"""
from __future__ import annotations

import pandas as pd

from apps.arq.offers import LEAST_HELD, MOST, Answer, check_bill, next_offer, spent_first
from engine.bi import block, board_page, shared_pages
from engine.shell import Ctx
from engine.sources import load_sql

APP = "arq"
COUNTS = ["people", "active", "net_cost_usd", "billed_usd", "not_owed_usd"]
READINGS = [{"id": "now", "label": "Month end"}]
MEASURES = [
    {"id": "cost", "label": "Cost per customer kept", "unit": "usd", "num": {"now": "net_cost_usd"}, "den": {"now": "active"}, "good": "down"},
    {"id": "active", "label": "Still active", "unit": "pct", "num": {"now": "active"}, "den": {"now": "people"}, "good": "up"},
    {"id": "billed", "label": "Points billed", "unit": "usd", "num": {"now": "billed_usd"}},
    {"id": "missed", "label": "Charged but not owed", "unit": "usd", "num": {"now": "not_owed_usd"}, "good": "down"},
    {"id": "each", "label": "Cost per person", "unit": "price", "num": {"now": "net_cost_usd"}, "den": {"now": "people"}, "good": "down"},
    {"id": "kept", "label": "Customers kept", "unit": "count", "num": {"now": "active"}, "good": "up"},
]


def money(value: float) -> str:
    return f"${value:,.0f}"


def day(value) -> str:
    return f"{pd.Timestamp(value):%b} {pd.Timestamp(value).day}"


def fact(label: str, value: float, unit: str = "usd", **more) -> dict:
    return {"label": label, "value": round(float(value), 4), "unit": unit, **more}


# ---------- the next offer ----------

FIRST = [1_000, 2_000, 3_500, 5_500, 7_500, 10_000]  # points for the first $100
AFTER = [0, 0.5, 1, 1.5, 2, 3]  # points for each dollar after that
STAY = [0.10, 0.15, 0.20, 0.24, 0.30, 0.35, 0.41, 0.50, 0.61]  # the last months of the four offers are among these
PRICE = [22, 25, 29, 33, 37]  # reais for 1,000 points
SUGGESTED = (3_500, 1, 0.24, 29)


def offer_call(found: Answer, limit: float) -> int:
    """The whole range has to be on one side of the limit before the answer is a plain yes or no."""
    return 0 if found.high <= limit else 2 if found.low > limit else 1


def what_next(limit: float, why: str) -> dict:
    cells = []
    for first in FIRST:
        for after in AFTER:
            for stay in STAY:
                for price in PRICE:
                    found = next_offer(first, after, stay, price, limit)
                    cells.append([round(found.cost, 2), round(found.low, 2), round(found.high, 2), offer_call(found, limit), round(found.months, 2),
                                  1 if found.least is None else round(min(found.least, 1), 4)])
    note = (f"Offer to test: {{first}} points for the first ${LEAST_HELD}, then {{after}} per dollar, up to {MOST:,} points in all.\n"
            f"Expected cost: {{value}} per customer kept, {{low}} to {{high}}. The limit is {money(limit)}.\n"
            "That assumes {stay} are still active after three months, and points at {price} per 1,000.\n"
            "Run it for one week next to the standard offer, and decide on who is still active, not on sign-ups.")
    return block(
        "whatif", why=why, cells=cells,
        calls=[
            {"name": "Run it", "tone": "go", "text": f"It stays under the {money(limit)} limit even if 3 fewer people in 100 stay.", "note": note},
            {"name": "Change it", "tone": "wait", "text": f"3 more or fewer people in 100 decide which side of {money(limit)} it lands on. Pay less up front.", "note": note},
            {"name": "Do not run", "tone": "stop", "text": f"It stays over the {money(limit)} limit even if 3 more people in 100 stay."},
        ],
        axes=[
            {"id": "first", "label": f"Points for the first ${LEAST_HELD}", "control": "slider", "default": FIRST.index(SUGGESTED[0]),
             "options": [{"value": value, "label": f"{value:,}"} for value in FIRST]},
            {"id": "after", "label": "Points per dollar after that", "control": "slider", "default": AFTER.index(SUGGESTED[1]),
             "options": [{"value": value, "label": f"{value:g}"} for value in AFTER]},
            {"id": "stay", "label": "Still active after three months", "control": "slider", "default": STAY.index(SUGGESTED[2]),
             "options": [{"value": value, "label": f"{value:.0%}"} for value in STAY]},
            {"id": "price", "label": "Price of 1,000 points", "control": "slider", "default": PRICE.index(SUGGESTED[3]),
             "options": [{"value": value, "label": f"R${value}"} for value in PRICE]},
        ],
        chart={"x": "first", "title": f"Cost per customer kept, by points for the first ${LEAST_HELD}", "limit": limit, "scale": "value"},
        figures=[{"label": "Cost per customer kept", "unit": "usd"}, {"label": "Months to earn it back", "unit": "rate"}, {"label": "Share that has to stay", "unit": "pct"}],
        method=[
            "Cost: the points, minus the 0.5% fee on the same dollars, divided by the customers still active.",
            "Everyone is paid the first step. Only people who stay earn the second, and here they earn all of it.",
            "Where the fee is more than the points, the extra is not counted as a gain.",
            "The range is for 3 more or 3 fewer people in 100 staying.",
            "The limit starts at $84: twelve months of an active customer, at a made-up $7 a month.",
            "R$5.70 a dollar and the price of points are assumptions. The contract price is not public.",
        ],
    )


# ---------- the points bill ----------

def _examples(rows: pd.DataFrame, tone: str, steps) -> list[dict]:
    """Two people in full, so a reader can follow the rule on a real line."""
    return [{"name": f"Customer {row.customer_id}", "detail": f"joined {day(row.joined_date)}", "tone": tone, "steps": steps(row)} for row in rows.head(2).itertuples()]


def _changed_back(offer: str, lines: pd.DataFrame, mine: pd.DataFrame) -> dict:
    after = (mine["changed_back_date"] - mine["joined_date"]).dt.days
    return {
        "detail": f"{len(mine):,} people changed the dollars back", "status": "Not owed", "tone": "stop",
        "why": f"They all changed the dollars back between day {after.min()} and day {after.max()}, just before the check on day 30. A list made after the check would leave them out.",
        "note": f"{len(mine):,} people on the {offer.replace(' points', '-point')} offer had changed their dollars back before the check, so no points were due.",
        "trail": _examples(mine, "stop", lambda row: [
            fact("Converted", row.converted_usd), fact("Changed back", row.changed_back_usd, note=f"on {day(row.changed_back_date)}", tone="stop"),
            fact("Held at the check", row.held_usd, note=f"on {day(row.check_date)}", tone="stop"), fact("Billed", row.amount_usd, note=f"{row.points:,} points")]),
    }


def _second_offer(offer: str, lines: pd.DataFrame, mine: pd.DataFrame) -> dict:
    before = lines[lines["reason"] == "Owed"].drop_duplicates("customer_id").set_index("customer_id")
    return {
        "detail": f"{len(mine):,} people had already used another offer", "status": "Not owed", "tone": "stop",
        "why": "Each person can use one offer, and these people had already been paid for theirs.",
        "note": f"{len(mine):,} people on the {offer.replace(' points', '-point')} offer had already been paid for another one. Each person can use one offer.",
        "trail": _examples(mine, "stop", lambda row: [
            fact("Own offer", before.points[row.customer_id], "count", note=f"points on {day(before.credited_date[row.customer_id])}"),
            fact("Second line", row.points, "count", note=f"points on {day(row.credited_date)}", tone="stop"),
            fact("Offers allowed", 1, "count", note="per person"), fact("Billed again", row.amount_usd, tone="stop")]),
    }


def _no_match(offer: str, lines: pd.DataFrame, mine: pd.DataFrame) -> dict:
    return {"detail": f"{len(mine):,} {'line fits' if len(mine) == 1 else 'lines fit'} no rule", "status": "Ask", "tone": "stop", "trail": [],
            "why": "The person, the points or the number of lines is not what this offer allows.",
            "note": f"{len(mine):,} {'line' if len(mine) == 1 else 'lines'} on the {offer.replace(' points', '-point')} offer match nobody who was due points. Which people are they for?"}


WORDS = {"Changed back": _changed_back, "Second offer": _second_offer, "Does not match": _no_match}


def _not_owed(lines: pd.DataFrame, as_of: pd.Timestamp) -> list[dict]:
    """One item per offer and reason, the most money first, each with a message to the partner."""
    items = []
    for (offer, reason), mine in lines[lines["reason"] != "Owed"].groupby(["offer", "reason"]):
        whole = lines[lines["offer"] == offer]
        billed, due, extra = whole["amount_usd"].sum(), whole["due_usd"].sum(), (mine["amount_usd"] - mine["due_usd"]).sum()
        other = billed - due - extra  # the same offer can be wrong in two ways
        words = WORDS[reason](offer, lines, mine)
        note = (f"Hi, we checked your points bill to {as_of:%B} {as_of.day} against the rules of each offer.\n\n{words['note']} "
                f"That is {mine['points'].sum():,} points, {money(extra)}.\n\n"
                "Could you take these lines off the bill, or credit them on the next one? The list is in the file.")
        items.append({"name": offer, "value": round(float(extra), 2), "entity": offer, **words, "note": note,
                      "facts": [fact("Billed for this offer", billed), fact("Owed by its rules", due),
                                *([fact("Not owed for other reasons", other)] if other > 0.005 else []), fact("Not owed", extra)]})
    return sorted(items, key=lambda item: -item["value"])


def _to_decide(tables: dict[str, pd.DataFrame], as_of: pd.Timestamp) -> list[dict]:
    """People the rule leaves out and ARQ may still want to pay. The rule cannot answer that, so it is left for a person."""
    people, activity = spent_first(tables), tables["activity"]
    active = set(activity.loc[activity["month"] == as_of, "customer_id"])
    items = []
    for offer, mine in people.groupby("offer"):
        kept = int(mine["customer_id"].isin(active).sum())
        paid = tables["customers"]
        share = paid.loc[(paid["offer"] == offer) & (paid["held_usd"] >= LEAST_HELD), "customer_id"].isin(active).mean()
        cost, each = mine["points_usd"].sum(), (mine["points_usd"] - mine["fee_usd"]).sum() / max(kept, 1)
        items.append({
            "name": offer, "detail": f"{len(mine):,} people spent some of it on the card", "value": round(float(cost), 2), "tone": "wait", "status": "Your call", "entity": offer,
            "why": f"They spent part of the ${LEAST_HELD} on the card, so they held too little at the check and the rule pays nothing. "
                   f"But {kept} of the {len(mine)} were still active in {as_of:%B}, and paying them would cost {money(each)} per customer kept.",
            "note": f"Do we pay the {len(mine)} people who spent part of the ${LEAST_HELD} on the card before the check?\n\n"
                    f"For: {kept / len(mine):.0%} of them were still active in {as_of:%B}, against {share:.0%} for the rest of the offer. It costs {money(cost)}, or {money(each)} per customer kept.\n"
                    "Against: the published rule counts only dollars still held, so others may ask too.\n\n"
                    "I would pay them, and count card spending in the next offer.",
            "facts": [fact("People", len(mine), "count"), fact(f"Still active in {as_of:%B}", kept, "count"), fact("Cost if we pay them", cost)],
            "trail": _examples(mine, "wait", lambda row: [
                fact("Converted", row.converted_usd), fact("Spent on the card", row.card_spend_usd, tone="wait"),
                fact("Held at the check", row.held_usd, note=f"on {day(row.check_date)}", tone="wait"), fact("Points", 0, "count", note=f"{row.points:,.0f} if we pay", tone="wait")]),
        })
    return items


def points_bill(tables: dict[str, pd.DataFrame], as_of: pd.Timestamp) -> dict:
    lines = check_bill(tables)
    wrong, good = lines[lines["reason"] != "Owed"], lines[lines["reason"] == "Owed"]
    billed, owed = lines["amount_usd"].sum(), lines["due_usd"].sum()
    decide = _to_decide(tables, as_of)
    rest = {
        "name": "Everyone else", "detail": f"{len(good):,} people, one line each", "value": round(float(owed), 2), "tone": "go", "status": "Pay",
        "why": f"Each of them held at least ${LEAST_HELD} at the check and has one line, for their own offer.",
        "note": f"Please approve {money(owed)} for the points partner. It covers {len(good):,} people who held at least ${LEAST_HELD} at the check, with one line each."
                + (f" {money(billed - owed)} stays unpaid until the partner answers." if len(wrong) else ""),
        "facts": [fact("Billed", billed), fact("Not owed", billed - owed), fact("Pay", owed)],
        "trail": _examples(good[good["offer"] == good["offer"].iloc[-1]], "go", lambda row: [
            fact("Converted", row.converted_usd), fact("Held at the check", row.held_usd, note=f"on {day(row.check_date)}"),
            fact("Points due", row.points, "count"), fact("Billed", row.amount_usd, note="the same points")]),
    }
    file = wrong[["line_id", "customer_id", "offer", "points", "credited_date", "amount_usd", "reason"]].assign(credited_date=wrong["credited_date"].dt.date)
    return block(
        "worklist", unit="usd", title=f"{len(wrong):,} {'line is' if len(wrong) == 1 else 'lines are'} not owed" if len(wrong) else "Every line is owed",
        sub=f"The partner's bill to {as_of:%B} {as_of.day}, line by line", items=[*_not_owed(lines, as_of), *decide, rest], note_title="Message to copy",
        summary=[fact("Billed", billed), fact("Owed", owed), fact("Not owed", billed - owed), fact("Your call", sum(item["value"] for item in decide))],
        **({"download": {"label": "Get the list", "name": "points-not-owed.csv", "text": file.to_csv(index=False)}} if len(wrong) else {}))


def bill_table(tables: dict[str, pd.DataFrame], as_of: pd.Timestamp) -> dict:
    """The same bill in four rows, for the Overview."""
    lines = check_bill(tables)
    rows = []
    for offer, mine in lines.groupby("offer"):
        wrong = int((mine["reason"] != "Owed").sum())
        rows.append({"name": offer, "tone": "stop" if wrong else "go", "status": f"{wrong:,} {'line' if wrong == 1 else 'lines'} not owed" if wrong else "Matches the rules",
                     "values": [round(float(value), 2) for value in (mine["amount_usd"].sum(), mine["due_usd"].sum(), (mine["amount_usd"] - mine["due_usd"]).sum())]})
    billed, owed = lines["amount_usd"].sum(), lines["due_usd"].sum()
    return block("table", unit="usd", title=f"Pay {money(owed)} of the {money(billed)} billed" if billed - owed > 0.5 else f"Pay all of the {money(billed)} billed",
                 sub=f"The points partner's bill to {as_of:%B} {as_of.day}", columns=["Offer", "Billed", "Owed", "Not owed"],
                 rows=sorted(rows, key=lambda row: (-row["values"][-1], -row["values"][0])), go={"page": "bill", "label": "See why"})


# ---------- the board ----------

def hero_lines(frame: pd.DataFrame, offer: str, cost: float, limit: float) -> dict[str, str]:
    """What was known each month about the offer in the headline, and for the last month what to do about it."""
    rows = frame[frame["entity"] == offer].sort_values("period")
    credited = (rows["billed_usd"] - rows["not_owed_usd"]) / (rows["billed_usd"] - rows["not_owed_usd"]).iloc[-1]
    words = {}
    for row, paid in zip(rows.itertuples(), credited):
        waiting = ", and most were waiting for their points." if paid < 0.5 else ". Most had their points by then."
        words[f"{row.period:%Y-%m-%d}"] = f"In {row.period:%B}, {row.active / row.people:.0%} were still active{waiting}"
    words[f"{rows['period'].iloc[-1]:%Y-%m-%d}"] = f"{SUGGESTED[0]:,} for the first ${LEAST_HELD}, then {SUGGESTED[1]} per dollar. {money(cost)} per customer kept" + (
        f", still over the {money(limit)} limit." if cost > limit else ".")
    return words


def who_stays(frame: pd.DataFrame) -> dict[str, str]:
    """What the circles show in each month: which offer costs the most a person, and which keeps the smallest share."""
    words = {}
    for period, rows in frame.set_index("entity").groupby("period"):
        most, fewest = (rows["net_cost_usd"] / rows["people"]).idxmax(), (rows["active"] / rows["people"]).idxmin()
        words[f"{period:%Y-%m-%d}"] = f"{most} costs the most and keeps the smallest share" if most == fewest else f"{most} costs the most, {fewest} keeps the smallest share"
    return words


def build(ctx: Ctx) -> dict:
    frame = ctx.source.query(load_sql(APP, "offer_month"))
    frame["period"] = pd.to_datetime(frame["period"])
    tables, as_of = ctx.source.tables, frame["period"].max()
    limit = next(rule for rule in ctx.rules if rule.id == "cost_per_kept").limit_for("", ctx.overrides)
    now = frame[frame["period"] == as_of].assign(cost=lambda rows: rows["net_cost_usd"] / rows["active"])
    dearest = now.loc[now["cost"].idxmax()]
    why = (f"The {dearest.entity.replace(' points', '-point')} offer paid everyone at once. By {as_of:%B}, {dearest.active / dearest.people:.0%} of the {dearest.people:,} people it paid "
           f"were still active, so each one kept cost {money(dearest.cost)}.")
    return {
        "facts": [{"month": f"{row['period']:%Y-%m-%d}", "entity": row["entity"], **{name: float(row[name]) for name in COUNTS}} for row in frame.to_dict("records")],
        "entities": [name for name in tables["offers"]["offer"] if name in set(frame["entity"])],
        "entity_label": "Offer",
        "focus": dearest.entity,
        "readings": READINGS,
        "measures": MEASURES,
        "pages": [
            board_page(
                "overview", "Overview", "home",
                block("hero", measure="cost", measures=["cost", "active", "billed", "missed"], headline={"now": "Pay the {last} in two steps."},
                      board={"label": "per customer kept"}, line=hero_lines(frame, dearest.entity, next_offer(*SUGGESTED, limit).cost, limit), go={"page": "next", "label": "Try it"}),
                block("rank", 7, measure="cost", title={"same": "{last} costs the most per customer kept"}, rule="cost_per_kept"),
                block("attention", 5),
                block("bubble", 7, x="each", y="active", size="kept", title=who_stays(frame)),
                block("pie", 5, measure="billed", against="kept", title={"same": "{share} of the money, {against} of the customers kept"}),
                bill_table(tables, as_of),
            ),
            board_page("next", "Next offer", "test", what_next(limit, why)),
            board_page("bill", "Points bill", "budget", points_bill(tables, as_of)),
            *shared_pages(agent="stream"),
        ],
    }
