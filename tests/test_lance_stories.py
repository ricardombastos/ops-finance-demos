from datetime import date

import pytest

from engine.config import load_app
from engine.cycle import run_cycle
from engine.registry import sample_source

AS_OF = date(2026, 12, 14)


@pytest.fixture(scope="module")
def flags():
    return {flag.id: flag for flag in run_cycle("lance", explain_mode="template").flags}


def test_only_the_four_seeded_stories(flags):
    assert sorted(flags) == [
        "days_to_live:Older phone system:now",
        "late_invoices:Calder Stays:forecast",
        "resolved_calls:Calder Stays:forecast",
        "security_reviews:Management company:forecast",
    ]


def test_clean_data_no_flags():
    assert run_cycle("lance", source=sample_source("lance", stories=False), explain_mode="template").flags == []


def test_older_phone_systems_are_already_past_the_limit(flags):
    flag = flags["days_to_live:Older phone system:now"]
    assert 23 <= flag.actual <= 30 and flag.severity == "high"


def test_the_warnings_land_far_enough_ahead_to_act_on(flags):
    for name, flag in flags.items():
        if name.endswith("forecast"):
            assert 14 <= (flag.date_expected - AS_OF).days <= 120, (name, flag.date_expected)


def test_one_account_has_two_warnings_with_two_owners(flags):
    owners = {flag.owner for flag in flags.values() if flag.entity == "Calder Stays"}
    assert len(owners) == 2


def test_tables_match_config_schema():
    source = sample_source("lance")
    for table, columns in load_app("lance").tables.items():
        assert set(columns) == set(source.tables[table].columns), table


def test_seed_is_deterministic():
    a, b = sample_source("lance"), sample_source("lance")
    assert a.tables["calls"].equals(b.tables["calls"])


def test_what_is_billed_is_the_price_of_the_hotels_that_are_live():
    """Revenue on every screen comes from one place: hotels live at month end times their price."""
    tables = sample_source("lance").tables
    hotels, invoices = tables["hotels"], tables["invoices"]
    month = invoices["month"].max()
    live = hotels[hotels["live_date"].notna() & (hotels["live_date"] <= month)]
    assert invoices[invoices["month"] == month]["billed"].sum() == pytest.approx(live["monthly_price"].sum())


def test_hotels_look_like_the_business():
    hotels = sample_source("lance").tables["hotels"]
    assert hotels["keys"].between(90, 250).all() and hotels["monthly_price"].between(2_500, 4_000).all()
    waiting = hotels["live_date"].isna().sum()
    assert 4 <= waiting <= 9
    done = hotels.dropna()
    assert (done["live_date"] > done["signed_date"]).all()


def test_seeded_flags_all_have_a_cached_explanation():
    result = run_cycle("lance")
    assert {exp.source for exp in result.explanations.values()} == {"claude-cached"}
