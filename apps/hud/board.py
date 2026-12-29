"""HUD's board: what is measured, and which blocks go on which page. The kit in kit/ draws it.

The budget is added up from `facts` in the browser. The lists of bills, invoices and payouts come from billing.py.
"""
from __future__ import annotations

import csv
import io

import pandas as pd

from apps.hud.billing import FEE, Invoice, Payout, Sale, bank_statement, check_payouts, match_bank, open_invoices
from engine.bi import block, board_page, shared_pages
from engine.shell import Ctx
from engine.sources import load_sql

APP = "hud"
COUNTS = ["actual", "received", "budget"]
READINGS = [{"id": "received", "label": "Bills received"}, {"id": "all", "label": "With bills to come"}]
MEASURES = [
    {"id": "actual", "label": "Actual", "unit": "usd", "num": {"received": "received", "all": "actual"}},
    {"id": "budget", "label": "Budget", "unit": "usd", "num": {"received": "budget", "all": "budget"}},
    {"id": "used", "label": "Budget used", "unit": "pct", "num": {"received": "received", "all": "actual"},
     "den": {"received": "budget", "all": "budget"}},
]
TONES = {"Overdue": "stop", "Not in the bank": "stop", "Release": "wait", "Remind": "wait", "Not due": "go",
         "Pay": "go", "Pay part": "wait", "Hold": "stop"}


def money(value: float) -> str:
    return f"${value:,.0f}"


def day(value) -> str:
    return f"{pd.Timestamp(value):%B} {pd.Timestamp(value).day}"


def fact(label: str, value: float, unit: str = "usd") -> dict:
    return {"label": label, "value": round(float(value), 4), "unit": unit}


def names(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


# ---------- bills to come ----------

def bills_to_come(tables: dict[str, pd.DataFrame], month: pd.Timestamp) -> dict:
    """Work done this month whose bill had not arrived by month end: what to accrue at close."""
    bills, budget = tables["bills"], tables["budget"]
    bills = bills[bills["month"] == month]
    late = bills[~(bills["received_date"] <= month)].sort_values("amount", ascending=False)
    limits = budget[budget["month"] == month].groupby("line")["budget"].sum()
    items = []
    for row in late.itertuples():
        mine = bills[bills["line"] == row.line]
        other, total, limit = mine["amount"].sum() - row.amount, mine["amount"].sum(), float(limits.get(row.line, 0.0))
        over = total - limit
        items.append({
            "name": row.vendor, "detail": row.line, "entity": row.line, "value": float(row.amount),
            "tone": "stop" if over > 0 else "wait", "status": "Accrue now",
            "facts": [fact(f"Budget for {row.line.lower()}", limit), fact("Other bills this month", other), fact("This bill, expected", row.amount),
                      fact("Over budget" if over > 0 else "Left in the budget", abs(over))],
            "why": f"This bill alone takes {row.line.lower()} over budget." if over > 0 >= over - row.amount
                   else f"{row.line} is over budget with or without this bill." if over > 0 else f"{row.line} stays within budget.",
            "note": f"Month end entry for {month:%B %Y}\nDebit {row.line.lower()} {money(row.amount)}\nCredit accrued expenses {money(row.amount)}\n"
                    f"{row.vendor}, bill not received by {day(month)}. Reverse it when the bill arrives.",
        })
    return block("worklist", unit="usd", items=items, title=f"{money(late['amount'].sum())} of {month:%B} bills are still to come" if items else f"Every {month:%B} bill has arrived",
                 note_title="Entry to copy", empty="Nothing to accrue.")


# ---------- invoices ----------

def _invoice_words(item: Invoice) -> tuple[str, str]:
    """Why this call, and a note ready to send."""
    waiting = names(sorted(item.sellers)) if item.sellers else "No seller"
    kind = "statement" if item.billing == "account" else "invoice"
    hello = f"Hi {item.buyer} team,\n\n"
    if item.call == "Not in the bank":
        arrived = f"received {money(item.in_bank)}" if item.in_bank else "has not received it"
        return (f"The app says paid, so {waiting} can already ask for this money. The bank does not have it.",
                f"{hello}{item.number} for {money(item.amount)} shows as paid on our side, but our bank {arrived}. "
                f"Could you send the transfer receipt for the {'remaining ' if item.in_bank else ''}{money(item.open)}?")
    if item.call == "Overdue":
        return (f"The buyer already has the data. New purchases stay blocked and {waiting} cannot be paid until this arrives.",
                f"{hello}{kind.capitalize()} {item.number} for {money(item.open)} was due on {day(item.due)} and is {item.days_late} days late. "
                "New purchases are on hold until it is paid. Which day will the transfer go out?")
    if item.billing == "purchase":
        return ("Access starts once this is paid, so nothing is at risk yet.",
                f"{hello}{item.number} for {money(item.open)} is due on {day(item.due)}. Access starts as soon as the transfer arrives. "
                "Do you still want this purchase?")
    return ("Not late yet. A short reminder now costs less than a call later." if item.call == "Remind" else "Nothing to do yet.",
            f"{hello}A reminder that {kind} {item.number} for {money(item.open)} is due on {day(item.due)}. Is it scheduled on your side?")


def _when(item: Invoice) -> str:
    kind = "statement" if item.billing == "account" else "single purchase"
    return f"{item.number}, {kind}, due {pd.Timestamp(item.due):%b} {pd.Timestamp(item.due).day}"


def invoices(rows: list[Invoice], as_of) -> dict:
    urgent = [item for item in rows if TONES[item.call] == "stop"]
    items = []
    for item in rows:
        why, note = _invoice_words(item)
        items.append({
            "name": item.buyer, "detail": _when(item), "value": item.open, "tone": TONES[item.call],
            "status": f"{item.days_late} days late" if item.call == "Overdue" else item.call,
            "facts": [fact("Invoiced", item.amount), fact("In the bank", item.in_bank),
                      *(fact(f"Waiting: {seller}", amount) for seller, amount in sorted(item.sellers.items())), fact("Still to collect", item.open)],
            "why": why, "note": note,
        })
    title = f"{len(urgent)} {'invoice needs' if len(urgent) == 1 else 'invoices need'} a call" if urgent else "No invoice needs a call"
    return block("worklist", unit="usd", items=items, title=title, sub=f"Open on {day(as_of)}", note_title="Email to the buyer",
                 empty="Every invoice is in the bank.",
                 summary=[fact("Still to collect", sum(item.open for item in rows)),
                          fact("Overdue", sum(item.open for item in rows if item.call == "Overdue")),
                          fact("Paid in the app, not in the bank", sum(item.open for item in rows if item.marked_paid))])


# ---------- payouts ----------

def _payout_words(item: Payout) -> tuple[str, str]:
    hello = f"Hi {item.seller} team,\n\n"
    if item.call == "Pay":
        return ("The buyers' money is in the bank.",
                f"{hello}Your payout of {money(item.to_bank)} is approved. That is {money(item.requested)} in earnings less the 20% platform fee.")
    if item.call == "Hold":
        return ("The sale is marked paid, but the buyer's money never arrived.",
                f"{hello}We are holding your request for {money(item.requested)}. The buyer's transfer has not reached our bank yet. "
                "We are chasing it and will release the payout when it lands.")
    return (f"The bank backs {money(item.backed)} of {money(item.requested)}. When the rest lands, another {money(item.short * (1 - FEE))} can go out.",
            f"{hello}We can release {money(item.to_bank)} now. That is {money(item.backed)} in earnings less the 20% platform fee. "
            f"The other {money(item.short)} waits for money a buyer still owes.")


def short_day(value) -> str:
    return f"{pd.Timestamp(value):%b} {pd.Timestamp(value).day}"


def _step(label: str, value: float, note: str, tone: str = "go") -> dict:
    return {"label": label, "value": round(float(value), 4), "unit": "usd", "note": note, "tone": tone}


def _trail(sale: Sale) -> dict:
    """One sale from the app to the bank to the part that may be paid out."""
    share = min(sale.in_bank / sale.billed, 1.0)
    tone = "go" if share > 0.9999 else "wait" if share else "stop"
    found = {"reference": "by reference", "amount": "by payer and amount"}
    return {
        "name": sale.buyer, "detail": sale.invoice, "tone": tone,
        "steps": [_step("Sale", sale.amount, "this seller's part"),
                  _step("Marked paid", sale.billed, f"{short_day(sale.marked_paid)}, whole invoice"),
                  _step("In the bank", sale.in_bank, f"{short_day(sale.arrived)}, {found[sale.how]}" if sale.how else "no transfer found", tone),
                  _step("Backed", sale.counts, f"{share:.0%} arrived", tone)],
    }


def _payout_file(rows: list[Payout]) -> str:
    """The list someone approves before money moves, with room for who said yes and when."""
    out = io.StringIO()
    sheet = csv.writer(out, lineterminator="\n")
    sheet.writerow(["request", "seller", "requested", "earnings", "in_the_bank", "held_back", "platform_fee", "to_send", "call", "invoices", "approved_by", "approved_on"])
    for item in rows:
        sheet.writerow([item.number, item.seller, item.asked.date(), *(f"{value:.2f}" for value in (item.requested, item.backed, item.short, item.fee, item.to_bank)),
                        item.call, " ".join(sale.invoice for sale in item.sales), "", ""])
    return out.getvalue()


def payout_table(rows: list[Payout], as_of) -> dict | None:
    """What each seller asked for, what the bank received for it, and what is missing. The most missing comes first."""
    if not rows:
        return None
    short = sum(item.short for item in rows)
    return block("table", unit="usd", title=f"Hold {money(short)}: the buyers' money never arrived" if short > 0.01 else "The bank backs every payout",
                 sub=f"{len(rows)} payout {'request' if len(rows) == 1 else 'requests'} on {day(as_of)}", columns=["Seller", "Asked for", "In the bank", "Missing"],
                 span=7, rows=[{"name": item.seller, "status": item.call, "tone": TONES[item.call], "values": [round(value, 2) for value in (item.requested, item.backed, item.short)]}
                       for item in sorted(rows, key=lambda item: (-item.short, -item.requested))],
                 go={"page": "payouts", "label": "See each payout"})


def statement_bridge(tables: dict[str, pd.DataFrame], as_of) -> dict | None:
    """The month's bank reconciliation: what the app calls paid, walked to the bank statement."""
    found = bank_statement(tables, as_of)
    if not (found.marked_paid or found.in_bank):
        return None
    lines = match_bank(tables, as_of)
    loose = lines[lines["invoice_id"].isna() & (lines["received_date"] >= pd.Timestamp(as_of).replace(day=1))]
    steps = [{"label": "Marked paid in the app", "value": found.marked_paid, "total": True}, {"label": "Not in the bank", "value": -found.not_arrived, "tone": "stop"}]
    if abs(found.other_months) > 0.01:
        steps.append({"label": "Paid in another month", "value": found.other_months})
    steps += [{"label": "In the bank, no invoice", "value": found.no_invoice, "tone": "wait"}, {"label": "Bank statement", "value": found.in_bank, "total": True}]
    note = {"note": f"No invoice explains {money(found.no_invoice)} from: {names(sorted(set(loose['payer'].fillna('No name'))))}. It backs no payout until someone finds whose it is."} if len(loose) else {}
    return block("bridge", unit="usd", title=f"{pd.Timestamp(as_of):%B} ties to the bank statement", sub="What the app calls paid, against the bank", steps=steps, **note)


def payouts(rows: list[Payout], as_of) -> dict:
    items = []
    for item in rows:
        why, note = _payout_words(item)
        items.append({
            "name": item.seller, "detail": f"{item.number}, asked {pd.Timestamp(item.asked):%b} {pd.Timestamp(item.asked).day}, {'today' if not item.days else '1 day ago' if item.days == 1 else f'{item.days} days ago'}",
            "value": item.to_bank, "tone": TONES[item.call], "status": item.call,
            "facts": [fact("Earnings requested", item.requested), fact("Not in the bank", -item.short if item.short else 0),
                      fact("Platform fee, 20%", -item.fee if item.fee else 0), fact("Send to the seller", item.to_bank)],
            "why": why, "note": note, **({"trail": [_trail(sale) for sale in item.sales]} if item.sales else {}),
        })
    ready = sum(item.to_bank for item in rows)
    return block("worklist", unit="usd", items=items, title=f"{money(ready)} can go out today" if ready else "No payout to release", sub=f"Open requests on {day(as_of)}",
                 note_title="Message to the seller", trail_title="Sale by sale", open=next((index for index, item in enumerate(rows) if item.call != "Pay"), 0), empty="No open requests.",
                 summary=[fact("Asked for", sum(item.requested for item in rows)), fact("Missing", sum(item.short for item in rows)),
                          fact("Platform fee, 20%", sum(item.fee for item in rows))],
                 download={"label": "List to approve", "name": f"payouts-{pd.Timestamp(as_of):%Y-%m-%d}.csv", "text": _payout_file(rows)})


# ---------- the board ----------

def build(ctx: Ctx) -> dict:
    frame = ctx.source.query(load_sql(APP, "budget_used"))
    frame["month"] = pd.to_datetime(frame["period"]).dt.strftime("%Y-%m-%d")
    tables, closing = ctx.source.tables, pd.to_datetime(frame["period"]).max()
    requests = check_payouts(tables, closing)
    return {
        "facts": [{"month": row["month"], "entity": row["entity"], **{name: float(row[name]) for name in COUNTS}}
                  for row in frame.to_dict("records")],
        "entities": sorted(frame["entity"].unique().tolist()),
        "entity_label": "Budget line",
        "readings": READINGS,
        "measures": MEASURES,
        "pages": [
            board_page(
                "overview", "Overview", "home",
                block("hero", measure="used", measures=["actual", "budget", "used"],
                      headline={"received": "{leader} looks tightest", "all": "{leader} needs the budget talk"},
                      board={"label": "Of budget used"}),
                payout_table(requests, closing),
                block("attention", 5),
                block("rank", measure="used", rule="budget_used", draw="dots", ghost="Still to come",
                      title={"same": "{leader} uses the most of its budget",
                             "received": "{leader} leads on the bills received so far",
                             "all": "{leader} leads once every bill is counted"}),
                bills_to_come(tables, closing),
            ),
            board_page("payouts", "Payouts", "budget", payouts(requests, closing), statement_bridge(tables, closing)),
            board_page("invoices", "Invoices", "table", invoices(open_invoices(tables, closing), closing)),
            *shared_pages(agent="stream"),
        ],
    }
