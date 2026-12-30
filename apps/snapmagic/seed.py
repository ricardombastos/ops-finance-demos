"""Fictional sample data for the SnapMagic demo.

Nothing here is SnapMagic's data. Customers, amounts, teams, tools and prices are all made up.

With stories=True four problems are planted so the flags have something to find.
With stories=False everything is calm and no rule should fire.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MONTHS = pd.date_range("2026-01-31", "2026-12-31", freq="ME")
TERMS = {"Supplier Wren": 20}  # days to pay, 30 for everyone else
LAST = len(MONTHS) - 1

# customer: media campaign a month, part listings a month, days it usually takes to pay
CUSTOMERS = {
    "Distributor Heron": (21_000, 8_600, 26),
    "Distributor Lark": (16_500, 7_400, 24),
    "Supplier Birch": (0, 5_200, 22),
    "Supplier Cedar": (14_800, 6_200, 25),
    "Supplier Maple": (12_000, 6_400, 27),
    "Supplier Slate": (9_500, 4_800, 23),
    "Supplier Wren": (7_200, 3_900, 41),  # always about three weeks late, and always pays
}
# tool: seats paid, seats used, price of a seat a month
TOOLS = {
    "AI coding tools": (14, 13, 140.0),
    "CRM": (16, 15, 95.0),
    "Design tools": (22, 20, 110.0),
    "Project tracker": (24, 23, 15.0),
    "Support chat": (10, 10, 85.0),
}
TEAMS = {"Customer Success": (5, 90), "Engineering": (4, 110), "Sales": (7, 260)}  # expenses a month, usual size
PEOPLE = 26


def build_tables(seed: int = 7, stories: bool = True) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    work, invoices, software, expenses, payroll = [], [], [], [], []
    for position, month in enumerate(MONTHS):
        for index, (customer, (campaign, listings, days)) in enumerate(CUSTOMERS.items(), start=1):
            number = f"INV-{month:%y%m}-{index:02d}"
            campaign = round(campaign * rng.normal(1, 0.03), -2)
            # Story: the campaign ran in December and nobody added it to the invoice.
            missed = stories and customer == "Supplier Cedar" and position == LAST
            if campaign:
                work.append((f"W-{month:%y%m}-{index:02d}A", month, customer, "Media campaign", campaign, None if missed else number))
            work.append((f"W-{month:%y%m}-{index:02d}B", month, customer, "Part listings", float(listings), number))
            amount = listings + (0 if missed else campaign)
            paid_on, paid, hold = month + pd.Timedelta(days=int(days + rng.integers(-2, 3))), float(amount), None
            if stories and customer == "Distributor Heron" and position == LAST - 3:
                paid_on, paid, hold = pd.NaT, 0.0, "Purchase order"  # Story: September waits for a purchase order number.
            if stories and customer == "Supplier Maple" and position == LAST - 2:
                paid, hold = amount / 2, "Question"  # Half of October was paid, with a question about the rest. Within the limit.
            if paid_on > MONTHS[-1]:
                paid_on, paid = pd.NaT, 0.0
            invoices.append((number, customer, month, month + pd.Timedelta(days=TERMS.get(customer, 30)), float(amount), paid_on, float(paid), hold))

        for tool, (seats, used, price) in TOOLS.items():
            if stories and tool in ("AI coding tools", "CRM"):
                seats += max(0, position - 5)  # Story: a seat is added every month and nobody new uses it.
            software.append((month, tool, seats, used, price))

        for team, (count, size) in TEAMS.items():
            for index in range(1, count + 1):
                amount = round(float(size * rng.uniform(0.6, 1.5)), 2)
                spent = month - pd.Timedelta(days=int(rng.integers(3, 26)))
                received = spent + pd.Timedelta(days=2)
                # Story: most of the sales team's December receipts never came in.
                if stories and team == "Sales" and position == LAST and index > 2:
                    received = pd.NaT
                expenses.append((f"E-{month:%y%m}-{team[:1]}{index}", month, team, amount, spent, received))
        payroll.append((month, PEOPLE, PEOPLE))
    return {
        "work": pd.DataFrame(work, columns=["work_id", "month", "customer", "service", "amount", "invoice_id"]),
        "invoices": pd.DataFrame(invoices, columns=["invoice_id", "customer", "issued_date", "due_date", "amount", "paid_date", "paid_amount", "waiting_on"]),
        "software": pd.DataFrame(software, columns=["month", "tool", "seats_paid", "seats_used", "seat_price"]),
        "expenses": pd.DataFrame(expenses, columns=["expense_id", "month", "team", "amount", "spent_date", "receipt_date"]),
        "payroll": pd.DataFrame(payroll, columns=["month", "people_on_team", "people_paid"]),
    }
