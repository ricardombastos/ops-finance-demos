"""The sums behind the next offer and the points bill. board.py draws them, tests check them.

What an offer costs: the points, minus the fee on the same dollars, divided by the customers who are still there.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

LEAST_HELD = 100  # dollars a new customer still has to hold at the check
MOST = 10_000  # points one person can earn from an offer
FEE = 0.005  # what converting costs the customer, as a share of the amount
BRL_PER_USD = 5.70
A_MONTH = 7.0  # made up: what an active customer brings in a month
SPREAD = 0.03  # the range: this share more or fewer people stay


@dataclass(frozen=True)
class Answer:
    cost: float  # per customer kept
    low: float
    high: float
    months: float  # until an active customer has brought that much in
    least: float | None  # the share that has to stay for the cost to meet the limit. None when no share does


def next_offer(first: float, per_usd: float, stay: float, brl_per_1000: float, limit: float) -> Answer:
    """first: points for the first $100. per_usd: points for each dollar after that, until the most one person can earn.

    Everyone who joins is paid the first step. Only people who stay earn the second, and here they all earn all of it.
    """
    point = brl_per_1000 / 1000 / BRL_PER_USD
    step_one = first * point - LEAST_HELD * FEE
    dollars = (MOST - first) / per_usd if per_usd else 0
    step_two = max(dollars * (per_usd * point - FEE), 0)  # a fee above the points is left out, not counted as a gain
    cost, low, high = (step_one / share + step_two for share in (stay, stay + SPREAD, stay - SPREAD))
    return Answer(cost, low, high, cost / A_MONTH, step_one / (limit - step_two) if limit > step_two else None)


# ---------- the points bill ----------

def _promised(people: pd.DataFrame, offers: pd.DataFrame, held: pd.Series) -> pd.DataFrame:
    """What each person's own offer pays for the dollars they held."""
    terms = offers.set_index("offer").loc[people["offer"]].reset_index(drop=True)
    points = np.minimum(terms["points"] + terms["points_per_usd"] * np.floor(held.to_numpy()), terms["most_points"])
    return people.reset_index(drop=True).assign(points=points, points_usd=(points * terms["usd_per_1000_points"] / 1000).round(2))


def check_bill(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Every line of the partner's bill, with what the offer's own rules say it should be and one reason."""
    people = tables["customers"]
    people = _promised(people, tables["offers"], people["held_usd"]).rename(columns={"offer": "own_offer"}).drop(columns="points")
    lines = tables["bill"].merge(people, on="customer_id", how="left")
    own, held = lines["offer"] == lines["own_offer"], lines["held_usd"] >= LEAST_HELD
    once = ~lines.duplicated(["customer_id", "offer"])
    lines["due_usd"] = lines["points_usd"].where(own & held & once, 0.0)
    lines["reason"] = np.select([(lines["due_usd"] - lines["amount_usd"]).abs() < 0.005, own & ~held & once & (lines["changed_back_usd"] > 0),
                                 lines["own_offer"].notna() & ~own & held & once], ["Owed", "Changed back", "Second offer"], "Does not match")
    return lines


def spent_first(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """People who missed the points only because they spent some of the dollars on the card, with what paying them would cost."""
    people = tables["customers"]
    kept = people["converted_usd"] - people["changed_back_usd"]
    people = people[(people["held_usd"] < LEAST_HELD) & (kept >= LEAST_HELD) & (people["card_spend_usd"] > 0)]
    return _promised(people, tables["offers"], people["converted_usd"] - people["changed_back_usd"])
