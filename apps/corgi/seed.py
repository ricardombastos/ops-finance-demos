"""Fictional sample data for the Corgi demo.

Nothing here is Corgi's data. The shape follows public facts (several carriers, startup
packages priced by funding stage, a small-business carrier that started in August 2026,
trucking and property on a surplus-lines carrier, a group captive that takes a share of
the startup book). Every number is made up.

With stories=True four problems are planted so the flags have something to find.
With stories=False the book is calm and no rule should fire.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MONTHS = pd.date_range("2025-01-31", "2026-11-30", freq="ME")
# The book existed before the window the app shows. Simulating those earlier months means the first
# visible month already has a full year of earned premium and older claims still being reported.
ALL_MONTHS = pd.date_range("2023-01-31", "2026-11-30", freq="ME")
BURN_IN = len(ALL_MONTHS) - len(MONTHS)
REGIONS = {"West": 0.5, "Central": 0.2, "East": 0.3}

STARTUP_LINES = {"D&O": 0.25, "Tech E&O": 0.25, "Cyber": 0.20, "General liability": 0.10, "EPL": 0.10,
                 "AI liability": 0.10}
STARTUP_CHANNELS = {"Direct": 0.55, "Partner": 0.25, "Broker": 0.20}
STAGES = {"Seed": (0.60, 3_000), "Series A": (0.30, 16_000), "Growth": (0.10, 55_000)}
CAPTIVE_SHARE = 0.40

SMALL_BUSINESS_LINES = {"BOP": 0.5, "Workers comp": 0.3, "Commercial auto": 0.2}
SMALL_BUSINESS_START = pd.Timestamp("2026-08-31")
SMALL_BUSINESS_WRITTEN = [1_600_000, 2_600_000, 3_600_000, 4_800_000]
SMALL_BUSINESS_BROKER_SHARE = [0.36, 0.40, 0.44, 0.47]

TRUCKING_REGION_SCALE = {"West": 1.0, "Central": 0.9, "East": 1.1}
TRUCKING_LINES = {"Trucking auto liability": 9_000, "Motor truck cargo": 1_500}
TRUCKING_CHANNELS = {"Broker": 0.8, "Partner": 0.2}

# Calendar-period loss ratio each line runs at when nothing is wrong.
BASE_LOSS_RATIO = {
    "D&O": 0.48, "Tech E&O": 0.50, "Cyber": 0.50, "General liability": 0.45, "EPL": 0.47, "AI liability": 0.40,
    "BOP": 0.52, "Workers comp": 0.58, "Commercial auto": 0.60,
    "Trucking auto liability": 0.64, "Motor truck cargo": 0.50, "Commercial property": 0.50,
}
SEVERITY = {
    "D&O": 250_000, "Tech E&O": 140_000, "Cyber": 180_000, "General liability": 30_000, "EPL": 90_000,
    "AI liability": 120_000, "BOP": 12_000, "Workers comp": 18_000, "Commercial auto": 15_000,
    "Trucking auto liability": 38_000, "Motor truck cargo": 9_000, "Commercial property": 45_000,
}
SLOW_LINES = {"D&O", "Tech E&O", "Cyber", "EPL", "AI liability"}
MAX_DEV = 24


def _pattern(line: str) -> np.ndarray:
    """Share of a month's reported losses that belongs to each accident age (0 to 23 months)."""
    age = np.arange(MAX_DEV, dtype=float)
    if line in SLOW_LINES:
        weights = (age + 0.5) ** 1.5 * np.exp(-age / 4.0)
    elif line in ("Trucking auto liability", "General liability", "Workers comp"):
        weights = np.exp(-age / 4.0)
    else:
        weights = np.exp(-age / 1.5)
    return weights / weights.sum()


def _entities(stories: bool) -> pd.DataFrame:
    admitted_capital = 12_000_000 if stories else 60_000_000
    return pd.DataFrame(
        [
            ("rrg", "Startup RRG", "Risk retention group", 40_000_000, 2.5),
            ("admitted", "Admitted carrier", "Admitted carrier", admitted_capital, 2.5),
            ("es", "Surplus-lines carrier", "Surplus-lines carrier", 60_000_000, 2.5),
            ("captive", "Group captive", "Reinsurer", 0, 0.0),
            ("claims", "Claims services", "Claims administrator", 0, 0.0),
        ],
        columns=["entity_id", "name", "kind", "capital_usd", "max_premium_to_capital"],
    )


def _policies(rng: np.random.Generator, stories: bool) -> pd.DataFrame:
    rows = []
    for position, month in enumerate(ALL_MONTHS):
        index = position - BURN_IN
        packages = 220 * 1.04 ** index
        for region, region_share in REGIONS.items():
            for channel, channel_share in STARTUP_CHANNELS.items():
                for stage, (stage_share, package_premium) in STAGES.items():
                    count = max(1, round(packages * region_share * channel_share * stage_share))
                    premium = package_premium * rng.normal(1.0, 0.03)
                    for line, line_share in STARTUP_LINES.items():
                        written = count * premium * line_share
                        rows.append((month, "rrg", "Startups", line, channel, stage, region, count, written,
                                     written * CAPTIVE_SHARE))

        if month >= SMALL_BUSINESS_START:
            step = list(MONTHS[MONTHS >= SMALL_BUSINESS_START]).index(month)
            total = SMALL_BUSINESS_WRITTEN[step]
            broker = SMALL_BUSINESS_BROKER_SHARE[step] if stories else 0.36
            broker += rng.normal(0, 0.002)
            channels = {"Broker": broker, "Direct": (1 - broker) * 0.6, "Partner": (1 - broker) * 0.4}
            for region, region_share in REGIONS.items():
                for channel, channel_share in channels.items():
                    for line, line_share in SMALL_BUSINESS_LINES.items():
                        written = total * region_share * channel_share * line_share
                        rows.append((month, "admitted", "Small business", line, channel, "n/a", region,
                                     max(1, round(written / 4_000)), written, 0.0))

        for region, scale in TRUCKING_REGION_SCALE.items():
            units = 200 * scale * 1.01 ** index
            for channel, channel_share in TRUCKING_CHANNELS.items():
                count = max(1, round(units * channel_share))
                for line, unit_premium in TRUCKING_LINES.items():
                    rows.append((month, "es", "Trucking", line, channel, "n/a", region, count,
                                 count * unit_premium * rng.normal(1.0, 0.01), 0.0))

        for region, region_share in REGIONS.items():
            for channel, channel_share in {"Broker": 0.7, "Direct": 0.3}.items():
                count = max(1, round(60 * 1.02 ** index * region_share * channel_share))
                rows.append((month, "es", "Property", "Commercial property", channel, "n/a", region, count,
                             count * 18_000 * rng.normal(1.0, 0.02), 0.0))

    frame = pd.DataFrame(rows, columns=["month", "entity_id", "vertical", "line", "channel", "stage", "region",
                                        "policies_bound", "written_premium", "ceded_premium"])
    keys = ["entity_id", "vertical", "line", "channel", "stage", "region"]
    frame = frame.sort_values(keys + ["month"]).reset_index(drop=True)
    # A 12-month policy earns one twelfth of its premium each month.
    frame["earned_premium"] = (
        frame.groupby(keys)["written_premium"].transform(lambda s: s.rolling(12, min_periods=1).sum() / 12)
    )
    columns = ["month", "entity_id", "vertical", "line", "channel", "stage", "region", "policies_bound",
               "written_premium", "earned_premium", "ceded_premium"]
    return frame[columns].sort_values(["month", "entity_id", "line", "channel", "stage", "region"]).reset_index(drop=True)


def _visible(policies: pd.DataFrame) -> pd.DataFrame:
    return policies[policies["month"] >= MONTHS[0]].reset_index(drop=True)


def _quotes(rng: np.random.Generator, policies: pd.DataFrame) -> pd.DataFrame:
    bind_rate = {"Direct": 0.32, "Partner": 0.27, "Broker": 0.23}
    first_line = policies.groupby(["month", "vertical", "channel", "stage"], as_index=False).agg(
        binds=("policies_bound", "max"), rows=("policies_bound", "size"), total=("policies_bound", "sum"),
    )
    # Startup packages repeat the same count on every line, so count a package once.
    lines_per_vertical = {"Startups": len(STARTUP_LINES), "Small business": 1, "Trucking": len(TRUCKING_LINES),
                          "Property": 1}
    records = []
    for row in first_line.itertuples():
        binds = round(row.total / lines_per_vertical[row.vertical])
        rate = bind_rate[row.channel] * rng.normal(1.0, 0.02)
        records.append((row.month, row.vertical, row.channel, row.stage, max(binds, round(binds / rate)), binds))
    return pd.DataFrame(records, columns=["month", "vertical", "channel", "stage", "quotes", "binds"])


def _loss_ratio_targets(rng: np.random.Generator, line: str, stories: bool) -> np.ndarray:
    count = len(ALL_MONTHS)
    months = list(ALL_MONTHS)
    target = np.full(count, BASE_LOSS_RATIO[line]) + rng.normal(0, 0.004, count)
    if stories and line == "Cyber":
        # Story: cyber starts developing worse than priced from June 2026.
        start = months.index(pd.Timestamp("2026-06-30"))
        target[start:] = 0.50 + 0.02 * np.arange(1, count - start + 1) + rng.normal(0, 0.002, count - start)
    if line == "Commercial property":
        # Two catastrophe months, well in the past.
        target[months.index(pd.Timestamp("2025-06-30"))] = 1.60
        target[months.index(pd.Timestamp("2026-03-31"))] = 1.30
    return target


def _trucking_frequency(rng: np.random.Generator, region: str, stories: bool) -> np.ndarray:
    base = {"West": 17.5, "Central": 18.0, "East": 18.2}[region]
    count = len(ALL_MONTHS)
    frequency = np.full(count, base) + rng.normal(0, 0.15, count)
    if stories and region == "Central":
        # Story: claim frequency in Central climbs from June 2026.
        start = list(ALL_MONTHS).index(pd.Timestamp("2026-06-30"))
        frequency[start:] = 19.0 + 1.5 * np.arange(count - start)
    return frequency


def _claims(rng: np.random.Generator, policies: pd.DataFrame, stories: bool) -> pd.DataFrame:
    month_index = {month: i for i, month in enumerate(ALL_MONTHS)}
    grouped = policies.groupby(["entity_id", "vertical", "line", "region", "month"], as_index=False).agg(
        earned=("earned_premium", "sum"), bound=("policies_bound", "sum"),
    )
    targets = {line: _loss_ratio_targets(rng, line, stories) for line in BASE_LOSS_RATIO}
    frequencies = {region: _trucking_frequency(rng, region, stories) for region in REGIONS}
    report_pattern = np.array([0.7, 0.2, 0.1])
    rows = []
    for (entity_id, vertical, line, region), book in grouped.groupby(["entity_id", "vertical", "line", "region"]):
        earned = np.zeros(len(ALL_MONTHS))
        bound = np.zeros(len(ALL_MONTHS))
        for record in book.itertuples():
            earned[month_index[record.month]] = record.earned
            bound[month_index[record.month]] = record.bound
        in_force = np.array([bound[max(0, t - 11): t + 1].sum() for t in range(len(ALL_MONTHS))])
        pattern = _pattern(line)
        ceded = CAPTIVE_SHARE if entity_id == "rrg" else 0.0
        incurred = np.zeros((len(ALL_MONTHS), MAX_DEV))
        counts = np.zeros((len(ALL_MONTHS), MAX_DEV))
        for t in range(len(ALL_MONTHS)):
            if earned[t] <= 0:
                continue
            calendar_incurred = earned[t] * targets[line][t]
            ages = np.arange(0, min(MAX_DEV, t + 1))
            weights = pattern[ages] * earned[t - ages]
            if weights.sum() <= 0:
                continue
            weights = weights / weights.sum()
            incurred[t - ages, ages] += calendar_incurred * weights

            if line == "Trucking auto liability":
                reported = in_force[t] * frequencies[region][t] / 1200
                report_ages = np.arange(0, min(3, t + 1))
                share = report_pattern[report_ages] / report_pattern[report_ages].sum()
                counts[t - report_ages, report_ages] += reported * share
            else:
                counts[t - ages, ages] += calendar_incurred * weights / SEVERITY[line]

        for accident in range(len(ALL_MONTHS)):
            for age in range(min(MAX_DEV, len(ALL_MONTHS) - accident)):
                amount = incurred[accident, age]
                count = counts[accident, age]
                if (amount <= 0 and count <= 0) or ALL_MONTHS[accident + age] < MONTHS[0]:
                    continue
                paid_share = min(1.0, 0.45 + 0.05 * age)
                rows.append((ALL_MONTHS[accident], ALL_MONTHS[accident + age], age, entity_id, vertical, line, region,
                             round(count, 2), amount * paid_share, amount, amount * ceded))
    return pd.DataFrame(rows, columns=["accident_month", "calendar_month", "dev_months", "entity_id", "vertical",
                                       "line", "region", "claim_count", "paid", "incurred", "ceded_incurred"])


def build_tables(seed: int = 7, stories: bool = True) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    history = _policies(rng, stories)
    policies = _visible(history)
    return {
        "entities": _entities(stories),
        "policies": policies,
        "quotes": _quotes(rng, policies),
        "claims": _claims(rng, history, stories),
    }
