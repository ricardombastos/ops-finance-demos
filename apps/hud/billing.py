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
class Sale:
    """One sale behind a payout request, followed from the app to the bank."""
    number: str
    buyer: str
    invoice: str
    amount: float  # this seller's part of the invoice
    marked_paid: pd.Timestamp
    billed: float  # the whole invoice
    in_bank: float
    arrived: pd.Timestamp | None
    how: str  # how the bank line was matched: "reference", "amount" or "" when nothing arrived

    @property
    def counts(self) -> float:
        return self.amount * min(self.in_bank / self.billed, 1.0)


@dataclass(frozen=True)
class Payout:
    number: str
    seller: str
    asked: pd.Timestamp
    days: int
    requested: float  # earnings, before the fee
    backed: float  # the part of the request that the bank has received
    sales: tuple[Sale, ...] = ()  # empty when the request cannot be split into whole sales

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


def match_bank(tables: dict[str, pd.DataFrame], as_of) -> pd.DataFrame:
    """Every bank line up to a day, with the invoice it pays and how that was decided.

    The reference decides. With no reference, the line pays an invoice from the same payer for the same amount, if there
    is exactly one and no other line names it. Anything else stays without an invoice, and backs no payout.
    """
    bank, invoices = tables["bank"], tables["invoices"]
    known = set(invoices["invoice_id"])
    unnamed = invoices[~invoices["invoice_id"].isin(bank["reference"].dropna())]
    found = []
    for line in bank.itertuples():
        if pd.notna(line.reference):
            found.append((line.reference, "reference") if line.reference in known else (None, ""))
            continue
        same = unnamed[(unnamed["buyer"] == line.payer) & (unnamed["amount"] == line.amount) & (unnamed["issued_date"] <= line.received_date)]
        found.append((same["invoice_id"].iloc[0], "amount") if len(same) == 1 else (None, ""))
    lines = bank.assign(invoice_id=[item[0] for item in found], how=[item[1] for item in found])
    return lines[lines["received_date"] <= pd.Timestamp(as_of)]


def _received(tables: dict[str, pd.DataFrame], as_of: pd.Timestamp) -> pd.Series:
    lines = match_bank(tables, as_of)
    return lines.dropna(subset=["invoice_id"]).groupby("invoice_id")["amount"].sum()


def open_invoices(tables: dict[str, pd.DataFrame], as_of) -> list[Invoice]:
    """Every issued invoice the bank has not received in full. Problems first, then the largest."""
    as_of = pd.Timestamp(as_of)
    issued = tables["invoices"][tables["invoices"]["issued_date"] <= as_of]
    received = _received(tables, as_of)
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


def _sales_behind(seller: str, tables: dict[str, pd.DataFrame], as_of: pd.Timestamp) -> list[Sale]:
    """The seller's sales on invoices the app marks as paid, each with what the bank shows."""
    lines = match_bank(tables, as_of).dropna(subset=["invoice_id"])
    mine = tables["sales"][tables["sales"]["seller"] == seller].drop(columns=["buyer"], errors="ignore")
    mine = mine.merge(tables["invoices"].rename(columns={"amount": "billed"})[["invoice_id", "buyer", "billed", "app_paid_date"]], on="invoice_id")
    sales = []
    for row in mine[mine["app_paid_date"] <= as_of].sort_values("app_paid_date", kind="stable").itertuples():
        arrived = lines[lines["invoice_id"] == row.invoice_id]
        sales.append(Sale(getattr(row, "sale_id", ""), row.buyer, row.invoice_id, float(row.amount), row.app_paid_date, float(row.billed), float(arrived["amount"].sum()),
                          arrived["received_date"].max() if len(arrived) else None, arrived["how"].iloc[-1] if len(arrived) else ""))
    return sales


@dataclass(frozen=True)
class Statement:
    """What the app marks as paid in one month, walked to what the bank statement shows."""
    marked_paid: float
    not_arrived: float  # marked paid this month, and still not in the bank
    other_months: float  # the bank and the app put the payment in different months
    no_invoice: float  # in the bank, and no invoice explains it
    in_bank: float

    @property
    def gap(self) -> float:
        return self.in_bank - (self.marked_paid - self.not_arrived + self.other_months + self.no_invoice)


def bank_statement(tables: dict[str, pd.DataFrame], as_of) -> Statement:
    as_of = pd.Timestamp(as_of)
    start, lines, invoices = as_of.replace(day=1), match_bank(tables, as_of), tables["invoices"]
    paid = invoices[invoices["app_paid_date"].between(start, as_of)]
    now = lines[lines["received_date"] >= start]
    got = paid["invoice_id"].map(_received(tables, as_of)).fillna(0.0)
    theirs = lines["invoice_id"].isin(paid["invoice_id"])
    early = lines.loc[theirs & (lines["received_date"] < start), "amount"].sum()
    others = now.loc[now["invoice_id"].notna() & ~now["invoice_id"].isin(paid["invoice_id"]), "amount"].sum()
    return Statement(float(paid["amount"].sum()), float((paid["amount"] - got).sum()), float(others - early),
                     float(now.loc[now["invoice_id"].isna(), "amount"].sum()), float(now["amount"].sum()))


def check_payouts(tables: dict[str, pd.DataFrame], as_of) -> list[Payout]:
    """Each open request against the money the bank received for that seller's sales. Longest wait first.

    A part-paid invoice counts in proportion for every seller on it. Earlier requests use the money first.
    """
    as_of = pd.Timestamp(as_of)
    sales = tables["sales"].merge(tables["invoices"][["invoice_id", "amount"]].rename(columns={"amount": "billed"}), on="invoice_id")
    share = (sales["invoice_id"].map(_received(tables, as_of)).fillna(0.0) / sales["billed"]).clip(upper=1.0)
    backed = (sales["amount"] * share).groupby(sales["seller"]).sum()
    found = []
    requests = tables["payouts"][tables["payouts"]["requested_date"] <= as_of].sort_values("requested_date")
    for seller, mine in requests.groupby("seller"):
        released = mine["released_date"].notna() & (mine["released_date"] <= as_of)
        left = float(backed.get(seller, 0.0)) - float(mine.loc[released, "earnings"].sum())
        behind = _sales_behind(seller, tables, as_of)
        for row in mine[~released].itertuples():
            covered = min(max(left, 0.0), float(row.earnings))
            left -= covered
            before = mine.loc[mine["requested_date"] < row.requested_date, "requested_date"].max()
            own = tuple(sale for sale in behind if sale.marked_paid <= row.requested_date and not sale.marked_paid <= before)
            ties = abs(sum(sale.amount for sale in own) - row.earnings) < 0.01 and abs(sum(sale.counts for sale in own) - covered) < 0.01
            found.append(Payout(row.request_id, seller, row.requested_date, (as_of - row.requested_date).days, float(row.earnings), covered, own if ties else ()))
    return sorted(found, key=lambda item: (-item.days, -item.requested))
