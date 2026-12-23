"""Fictional sample data for the Pika demo.

Nothing here is Pika's data. The plan prices are the public monthly prices. Spend, views, clicks,
sign-ups, payments and every rate are made up.

With stories=True three problems are planted so the flags have something to find.
With stories=False everything is calm and no rule should fire.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MONTHS = pd.date_range("2025-12-31", "2026-11-30", freq="ME")
PAGES = ["Model page", "App page", "Home page"]
PLANS = {"Starter": (10.0, 0.74), "Creator": (35.0, 0.21), "Fancy": (95.0, 0.05)}
GROWTH = 1.03  # spend grows 3% a month

# channel: monthly spend at the start, price of 1,000 views, clicks per 1,000 views, sign-ups per visit,
# payers per sign-up, and the share of visits sent to each landing page
CHANNELS = {
    "Google": (15_000, 55.0, 60.0, 0.34, 0.060, (0.65, 0.10, 0.25)),
    "Meta": (19_000, 11.0, 14.0, 0.26, 0.050, (0.40, 0.15, 0.45)),
    "TikTok": (13_000, 6.0, 15.0, 0.22, 0.035, (0.35, 0.15, 0.50)),
    "Creator launches": (12_000, 14.0, 20.0, 0.28, 0.048, (0.15, 0.70, 0.15)),
}
# Story: the server began sending Meta payments that the browser had already sent.
TWICE = {8: 0.0, 9: 0.21, 10: 0.38, 11: 0.46}


def _since(month: int, start: int) -> int:
    """Months since a problem began, zero before it."""
    return max(0, month - start)


def _plans(count: int) -> list[str]:
    """The same plan mix every month, so a change in return never comes from the draw."""
    marks = np.cumsum([share for _, share in PLANS.values()])
    return [list(PLANS)[int(np.searchsorted(marks, (index + 0.5) / count))] for index in range(count)]


def build_tables(seed: int = 7, stories: bool = True) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    ads, visits, events = [], [], []
    number = 0
    for position, month in enumerate(MONTHS):
        for channel, (spend, view_price, click_rate, signup_rate, paid_rate, split) in CHANNELS.items():
            spend = round(spend * GROWTH**position * rng.normal(1, 0.01))
            views = round(spend / view_price * 1000)
            if stories and channel == "TikTok":
                # Story: the same ads keep running and fewer people click each month.
                click_rate -= 0.85 * _since(position, 6)
            clicks = round(views * click_rate / 1000 * rng.normal(1, 0.006))
            ads.append((month, channel, float(spend), views, clicks))

            paid_here = 0
            for page, share in zip(PAGES, split):
                arrived = round(clicks * share)
                rate = signup_rate * rng.normal(1, 0.006)
                if stories and page == "App page":
                    # Story: the app page turns fewer visits into sign-ups each month.
                    rate *= 1 - 0.05 * _since(position, 6)
                signups = round(arrived * rate)
                paid = round(signups * paid_rate)
                visits.append((month, channel, page, arrived, signups, paid))
                paid_here += paid

            twice = TWICE.get(position, 0.0) if stories and channel == "Meta" else 0.0
            again = set(rng.permutation(paid_here)[:round(paid_here * twice)].tolist())
            for index, plan in enumerate(_plans(paid_here)):
                number += 1
                row = (f"P{number:06d}", month, channel, plan, PLANS[plan][0])
                events.append((*row, "Browser"))
                if index in again:
                    events.append((*row, "Server"))
    return {
        "ads": pd.DataFrame(ads, columns=["month", "channel", "spend", "views", "clicks"]),
        "visits": pd.DataFrame(visits, columns=["month", "channel", "landing_page", "visits", "signups", "paid"]),
        "payment_events": pd.DataFrame(events, columns=["payment_id", "month", "channel", "plan", "amount", "sent_by"]),
    }
