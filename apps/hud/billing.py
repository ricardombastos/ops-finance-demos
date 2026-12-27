"""Who to chase, and which payouts the bank can back. Plain sums over the sample tables, checked by tests."""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

FEE = 0.20  # DataVendor's public platform fee, taken when a seller withdraws to a bank
SOON = 7  # days before the due date to send a reminder


@dataclass(frozen=True)
class Invoice:
    number: str
    buyer: str
    billing: str
    due: pd.Timestamp
    amount: float
    in_bank: float
    marked_paid: bool
    days_late: int
    sellers: dict[str, float] = field(default_factory=dict)  # seller -> earnings that wait for this invoice

    @property
    def open(self) -> float:
        return max(self.amount - self.in_bank, 0.0)

    @property
    def call(self) -> str:
        if self.marked_paid:
            return "Not in the bank"
        if self.billing == "purchase":
            return "Release" if self.days_late > 0 else "Not due"
        if self.days_late > 0:
            return "Overdue"
        return "Remind" if self.days_late >= -SOON else "Not due"


@dataclass(frozen=True)
class Payout:
    number: str
    seller: str
    asked: pd.Timestamp
    days: int
    requested: float  # earnings, before the fee
    backed: float  # the part of the request that the bank has received

    @property
    def call(self) -> str:
        if self.backed >= self.requested - 0.01:
            return "Pay"
        return "Pay part" if self.backed > 0.01 else "Hold"

    @property
    def short(self) -> float:
        return self.requested - self.backed

    @property
    def fee(self) -> float:
        return self.backed * FEE

    @property
    def to_bank(self) -> float:
        return self.backed - self.fee


def _received(bank: pd.DataFrame, as_of: pd.Timestamp) -> pd.Series:
    return bank[bank["received_date"] <= as_of].groupby("invoice_id")["amount"].sum()


def open_invoices(tables: dict[str, pd.DataFrame], as_of) -> list[Invoice]:
    """Every issued invoice the bank has not received in full. Problems first, then the largest."""
    as_of = pd.Timestamp(as_of)
    issued = tables["invoices"][tables["invoices"]["issued_date"] <= as_of]
    received = _received(tables["bank"], as_of)
    found = []
    for row in issued.itertuples():
        in_bank = float(received.get(row.invoice_id, 0.0))
        if row.amount - in_bank < 0.01:
            continue
        mine = tables["sales"][tables["sales"]["invoice_id"] == row.invoice_id]
        missing = 1 - in_bank / row.amount
        found.append(Invoice(
            row.invoice_id, row.buyer, row.billing, row.due_date, float(row.amount), in_bank,
            bool(pd.notna(row.app_paid_date) and row.app_paid_date <= as_of), (as_of - row.due_date).days,
            {seller: float(amount) * missing for seller, amount in mine.groupby("seller")["amount"].sum().items()}))
    order = ["Overdue", "Not in the bank", "Release", "Remind", "Not due"]
    return sorted(found, key=lambda item: (order.index(item.call), -item.open))


def check_payouts(tables: dict[str, pd.DataFrame], as_of) -> list[Payout]:
    """Each open request against the money the bank received for that seller's sales. Longest wait first.

    A part-paid invoice counts in proportion for every seller on it. Earlier requests use the money first.
    """
    as_of = pd.Timestamp(as_of)
    sales = tables["sales"].merge(tables["invoices"][["invoice_id", "amount"]].rename(columns={"amount": "billed"}), on="invoice_id")
    share = (sales["invoice_id"].map(_received(tables["bank"], as_of)).fillna(0.0) / sales["billed"]).clip(upper=1.0)
    backed = (sales["amount"] * share).groupby(sales["seller"]).sum()
    found = []
    requests = tables["payouts"][tables["payouts"]["requested_date"] <= as_of].sort_values("requested_date")
    for seller, mine in requests.groupby("seller"):
        released = mine["released_date"].notna() & (mine["released_date"] <= as_of)
        left = float(backed.get(seller, 0.0)) - float(mine.loc[released, "earnings"].sum())
        for row in mine[~released].itertuples():
            covered = min(max(left, 0.0), float(row.earnings))
            left -= covered
            found.append(Payout(row.request_id, seller, row.requested_date, (as_of - row.requested_date).days, float(row.earnings), covered))
    return sorted(found, key=lambda item: (-item.days, -item.requested))
