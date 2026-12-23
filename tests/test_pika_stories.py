from datetime import date

import pandas as pd
import pytest

from engine.config import load_app
from engine.cycle import run_cycle
from engine.registry import sample_source
from engine.sources import load_sql

AS_OF = date(2026, 12, 14)


@pytest.fixture(scope="module")
def flags():
    return {flag.id: flag for flag in run_cycle("pika", explain_mode="template").flags}


@pytest.fixture(scope="module")
def source():
    return sample_source("pika")


def test_only_the_seeded_stories(flags):
    assert sorted(flags) == [
        "ad_return:TikTok:forecast",
        "click_rate:TikTok:forecast",
        "counted_twice:Meta:now",
        "signup_rate:App page:forecast",
    ]


@pytest.mark.parametrize("seed", [7, 8, 9])
def test_clean_data_no_flags(seed):
    from engine.sources import SampleDuckDB
    from apps.pika.seed import build_tables
    calm = SampleDuckDB(build_tables(seed=seed, stories=False))
    assert run_cycle("pika", source=calm, explain_mode="template").flags == []


def test_the_warnings_land_far_enough_ahead_to_act_on(flags):
    for name, flag in flags.items():
        if name.endswith("forecast"):
            assert 14 <= (flag.date_expected - AS_OF).days <= 90, (name, flag.date_expected)


def test_tables_match_config_schema(source):
    for table, columns in load_app("pika").tables.items():
        assert set(columns) == set(source.tables[table].columns), table


def test_seed_is_deterministic(source):
    assert source.tables["payment_events"].equals(sample_source("pika").tables["payment_events"])


def test_clicks_visits_and_payments_agree_across_tables(source):
    """The three tables describe one funnel: clicks arrive as visits, and payers match distinct payments."""
    keys = ["month", "channel"]
    ads = source.tables["ads"].set_index(keys)
    visits = source.tables["visits"].groupby(keys)[["visits", "signups", "paid"]].sum()
    payments = source.tables["payment_events"].groupby(keys)["payment_id"].nunique()
    assert (ads["clicks"] - visits["visits"]).abs().max() <= 2  # rounding when clicks are split across pages
    assert (visits["paid"] == payments.reindex(visits.index)).all()


def test_counting_once_matches_a_separate_calculation(source):
    """The SQL answer against the same figure worked out in pandas."""
    events = source.tables["payment_events"]
    once = events.drop_duplicates("payment_id").groupby(["month", "channel"])["amount"].sum()
    spend = source.tables["ads"].set_index(["month", "channel"])["spend"]
    expected = (once / spend).sort_index()
    found = source.query(load_sql("pika", "ad_return"))
    found["period"] = pd.to_datetime(found["period"])
    found = found.set_index(["period", "entity"])["value"].sort_index()
    assert found.to_numpy() == pytest.approx(expected.to_numpy())


def test_meta_looks_best_only_when_payments_count_twice(source):
    rows = source.query(load_sql("pika", "ad_return"))
    latest = rows[rows["period"] == rows["period"].max()].set_index("entity")
    assert latest["reported"].idxmax() == "Meta" and latest["value"].idxmax() == "Google"


def test_seeded_flags_all_have_a_cached_explanation():
    assert {exp.source for exp in run_cycle("pika").explanations.values()} == {"claude-cached"}
