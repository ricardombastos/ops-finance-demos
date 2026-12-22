"""Fictional sample data for the Lance demo.

Nothing here is Lance's data. The shape follows public facts (a monthly price per hotel, installs
that run over the hotel's own phone system, install crews that travel to each hotel,
security reviews before a group signs). Hotel groups, prices and results are made up.

With stories=True four problems are planted so the flags have something to find.
With stories=False everything is calm and no rule should fire.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MONTHS = pd.date_range("2025-12-31", "2026-11-30", freq="ME")
SIGNED = [2, 2, 3, 3, 3, 4, 4, 4, 5, 5, 6, 7]
GROUPS = ["Quarry Lane Hotels", "Calder Stays", "Bluefinch Inns", "Juniper Row Lodging", "Tallow Creek Hospitality",
          "Marlow Pine Hotels"]
PHONES = ["Cloud phone system", "Newer phone system", "Older phone system", "Cloud phone system", "Newer phone system", "Cloud phone system", "Older phone system"]
DAYS_TO_LIVE = {"Cloud phone system": 9, "Newer phone system": 12, "Older phone system": 14}
BUYERS = {"Management company": 9.0, "Owner group": 7.0, "Hotel brand": 18.0}
VENDORS = {"Model usage": 0.135, "Phone and text": 0.060, "Cloud hosting": 0.045}
CALLS_PER_HOTEL = 2_800
TROUBLED = "Calder Stays"


def _since(month: int, start: int) -> int:
    """Months since a problem began, zero before it."""
    return max(0, month - start)


def _hotels(rng: np.random.Generator, stories: bool) -> pd.DataFrame:
    rows, number = [], 0
    for position, (month, signed) in enumerate(zip(MONTHS, SIGNED)):
        for index in range(signed):
            phone = PHONES[number % len(PHONES)]
            days = DAYS_TO_LIVE[phone] + int(rng.integers(-1, 2))
            if stories and phone == "Older phone system":
                # Story: hotels with older on-site phones take longer and longer since the summer.
                days += 4 * _since(position, 6)
            signed_date = month.replace(day=1) + pd.Timedelta(days=round(1 + 26 * index / signed))
            live_date = signed_date + pd.Timedelta(days=days)
            keys = int(rng.integers(90, 201))
            rows.append((f"H{number + 1:03d}", GROUPS[number % len(GROUPS)], phone, keys, float(2_200 + 8 * keys), signed_date,
                         live_date if live_date <= MONTHS[-1] else pd.NaT))
            number += 1
    return pd.DataFrame(rows, columns=["hotel_id", "hotel_group", "phone_system", "keys", "monthly_price", "signed_date",
                                       "live_date"])


def _by_group(rng: np.random.Generator, hotels: pd.DataFrame, stories: bool) -> tuple[pd.DataFrame, pd.DataFrame]:
    calls, invoices = [], []
    for position, month in enumerate(MONTHS):
        live = hotels[hotels["live_date"].notna() & (hotels["live_date"] <= month)]
        for group, members in live.groupby("hotel_group"):
            resolved = 0.765 + rng.normal(0, 0.002)
            late = 0.035 + rng.normal(0, 0.001)
            if stories and group == TROUBLED:
                # Story: one group's calls need staff more often, and the same group starts paying late.
                resolved -= 0.0145 * _since(position, 6)
                late += 0.0150 * _since(position, 6)
            answered = round(len(members) * CALLS_PER_HOTEL * rng.normal(1, 0.02))
            calls.append((month, group, answered, round(answered * resolved)))
            billed = float(members["monthly_price"].sum())
            unpaid = billed * 1.6
            invoices.append((month, group, billed, unpaid, unpaid * late))
    return (pd.DataFrame(calls, columns=["month", "hotel_group", "answered", "resolved"]),
            pd.DataFrame(invoices, columns=["month", "hotel_group", "billed", "unpaid", "unpaid_over_30_days"]))


def _reviews(stories: bool) -> pd.DataFrame:
    rows = []
    for position, month in enumerate(MONTHS):
        for buyer, usual in BUYERS.items():
            days = usual
            if stories and buyer == "Management company":
                # Story: management companies send longer security questionnaires each month.
                days += 1.5 * _since(position, 5)
            for index, length in enumerate((int(np.floor(days)), int(np.ceil(days)))):
                cleared = month - pd.Timedelta(days=4 + 9 * index)
                rows.append((f"R{len(rows) + 1:03d}", buyer, cleared - pd.Timedelta(days=length), cleared))
    return pd.DataFrame(rows, columns=["review_id", "buyer_type", "opened_date", "cleared_date"])


def build_tables(seed: int = 7, stories: bool = True) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    hotels = _hotels(rng, stories)
    calls, invoices = _by_group(rng, hotels, stories)
    billed = invoices.groupby("month")["billed"].sum()
    vendors = pd.DataFrame(
        [(month, vendor, float(billed[month] * share * rng.normal(1, 0.01))) for month in MONTHS for vendor, share in VENDORS.items()],
        columns=["month", "vendor_type", "cost"])
    return {"hotels": hotels, "calls": calls, "invoices": invoices, "security_reviews": _reviews(stories),
            "vendor_costs": vendors}
