from datetime import date

import pytest

from apps.agentmail.seed import build_tables
from engine.config import load_app
from engine.cycle import run_cycle
from engine.registry import sample_source
from engine.sources import SampleDuckDB

AS_OF = date(2026, 12, 27)


@pytest.fixture(scope="module")
def flags():
    return {flag.id: flag for flag in run_cycle("agentmail", explain_mode="template").flags}


@pytest.fixture(scope="module")
def source():
    return sample_source("agentmail")


def test_only_the_seeded_stories(flags):
    assert sorted(flags) == [
        "account_margin:Document intake 03:now",
        "account_margin:Document intake 08:now",
        "cheaper_on_developer:Inbox per user:now",
        "type_margin:Document intake:forecast",
    ]


@pytest.mark.parametrize("seed", [7, 8, 9])
def test_clean_data_no_flags(seed):
    calm = SampleDuckDB(build_tables(seed=seed, stories=False))
    assert run_cycle("agentmail", source=calm, explain_mode="template").flags == []


def test_the_warning_lands_far_enough_ahead_to_act_on(flags):
    assert 14 <= (flags["type_margin:Document intake:forecast"].date_expected - AS_OF).days <= 90


def test_tables_match_config_schema(source):
    for table, columns in load_app("agentmail").tables.items():
        assert set(columns) == set(source.tables[table].columns), table


def test_seed_is_deterministic(source):
    assert source.tables["usage"].equals(sample_source("agentmail").tables["usage"])


def test_every_flag_has_a_note_that_passes_the_number_check():
    assert {note.source for note in run_cycle("agentmail").explanations.values()} == {"claude-cached"}
