"""Fictional sample data for the HUD demo.

Nothing here is HUD's data. The 20% seller fee, the 30-day terms and the $50,000 account limit are public DataVendor
rules. Every budget, bill, buyer, seller, invoice and payout is made up.

A bank line carries what a statement shows: who sent it, the reference they typed and the amount. Matching it to an
invoice is the work, so no invoice number is stored here.

With stories=True five problems are planted so the flags have something to find.
With stories=False everything is calm and no rule should fire.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MONTHS = pd.date_range("2025-12-31", "2026-11-30", freq="ME")
LAST = len(MONTHS) - 1

# line: monthly budget, then its bills as (vendor, share of budget, days after month end that the bill arrives)
LINES = {
    "People": (410_000, [("Payroll", 0.96, -1)]),
    "Compute": (210_000, [("Cloud provider A", 0.90, -2), ("Cloud provider B", 0.02, 5)]),
    "Model tokens": (95_000, [("Model provider A", 0.55, -1), ("Model provider B", 0.36, 2)]),
    "Contractors": (62_000, [("Contract engineers", 0.98, -3)]),
    "Software": (28_000, [("Software tools", 0.91, -4)]),
    "Office and travel": (45_000, [("Rent and office", 0.62, -6), ("Company card", 0.22, 3)]),
}
# Story: from August, work moves to a second cloud provider whose bill arrives after month end.
CLOUD_A = {8: 0.92, 9: 0.91, 10: 0.90, 11: 0.88}
CLOUD_B = {8: 0.07, 9: 0.12, 10: 0.17, 11: 0.36}

# buyer on a monthly account: purchases a month, and the two sellers it buys from with the first one's share
BUYERS = {
    "Lab Alder": (19_000, "Seller Flint", "Seller Slate", 0.6),
    "Lab Birch": (14_600, "Seller Jade", "Seller Topaz", 0.5),
    "Lab Cedar": (24_000, "Seller Onyx", "Seller Opal", 0.6),
    "Lab Fir": (11_000, "Seller Flint", "Seller Opal", 0.4),
    "Lab Hazel": (27_000, "Seller Slate", "Seller Topaz", 0.7),
    "Lab Maple": (26_000, "Seller Opal", "Seller Flint", 0.5),
}
MAPLE_STEP = 3_500  # Story: Lab Maple buys this much more every month since June.
CEDAR_SENT = 16_400  # Story: the bank transfer for Lab Cedar's October statement.
NO_REFERENCE = ("Lab Hazel", "2026-11-23")  # Story: a full transfer sent with the reference left blank.
UNKNOWN = ("2026-11-25", "Unnamed sender", 4_250)  # Story: money in the bank that belongs to no invoice yet.


def _day(month_end: pd.Timestamp, day: int) -> pd.Timestamp:
    return month_end.replace(day=day)


def _spending(rng, stories: bool) -> tuple[pd.DataFrame, pd.DataFrame]:
    budget, bills = [], []
    for position, month in enumerate(MONTHS):
        for line, (amount, vendors) in LINES.items():
            budget.append((month, line, float(amount)))
            for vendor, share, arrives in vendors:
                if stories:
                    share = {"Cloud provider A": CLOUD_A, "Cloud provider B": CLOUD_B}.get(vendor, {}).get(position, share)
                received = month + pd.Timedelta(days=arrives)
                bills.append((f"BILL-{len(bills) + 1:04d}", month, line, vendor, float(round(amount * (share + rng.normal(0, 0.002)), -2)),
                              received if received <= MONTHS[-1] else pd.NaT))
    return (pd.DataFrame(budget, columns=["month", "line", "budget"]),
            pd.DataFrame(bills, columns=["bill_id", "month", "line", "vendor", "amount", "received_date"]))


def _marketplace(rng, stories: bool) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Account purchases of one month go on a statement issued on the 1st of the next, due 30 days later."""
    invoices, sales, bank = [], [], []

    def sell(invoice, buyer, seller, billing, when, amount):
        sales.append((f"SALE-{len(sales) + 1:04d}", invoice, buyer, seller, billing, when, float(amount)))

    def bill(buyer, billing, issued, amount, paid, sent=None):
        number = f"{'ST' if billing == 'account' else 'INV'}-{len(invoices) + 1:04d}"
        invoices.append((number, buyer, billing, issued, issued + pd.Timedelta(days=30), float(amount), paid))
        sent = amount if sent is None else sent
        if paid is not pd.NaT and sent:
            blank = stories and (buyer, str(paid.date())) == NO_REFERENCE
            bank.append((f"BANK-{len(bank) + 1:04d}", paid, buyer, None if blank else number, float(sent)))
        return number

    # One month earlier than the budget, so the first month end already has a statement behind it.
    for position, month in enumerate(pd.date_range("2025-11-30", "2026-11-30", freq="ME"), start=-1):
        for index, (buyer, (base, first, second, share)) in enumerate(BUYERS.items()):
            amount = round(base * (1 + rng.normal(0, 0.01)), -1)
            if stories and buyer == "Lab Maple":
                amount = round(base + MAPLE_STEP * max(0, position - 6) + rng.normal(0, 150), -1)
            late = stories and buyer == "Lab Birch" and position >= 9
            if late and position == LAST:
                continue  # new purchases stop while a statement is overdue
            number = None
            if position < LAST:
                issued = month + pd.Timedelta(days=1)
                paid = pd.NaT if late else issued + pd.Timedelta(days=17 + (index * 5 + position * 3) % 9)
                short = stories and buyer == "Lab Cedar" and position == LAST - 1
                if short:
                    amount, paid = float(base), pd.Timestamp("2026-11-24")
                number = bill(buyer, "account", issued, amount, paid, CEDAR_SENT if short else None)
            part = round(amount * share, -1)
            sell(number, buyer, first, "account", _day(month, 9), part)
            sell(number, buyer, second, "account", _day(month, 19), amount - part)

    # Single purchases: access starts once the invoice is paid.
    for position, month in enumerate(MONTHS[:-1]):
        buyer, seller = [("Lab Hazel", "Seller Onyx"), ("Lab Alder", "Seller Flint"), ("Lab Fir", "Seller Slate")][position % 3]
        amount = 5_000 + 500 * (position % 4)
        sell(bill(buyer, "purchase", _day(month, 4), amount, _day(month, 16)), buyer, seller, "purchase", _day(month, 4), amount)
    sell(bill("Lab Fir", "purchase", pd.Timestamp("2026-11-12"), 18_000, pd.NaT), "Lab Fir", "Seller Slate", "purchase", pd.Timestamp("2026-11-12"), 18_000)
    if stories:  # Story: marked paid in the app, and nothing reached the bank.
        sell(bill("Lab Cedar", "purchase", pd.Timestamp("2026-11-10"), 6_200, pd.Timestamp("2026-11-27"), 0),
             "Lab Cedar", "Seller Jade", "purchase", pd.Timestamp("2026-11-10"), 6_200)
        when, payer, amount = UNKNOWN
        bank.append((f"BANK-{len(bank) + 1:04d}", pd.Timestamp(when), payer, None, float(amount)))
    return (pd.DataFrame(invoices, columns=["invoice_id", "buyer", "billing", "issued_date", "due_date", "amount", "app_paid_date"]),
            pd.DataFrame(sales, columns=["sale_id", "invoice_id", "buyer", "seller", "billing", "sold_date", "amount"]),
            pd.DataFrame(bank, columns=["receipt_id", "received_date", "payer", "reference", "amount"]))


def _payouts(invoices: pd.DataFrame, sales: pd.DataFrame, stories: bool) -> pd.DataFrame:
    """Once a month each seller asks for everything the app shows as paid. A review takes about three days."""
    earned = sales.merge(invoices[["invoice_id", "app_paid_date"]], on="invoice_id")
    rows = []
    for index, seller in enumerate(sorted(sales["seller"].unique())):
        mine, taken = earned[earned["seller"] == seller], 0.0
        for position, month in enumerate(MONTHS):
            asked = month - pd.Timedelta(days=(position + index) % 3)
            released = asked + pd.Timedelta(days=3)
            if stories and seller == "Seller Slate" and position == LAST - 1:
                continue  # it asks for October's earnings in November
            if position == LAST:
                if stories and seller == "Seller Slate":
                    asked = pd.Timestamp("2026-11-19")  # Story: nobody has looked at it for 11 days.
                released = pd.NaT
            ready = float(mine.loc[mine["app_paid_date"] <= asked, "amount"].sum()) - taken
            if ready <= 0:
                continue
            taken += ready
            rows.append((f"PAY-{len(rows) + 1:04d}", seller, asked, ready, released))
    return pd.DataFrame(rows, columns=["request_id", "seller", "requested_date", "earnings", "released_date"])


def build_tables(seed: int = 7, stories: bool = True) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    budget, bills = _spending(rng, stories)
    invoices, sales, bank = _marketplace(rng, stories)
    return {"budget": budget, "bills": bills, "invoices": invoices, "sales": sales, "bank": bank,
            "payouts": _payouts(invoices, sales, stories)}
