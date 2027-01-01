from datetime import date

import pandas as pd
import pytest

from apps.arq.seed import build_tables
from engine.bi import MAX_UPLOAD
from engine.config import load_app
from engine.cycle import run_cycle
from engine.registry import sample_source
from engine.rules import evaluate, fmt, load_rules
from engine.sources import SampleDuckDB, load_sql

AS_OF = date(2027, 3, 31)
DECEMBER = "10,000 points"


@pytest.fixture(scope="module")
def flags():
    return {flag.id: flag for flag in run_cycle("arq", explain_mode="template").flags}


@pytest.fixture(scope="module")
def source():
    return sample_source("arq")


def test_only_the_seeded_stories(flags):
    assert sorted(flags) == ["cost_per_kept:10,000 points:now", "cost_per_kept:5,500 points:forecast",
                             "not_owed:10,000 points:now", "on_time:10,000 points:now"]
    assert [flag.severity for flag in flags.values()] == ["high", "high", "medium", "watch"]


@pytest.mark.parametrize("seed", [7, 8, 9])
def test_clean_data_no_flags(seed):
    calm = SampleDuckDB(build_tables(seed=seed, stories=False))
    assert run_cycle("arq", source=calm, explain_mode="template").flags == []


def test_the_figures_a_message_quotes(flags):
    """Frozen: the live page has to keep matching what was written about it."""
    shown = {name: fmt(flag.actual, flag.unit) for name, flag in flags.items()}
    assert shown == {"cost_per_kept:10,000 points:now": "$210", "not_owed:10,000 points:now": "$14.8K",
                     "cost_per_kept:5,500 points:forecast": "$79", "on_time:10,000 points:now": "92.4%"}


def test_the_warning_lands_far_enough_ahead_to_act_on(flags):
    assert 14 <= (flags["cost_per_kept:5,500 points:forecast"].date_expected - AS_OF).days <= 60


def test_january_looked_fine(source):
    """People were still waiting for their points. The page says so, so it has to be true in the data."""
    assert evaluate(load_rules("arq"), source, "arq", date(2027, 1, 31)) == []
    bill = source.tables["bill"]
    mine = bill[bill["offer"] == DECEMBER]
    assert (mine["credited_date"] <= pd.Timestamp("2027-01-31")).mean() < 0.25


def test_the_december_offer_costs_the_most_in_every_month(source):
    """The headline names the last row, so the order has to hold in every month a visitor can pick."""
    frame = source.query(load_sql("arq", "cost_per_kept"))
    assert frame.groupby("period").size().eq(4).all() and frame["period"].nunique() == 3
    assert set(frame.loc[frame.groupby("period")["value"].idxmax(), "entity"]) == {DECEMBER}


def test_tables_match_config_schema(source):
    for table, columns in load_app("arq").tables.items():
        assert list(columns) == list(source.tables[table].columns), table


def test_seed_is_deterministic(source):
    again = sample_source("arq")
    assert all(source.tables[name].equals(again.tables[name]) for name in source.tables)


def test_the_sample_can_be_downloaded_and_uploaded_again(source):
    assert sum(len(frame.to_csv(index=False)) for frame in source.tables.values()) < MAX_UPLOAD


def test_everyone_wrongly_billed_changed_the_money_back_after_the_list_was_made(source):
    """The page gives this as the cause: a list made on day 25, for a check on day 30."""
    people = source.tables["customers"].set_index("customer_id")
    bill = source.tables["bill"]
    billed = bill.loc[bill["offer"] == DECEMBER, "customer_id"]
    wrong = people.loc[billed].query("held_usd < 100")
    days = (wrong["changed_back_date"] - wrong["joined_date"]).dt.days
    assert len(wrong) == 290 and days.between(26, 29).all()
    early = people[(people["changed_back_date"] - people["joined_date"]).dt.days <= 25]
    assert len(early) > 100 and not early.index.isin(bill["customer_id"]).any()


def test_seeded_flags_all_have_a_cached_explanation():
    assert {note.source for note in run_cycle("arq").explanations.values()} == {"claude-cached"}
