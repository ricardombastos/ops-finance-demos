"""What a customer pays, what they cost, and what happens to both when a price changes.

Plan prices and limits are AgentMail's public ones. Costs are public list prices from Amazon and Stripe plus one
assumption for support time. No page code here, so tests can check the math on its own.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Plan:
    base: float
    inboxes: int
    domains: int
    sends: int
    seats: int


@dataclass(frozen=True)
class Prices:
    developer: Plan = Plan(20, 10, 10, 10_000, 2)
    startup: Plan = Plan(200, 150, 150, 150_000, 10)
    inbox: float = 1.0
    domain: float = 2.0
    sends_1000: float = 2.0
    seat: float = 5.0

    def moved(self, inbox: float | None = None, developer: float | None = None, startup: float | None = None) -> "Prices":
        return replace(self, inbox=self.inbox if inbox is None else inbox,
                       developer=replace(self.developer, base=self.developer.base if developer is None else developer),
                       startup=replace(self.startup, base=self.startup.base if startup is None else startup))


NOW = Prices()
BEFORE_DECEMBER = Prices(inbox=2.0)
DEVELOPER_STORAGE = 10  # GB. The Developer plan stops here and has no storage add-on.

# Amazon SES and S3 list prices, Stripe card and subscription fees, and support at $60 an hour (assumed).
UNIT_COSTS = {
    "sent_1000": 0.10, "gb_sent": 0.12, "received_1000": 0.10,
    "gb_received": round(0.09 / 1000 * 1_000_000 / 256, 4),  # $0.09 per 1,000 pieces of 256 KB
    "gb_stored": 0.023, "support_minute": 1.0, "card_share": 0.036, "card_fee": 0.30,
}


def bill(plan: Plan, use: pd.DataFrame, prices: Prices) -> np.ndarray:
    """The monthly price of a plan with the add-ons this use needs. Sends are sold in blocks of 1,000."""
    over = lambda column, included: np.maximum(use[column].to_numpy(dtype=float) - included, 0)
    return (plan.base + over("inboxes", plan.inboxes) * prices.inbox + over("domains", plan.domains) * prices.domain
            + np.ceil(over("sent", plan.sends) / 1000) * prices.sends_1000 + over("seats", plan.seats) * prices.seat)


def fits_developer(use: pd.DataFrame, most_inboxes: float = np.inf) -> np.ndarray:
    """Add-ons can stretch every Developer limit except storage and the SOC 2 report, up to a ceiling on inboxes."""
    return ((use["needs_soc2"] == 0) & (use["gb_stored"] <= DEVELOPER_STORAGE) & (use["inboxes"] <= most_inboxes)).to_numpy()


def usage_cost(use: pd.DataFrame, costs: dict[str, float] = UNIT_COSTS) -> np.ndarray:
    """Everything a customer costs except card fees, which depend on the bill."""
    return (use["sent"] / 1000 * costs["sent_1000"] + use["gb_sent"] * costs["gb_sent"]
            + use["received"] / 1000 * costs["received_1000"] + use["gb_received"] * costs["gb_received"]
            + use["gb_stored"] * costs["gb_stored"] + use["support_minutes"] * costs["support_minute"]).to_numpy()


def card_fee(amount: np.ndarray, costs: dict[str, float] = UNIT_COSTS) -> np.ndarray:
    return np.where(amount > 0, amount * costs["card_share"] + costs["card_fee"], 0.0)


@dataclass(frozen=True)
class Outcome:
    profit: float     # change in gross profit a month, expected
    revenue: float    # change in revenue a month, expected
    switched: float   # customers who end up on a cheaper plan
    left: float       # customers who leave


class Book:
    """The paying customers in one month, ready to be priced again."""

    def __init__(self, use: pd.DataFrame, paid: np.ndarray, costs: dict[str, float] = UNIT_COSTS):
        self.use, self.paid, self.costs = use, np.asarray(paid, dtype=float), costs
        self.cost = usage_cost(use, costs)
        self.on_startup = (use["plan"] == "Startup").to_numpy()
        self.profit = self.paid - card_fee(self.paid, costs) - self.cost

    def cheaper_on_developer(self, prices: Prices, most_inboxes: float = np.inf) -> np.ndarray:
        """Startup customers whose use would cost less on Developer with add-ons."""
        return (self.on_startup & fits_developer(self.use, most_inboxes)
                & (bill(prices.developer, self.use, prices) < bill(prices.startup, self.use, prices)))

    def reprice(self, prices: Prices, most_inboxes: float = np.inf) -> "Repriced":
        return Repriced(self, prices, most_inboxes)


class Repriced:
    """One price list applied to the book. Ask it for an outcome under any guess about how customers react."""

    def __init__(self, book: Book, prices: Prices, most_inboxes: float):
        developer, startup = bill(prices.developer, book.use, prices), bill(prices.startup, book.use, prices)
        self.book = book
        self.stay = np.where(book.on_startup, startup, developer)
        self.moves = np.where(book.on_startup, book.cheaper_on_developer(prices, most_inboxes), startup < developer)
        self.other = np.where(self.moves, np.where(book.on_startup, developer, startup), self.stay)
        self._saved: dict[float, tuple] = {}

    def _sums(self, leave: float) -> tuple[np.ndarray, np.ndarray]:
        """Profit, revenue and customers lost, if nobody switches and if everyone who gains from it does."""
        if leave not in self._saved:
            book, found = self.book, []
            for amount in (self.stay, self.other):
                gone = np.clip(leave * (amount / book.paid - 1), 0, 1)
                kept = 1 - gone
                found.append(np.array([(kept * (amount - card_fee(amount, book.costs) - book.cost)).sum(), (kept * amount).sum(), gone.sum()]))
            self._saved[leave] = tuple(found)
        return self._saved[leave]

    def outcome(self, switch: float, leave: float) -> Outcome:
        """switch: the share of customers who move once the other plan is cheaper.
        leave: the share lost for a bill twice as high, in proportion for smaller rises. A lower bill brings nobody in."""
        none, all_ = self._sums(leave)
        profit, revenue, left = none + switch * (all_ - none)
        return Outcome(float(profit - self.book.profit.sum()), float(revenue - self.book.paid.sum()),
                       float(switch * (self.moves & self.book.on_startup).sum()), float(left))

    def against(self, base: "Repriced", switch: float, leave: float) -> tuple[Outcome, float, float]:
        """This price list minus another one, under the same guesses. Then the lowest and highest profit if both guesses
        are off: a quarter more or fewer customers switch, and half or twice as many leave."""
        one, two = self.outcome(switch, leave), base.outcome(switch, leave)
        middle = Outcome(one.profit - two.profit, one.revenue - two.revenue, one.switched, one.left)
        ends = [self.outcome(share, leave * times).profit - base.outcome(share, leave * times).profit
                for share in (max(switch - 0.25, 0), min(switch + 0.25, 1)) for times in (0.5, 2)]
        return middle, min(middle.profit, *ends), max(middle.profit, *ends)
