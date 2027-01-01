"""Fictional sample data for the ARQ demo.

Nothing here is ARQ's data. The offers' dates and points are the public ones. Who joined, who stayed, what a point costs
and the partner's bill are all made up. Customers are numbers.

With stories=True four problems are planted so the flags have something to find.
With stories=False everything is calm and no rule should fire.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

MONTHS = pd.date_range("2027-01-31", "2027-03-31", freq="ME")  # January is the first month end with every offer checked
USD_PER_1000 = round(29 / 5.70, 4)  # R$29 for 1,000 points, at R$5.70 a dollar
CHECK = 30  # days from joining to the check
LIST_MADE = 25  # the day the partner's list is made, which is too early


@dataclass(frozen=True)
class Offer:
    days: pd.DatetimeIndex
    points: int
    per_usd: int
    most: int
    people: int
    stay: tuple[float, float, float]  # still active in January, February and March
    on_time: float  # share credited within 30 days of the check
    soonest: int = 3  # days until the first points arrive


def _days(first: str, last: str) -> pd.DatetimeIndex:
    return pd.date_range(first, last)


AUTUMN, FRIDAY, DECEMBER = _days("2026-10-27", "2026-11-03"), _days("2026-11-25", "2026-11-26"), _days("2026-12-17", "2026-12-24")
STANDARD = _days("2026-10-27", "2026-12-24").difference(AUTUMN).difference(FRIDAY).difference(DECEMBER)  # the same weeks
OFFERS = {
    "1 point per $1": Offer(FRIDAY, 0, 1, 10_000, 900, (0.68, 0.64, 0.61), 0.982),
    "3,500 points": Offer(STANDARD, 3_500, 0, 3_500, 5_600, (0.49, 0.45, 0.41), 0.974),
    "5,500 points": Offer(AUTUMN, 5_500, 0, 5_500, 3_100, (0.46, 0.40, 0.348), 0.978),  # Story: heading for the limit.
    "10,000 points": Offer(DECEMBER, 10_000, 0, 10_000, 6_200, (0.72, 0.41, 0.24), 0.924, 10),  # Story: they left once the points came, and some came late.
}
CALM = {"5,500 points": ((0.46, 0.455, 0.45), 0.978), "10,000 points": ((0.70, 0.68, 0.66), 0.975)}


def _converted(rng: np.random.Generator, offer: Offer, size: int) -> np.ndarray:
    """Most people convert exactly what the offer asks for. Paid by the dollar, they convert much more."""
    if offer.per_usd:
        return (rng.beta(1.5, 2, size) * 968).round() * 10 + 100
    return np.where(rng.random(size) < 0.85, 100, rng.integers(11, 31, size) * 10).astype(float)


def build_tables(seed: int = 7, stories: bool = True) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    frames = []
    for name, offer in OFFERS.items():
        december = name == "10,000 points"
        groups = {
            "kept": offer.people,
            "back early": round(offer.people * 0.03),  # changed the dollars back in time to be left off the list
            "back late": 0 if not december else 290 if stories else 20,  # Story: changed them back after the list was made.
            "card first": 0 if not december else 64 if stories else 6,  # Story: spent some on the card, so held less than $100.
        }
        group = np.repeat(list(groups), list(groups.values()))
        frames.append(pd.DataFrame({"offer": name, "group": group, "joined_date": rng.choice(offer.days, len(group)),
                                    "converted_usd": np.where(group == "card first", 100.0, _converted(rng, offer, len(group)))}))
    people = pd.concat(frames).sort_values("joined_date", kind="stable").reset_index(drop=True)
    size, group = len(people), people["group"]
    people["customer_id"] = 104_001 + people.index
    people["check_date"] = people["joined_date"] + pd.Timedelta(days=CHECK)
    people["fee_usd"] = (people["converted_usd"] * 0.005).round(2)
    back = group.str.startswith("back")
    after = np.where(group == "back early", rng.integers(3, LIST_MADE + 1, size), rng.integers(LIST_MADE + 1, CHECK, size))
    people["changed_back_date"] = (people["joined_date"] + pd.to_timedelta(after, "D")).where(back)
    people["changed_back_usd"] = people["converted_usd"].where(back, 0.0)
    spare = (group == "kept") & people["converted_usd"].between(150, 300) & (people["offer"] != "1 point per $1")
    people["card_spend_usd"] = np.select([group == "card first", spare], [rng.integers(5, 61, size), rng.integers(0, 41, size)], 0).astype(float)
    people["held_usd"] = people["converted_usd"] - people["changed_back_usd"] - people["card_spend_usd"]

    active, lines = [], []
    for name, offer in OFFERS.items():
        stay, on_time = (offer.stay, offer.on_time) if stories or name not in CALM else CALM[name]
        for kind, shares in {"kept": stay, "back early": (0.25, 0.08, 0.04), "back late": (0.25, 0.08, 0.04), "card first": (0.92, 0.80, 0.64)}.items():
            ids = people.loc[(people["offer"] == name) & (group == kind), "customer_id"].to_numpy()
            order = rng.permutation(len(ids))  # whoever is active in March was active before
            for month, share in zip(MONTHS, shares):
                active.append(pd.DataFrame({"month": month, "customer_id": ids[order < round(len(ids) * share)]}))
        billed = people[(people["offer"] == name) & group.isin(["kept", "back late"])]
        late = np.zeros(len(billed), dtype=bool)
        late[rng.choice(np.flatnonzero(billed["group"] == "kept"), round(offer.people * (1 - on_time)), replace=False)] = True
        wait = np.where(late, rng.integers(31, 42, len(billed)), rng.integers(offer.soonest, 30, len(billed)))
        points = np.minimum(offer.points + offer.per_usd * billed["converted_usd"], offer.most)
        lines.append(pd.DataFrame({"customer_id": billed["customer_id"], "offer": name, "points": points.astype(int),
                                   "credited_date": billed["check_date"] + pd.to_timedelta(wait, "D")}))
    # Story: people who had already used another offer were credited for the standard one too.
    twice = people.loc[people["offer"].isin(["1 point per $1", "5,500 points"]) & (group == "kept"), "customer_id"]
    twice = np.sort(rng.choice(twice, 212 if stories else 20, replace=False))
    lines.append(pd.DataFrame({"customer_id": twice, "offer": "3,500 points", "points": 3_500, "credited_date": rng.choice(_days("2027-01-05", "2027-02-25"), len(twice))}))
    bill = pd.concat(lines).sort_values(["credited_date", "customer_id"], kind="stable").reset_index(drop=True)
    bill.insert(0, "line_id", [f"B{number:05d}" for number in range(1, len(bill) + 1)])
    bill["amount_usd"] = (bill["points"] * USD_PER_1000 / 1000).round(2)
    return {
        "customers": people[["customer_id", "offer", "joined_date", "check_date", "converted_usd", "fee_usd", "changed_back_date", "changed_back_usd", "card_spend_usd", "held_usd"]],
        "offers": pd.DataFrame([(name, offer.points, offer.per_usd, offer.most, USD_PER_1000) for name, offer in OFFERS.items()],
                               columns=["offer", "points", "points_per_usd", "most_points", "usd_per_1000_points"]),
        "bill": bill,
        "activity": pd.concat(active).sort_values(["month", "customer_id"], kind="stable").reset_index(drop=True),
    }
