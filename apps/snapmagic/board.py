"""SnapMagic's board: what is measured, and which blocks go on which page. The kit in kit/ draws it.

Balances are added up from `facts` in the browser. The invoice list, the cash walk and the close checks come from finance.py.
"""
from __future__ import annotations

import pandas as pd

from apps.snapmagic.finance import AGES, Open, aging, cash_walk, missing_receipts, open_invoices, seats
from engine.bi import block, board_page, shared_pages
from engine.shell import Ctx
from engine.sources import load_sql

APP = "snapmagic"
COUNTS = ["delivered", "not_billed", "still_open", "overdue"]
READINGS = [{"id": "now", "label": "Month end"}]
MEASURES = [
    {"id": "open", "label": "Owed to us", "unit": "usd", "num": {"now": "still_open"}},
    {"id": "overdue", "label": "Overdue", "unit": "usd", "num": {"now": "overdue"}},
    {"id": "share", "label": "Share overdue", "unit": "pct", "num": {"now": "overdue"}, "den": {"now": "still_open"}, "good": "down"},
    {"id": "missed", "label": "Done, not billed", "unit": "usd", "num": {"now": "not_billed"}},
]


def money(value: float) -> str:
    return f"${value:,.0f}"


def day(value) -> str:
    return f"{pd.Timestamp(value):%B} {pd.Timestamp(value).day}"


def days(count: int) -> str:
    return f"{count} {'day' if count == 1 else 'days'}"


def fact(label: str, value: float, unit: str = "usd") -> dict:
    return {"label": label, "value": round(float(value), 4), "unit": unit}


# ---------- collections ----------

def aging_table(rows: list[Open], as_of) -> dict | None:
    """The aging report: who owes what, and how late it is."""
    if not rows:
        return None
    table = aging(rows)
    old = sum(values[-1] for values in table.values())
    words = {0: ("On time", "go"), 1: ("Late", "wait"), 2: ("Late", "wait"), 3: ("Very late", "stop")}
    worst = {name: max(index for index, value in enumerate(values) if value) for name, values in table.items()}
    return block("table", unit="usd", title=f"{money(old)} is more than 60 days late" if old else "Nothing is more than 60 days late",
                 sub=f"Open invoices on {day(as_of)}, by days late", columns=["Customer", *AGES],
                 rows=[{"name": name, "status": words[worst[name]][0], "tone": words[worst[name]][1], "values": [round(value, 2) for value in values]}
                       for name, values in table.items()], go={"page": "collections", "label": "See each invoice"})


def _invoice_words(item: Open) -> tuple[str, str, str, str]:
    """The call, its mark, why, and an email ready to send."""
    hello = f"Hi {item.customer} team,\n\n"
    if item.waiting_on == "Purchase order":
        return ("Get the PO number", "stop", "Their accounts team cannot pay without a purchase order number. More reminders will not move it.",
                f"{hello}Invoice {item.number} for {money(item.left)} was due on {day(item.due)}. I believe it is waiting for a purchase order number. "
                "Could you send me the number, or the person who can issue it? I will resend the invoice with it the same day.")
    if item.waiting_on == "Question":
        return ("Answer the question", "wait", f"They paid {money(item.paid)} and asked what the rest covers. An answer should come before a reminder.",
                f"{hello}Thank you for the {money(item.paid)} on invoice {item.number}. The other {money(item.left)} covers the second half of the same month. "
                "I can send the campaign report behind it. Would that answer your question?")
    if item.days_late:
        return ("Remind", "wait", "No one has raised a problem, so a short reminder is enough.",
                f"{hello}Invoice {item.number} for {money(item.left)} was due on {day(item.due)}. Is the payment already scheduled?")
    return ("Not due", "go", "Nothing to do yet.",
            f"{hello}Invoice {item.number} for {money(item.left)} is due on {day(item.due)}. Do you need anything from us to pay it on time?")


def collections(rows: list[Open], as_of) -> dict:
    items = []
    for item in rows:
        call, tone, why, note = _invoice_words(item)
        items.append({
            "name": item.customer, "detail": f"{item.number}, {days(item.days_late) + ' late' if item.days_late else f'due {pd.Timestamp(item.due):%b} {item.due.day}'}",
            "value": item.left, "tone": tone, "status": call, "entity": item.customer, "why": why, "note": note,
            "facts": [fact("Invoiced", item.amount), fact("Paid so far", item.paid), fact("Days late", item.days_late, "days"), fact("Still owed", item.left)],
        })
    late = [item for item in rows if item.days_late]
    return block("worklist", unit="usd", items=items, title=f"{len(late)} {'invoice needs' if len(late) == 1 else 'invoices need'} a message" if late else "No invoice is late",
                 sub=f"Open on {day(as_of)}", note_title="Email to the customer", empty="Every invoice is paid.")


# ---------- close ----------

def _billing_check(tables: dict[str, pd.DataFrame], month: pd.Timestamp) -> dict:
    work = tables["work"][tables["work"]["month"] == month]
    missed = work[work["invoice_id"].isna()]
    done, gap = work["amount"].sum(), missed["amount"].sum()
    lines = "\n".join(f"{row.customer}: {row.service.lower()}, {month:%B}, {money(row.amount)}" for row in missed.itertuples())
    return {"name": "Customer work", "detail": "Work delivered against invoices", "value": float(gap), "tone": "stop" if gap else "go",
            "status": "Not billed" if gap else "Done", "facts": [fact("Delivered", done), fact("Invoiced", done - gap), fact("Missing", gap)],
            "why": f"{' and '.join(sorted(set(missed['customer'])))} had a campaign in {month:%B} that is on no invoice. Nobody would have chased it, because nothing looks late."
                   if gap else f"Every piece of {month:%B} work is on an invoice.",
            **({"note": f"Invoice to add for {month:%B %Y}\n{lines}\nPayment due in 30 days"} if gap else {})}


def _receipt_check(tables: dict[str, pd.DataFrame], month: pd.Timestamp) -> dict:
    missing = missing_receipts(tables["expenses"], month)
    total = tables["expenses"].loc[tables["expenses"]["month"] == month, "amount"].sum()
    gap = missing["amount"].sum()
    lines = "\n".join(f"{row.expense_id}, {row.team}, {row.spent_date:%b} {row.spent_date.day}, ${row.amount:,.2f}" for row in missing.itertuples())
    return {"name": "Receipts", "detail": "Card spending against receipts", "value": float(gap), "tone": "wait" if gap else "go",
            "status": f"{len(missing)} missing" if gap else "Done", "facts": [fact("Spent", total), fact("With a receipt", total - gap), fact("Missing", gap)],
            "why": f"All of them are from {' and '.join(sorted(set(missing['team'])))}. One list is easier to answer than one message per receipt." if gap else "Every expense has a receipt.",
            **({"note": f"Receipts still missing for {month:%B}:\n{lines}\nA photo of each one is enough."} if gap else {})}


def _seat_check(tables: dict[str, pd.DataFrame], month: pd.Timestamp) -> dict:
    rows = seats(tables["software"], month)
    cost, unused = (rows["seats_paid"] * rows["seat_price"]).sum(), rows["unused_cost"].sum()
    lines = "\n".join(f"{row.tool}: {row.unused} of {row.seats_paid} seats, {money(row.unused_cost)} a month" for row in rows.itertuples() if row.unused)
    many = unused > cost * 0.1  # a few spare seats are normal
    return {"name": "Software", "detail": "Seats paid against seats used", "value": float(unused), "tone": "wait" if many else "go",
            "status": f"{int(rows['unused'].sum())} seats unused" if many else "Done", "facts": [fact("Seats paid", cost), fact("Seats used", cost - unused), fact("Unused, a month", unused)],
            "why": f"That is {money(unused * 12)} a year. {rows.iloc[0]['tool']} and {rows.iloc[1]['tool']} make up most of it." if many else "A few spare seats are normal.",
            **({"note": f"Seats nobody used in {month:%B}:\n{lines}\nCan these go before the next renewal?"} if many else {})}


def _payroll_check(tables: dict[str, pd.DataFrame], month: pd.Timestamp) -> dict:
    row = tables["payroll"][tables["payroll"]["month"] == month].iloc[0]
    gap = int(row["people_on_team"] - row["people_paid"])
    return {"name": "Payroll", "detail": "People on the team against people paid", "value": 0.0, "tone": "stop" if gap else "go",
            "status": "Does not match" if gap else "Done",
            "facts": [fact("On the team", row["people_on_team"], "count"), fact("Paid", row["people_paid"], "count"), fact("Difference", gap, "count")],
            "why": "The two lists do not match. Check joiners and leavers first." if gap else "The two lists match."}


def close(tables: dict[str, pd.DataFrame], month: pd.Timestamp) -> dict:
    items = [check(tables, month) for check in (_billing_check, _receipt_check, _seat_check, _payroll_check)]
    left = [item for item in items if item["tone"] != "go"]
    return block("worklist", unit="usd", items=items, title=f"{len(left)} of {len(items)} {month:%B} checks are still open" if left else f"{month:%B} is ready to close",
                 sub="Money left to sort out in each check", note_title="Message to copy")


def seat_table(tables: dict[str, pd.DataFrame], month: pd.Timestamp) -> dict | None:
    rows = seats(tables["software"], month)
    if rows.empty:
        return None
    total = int(rows["unused"].sum())
    return block("table", unit="count", title=f"{total} paid seats have no user" if total else "Every paid seat is used", sub=f"Software seats in {month:%B}",
                 columns=["Tool", "Paid", "Used", "Unused"],
                 rows=[{"name": row.tool, "status": f"{money(row.unused_cost)} a month unused" if row.unused else "All used",
                        "tone": "wait" if row.unused > row.seats_paid * 0.2 else "go", "values": [int(row.seats_paid), int(row.seats_used), int(row.unused)]}
                       for row in rows.itertuples()])


def walk(tables: dict[str, pd.DataFrame], month: pd.Timestamp) -> dict:
    """Ties the balance to the invoice list. bridge refuses to draw if the steps do not add up."""
    found = cash_walk(tables["invoices"], month)
    start = month - pd.offsets.MonthEnd(1)
    return block("bridge", unit="usd", title=f"{money(found.after)} owed, and it ties to the invoice list", sub="What customers owe, from one month end to the next",
                 steps=[{"label": f"Owed on {start:%b} {start.day}", "value": found.before, "total": True}, {"label": "Invoiced", "value": found.billed},
                        {"label": "Paid by customers", "value": -found.received, "tone": "go"}, {"label": f"Owed on {month:%b} {month.day}", "value": found.after, "total": True}])


# ---------- the board ----------

def build(ctx: Ctx) -> dict:
    frame = ctx.source.query(load_sql(APP, "customer_month"))
    frame["month"] = pd.to_datetime(frame["period"]).dt.strftime("%Y-%m-%d")
    tables, month = ctx.source.tables, pd.to_datetime(frame["period"]).max()
    rows = open_invoices(tables["invoices"], month)
    return {
        "facts": [{"month": row["month"], "entity": row["entity"], **{name: float(row[name]) for name in COUNTS}} for row in frame.to_dict("records")],
        "entities": sorted(frame["entity"].unique().tolist()),
        "entity_label": "Customer",
        "readings": READINGS,
        "measures": MEASURES,
        "pages": [
            board_page(
                "overview", "Overview", "home",
                block("hero", measure="overdue", measures=["open", "overdue", "share", "missed"], headline={"now": "*Call {leader}* first"}, board={"label": "Overdue"}),
                block("rank", 7, measure="overdue", title={"same": "{leader} owes the most late money"}),
                block("attention", 5),
                aging_table(rows, month),
            ),
            board_page("collections", "Collections", "budget", collections(rows, month), walk(tables, month)),
            board_page("close", "Close", "check", close(tables, month), seat_table(tables, month)),
            *shared_pages(agent="stream"),
        ],
    }
