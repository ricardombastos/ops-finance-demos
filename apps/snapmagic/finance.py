"""The sums behind Collections and Close: open invoices by age, the month's cash walk, seats and the close checks."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

AGES = ["Not due", "1 to 30", "31 to 60", "Past 60"]  # days late


@dataclass(frozen=True)
class Open:
    number: str
    customer: str
    due: pd.Timestamp
    amount: float
    paid: float
    days_late: int  # 0 when it is not due yet
    waiting_on: str

    @property
    def left(self) -> float:
        return self.amount - self.paid

    @property
    def age(self) -> str:
        late = self.days_late
        return AGES[0 if late <= 0 else 1 if late <= 30 else 2 if late <= 60 else 3]


def open_invoices(invoices: pd.DataFrame, day) -> list[Open]:
    """What customers still owe on a day, the latest first, then the largest."""
    day, rows = pd.Timestamp(day), []
    for row in invoices[invoices["issued_date"] <= day].itertuples():
        paid = float(row.paid_amount) if pd.notna(row.paid_date) and row.paid_date <= day else 0.0
        if row.amount - paid > 0.005:
            rows.append(Open(row.invoice_id, row.customer, row.due_date, float(row.amount), paid, max(0, (day - row.due_date).days),
                             row.waiting_on if isinstance(row.waiting_on, str) else ""))
    return sorted(rows, key=lambda item: (-item.days_late, -item.left, item.customer))


def aging(rows: list[Open]) -> dict[str, list[float]]:
    """What each customer owes, split by how late it is. The oldest money comes first."""
    table: dict[str, list[float]] = {}
    for item in rows:
        table.setdefault(item.customer, [0.0] * len(AGES))[AGES.index(item.age)] += item.left
    return dict(sorted(table.items(), key=lambda pair: tuple(-value for value in reversed(pair[1]))))


@dataclass(frozen=True)
class CashWalk:
    before: float
    billed: float
    received: float
    after: float


def cash_walk(invoices: pd.DataFrame, month) -> CashWalk:
    """What was owed a month ago, plus what was billed, less what was paid. It has to end on the open invoices."""
    month = pd.Timestamp(month)
    start = month - pd.offsets.MonthEnd(1)
    owed = lambda day: sum(item.left for item in open_invoices(invoices, day))
    inside = lambda column: (invoices[column] > start) & (invoices[column] <= month)
    return CashWalk(owed(start), float(invoices.loc[inside("issued_date"), "amount"].sum()),
                    float(invoices.loc[inside("paid_date"), "paid_amount"].sum()), owed(month))


def seats(software: pd.DataFrame, month) -> pd.DataFrame:
    """Each tool's seats in a month and what the unused ones cost, the most wasted first."""
    rows = software[software["month"] == pd.Timestamp(month)].copy()
    rows["unused"] = rows["seats_paid"] - rows["seats_used"]
    rows["unused_cost"] = rows["unused"] * rows["seat_price"]
    return rows.sort_values(["unused_cost", "tool"], ascending=[False, True])


def missing_receipts(expenses: pd.DataFrame, month) -> pd.DataFrame:
    month = pd.Timestamp(month)
    rows = expenses[expenses["month"] == month]
    return rows[~(rows["receipt_date"] <= month)].sort_values("amount", ascending=False)
