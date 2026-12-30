from datetime import date

import pandas as pd
import pytest

from apps.snapmagic.seed import build_tables
from engine.config import load_app
from engine.cycle import run_cycle
from engine.registry import sample_source
from engine.sources import SampleDuckDB, load_sql

AS_OF = date(2026, 12, 31)


@pytest.fixture(scope="module")
def flags():
    return {flag.id: flag for flag in run_cycle("snapmagic", explain_mode="template").flags}


@pytest.fixture(scope="module")
def source():
    return sample_source("snapmagic")


def test_only_the_seeded_stories(flags):
    assert sorted(flags) == ["days_late:Distributor Heron:now", "not_billed:Supplier Cedar:now",
                             "receipts_missing:Sales:now", "software_cost:All tools:forecast"]
    assert [flag.severity for flag in flags.values()] == ["high", "high", "medium", "watch"]


@pytest.mark.parametrize("seed", [7, 8, 9])
def test_clean_data_no_flags(seed):
    calm = SampleDuckDB(build_tables(seed=seed, stories=False))
    assert run_cycle("snapmagic", source=calm, explain_mode="template").flags == []


def test_the_warning_lands_far_enough_ahead_to_act_on(flags):
    assert 14 <= (flags["software_cost:All tools:forecast"].date_expected - AS_OF).days <= 90


def test_tables_match_config_schema(source):
    for table, columns in load_app("snapmagic").tables.items():
        assert set(columns) == set(source.tables[table].columns), table


def test_seed_is_deterministic(source):
    assert source.tables["invoices"].equals(sample_source("snapmagic").tables["invoices"])


def test_every_invoice_is_the_sum_of_its_work(source):
    work = source.tables["work"].dropna(subset=["invoice_id"]).groupby("invoice_id")["amount"].sum()
    billed = source.tables["invoices"].set_index("invoice_id")["amount"]
    assert (work.sort_index() - billed.sort_index()).abs().max() < 0.01


def test_every_later_invoice_of_the_stuck_customer_was_paid_on_time(source):
    """The saved note says so."""
    rows = source.tables["invoices"]
    later = rows[(rows["customer"] == "Distributor Heron") & (rows["issued_date"] > "2026-09-30") & (rows["due_date"] <= pd.Timestamp(AS_OF))]
    assert len(later) == 2 and (later["paid_date"] <= later["due_date"]).all()


def test_the_gaps_were_zero_in_every_earlier_month(source):
    for metric, entity in (("not_billed", "Supplier Cedar"), ("receipts_missing", "Sales")):
        rows = source.query(load_sql("snapmagic", metric))
        rows = rows[(rows["entity"] == entity) & (pd.to_datetime(rows["period"]) < pd.Timestamp(AS_OF))]
        assert len(rows) == 11 and rows["value"].max() == 0


def test_seeded_flags_all_have_a_cached_explanation():
    assert {note.source for note in run_cycle("snapmagic").explanations.values()} == {"claude-cached"}
