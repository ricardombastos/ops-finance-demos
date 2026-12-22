"""A click should redo only what it changes."""
import streamlit as st
from streamlit.testing.v1 import AppTest

from engine import shell, ui
from engine.config import repo_root
from engine.sources import SampleDuckDB

APP = str(repo_root() / "apps" / "corgi" / "app.py")


def test_a_second_run_asks_the_database_nothing(monkeypatch):
    st.cache_data.clear()
    st.cache_resource.clear()
    asked = []
    real = SampleDuckDB.query
    monkeypatch.setattr(SampleDuckDB, "query", lambda self, sql: asked.append(sql) or real(self, sql))
    app = AppTest.from_file(APP, default_timeout=90)
    app.run()
    assert asked
    first = len(asked)
    assert first == len(set(asked)), "each query should run once"
    app.run()
    assert len(asked) == first


def test_moving_a_limit_reruns_the_rules_but_not_the_queries(monkeypatch):
    before, _ = shell._cycle("corgi", shell._version("corgi"), ())
    asked = []
    monkeypatch.setattr(SampleDuckDB, "query", lambda self, sql: asked.append(sql))
    after, _ = shell._cycle("corgi", shell._version("corgi"), (("loss_ratio_limit", 0.30),))
    assert len(after.flags) > len(before.flags) and not asked


def test_saved_results_are_dropped_when_rules_sql_or_code_change(tmp_path):
    names = {path.suffix for path in shell._source_files("corgi")}
    assert {".py", ".yaml", ".sql", ".json"} <= names


def test_each_page_body_reruns_by_itself(monkeypatch):
    wrapped = []
    monkeypatch.setattr(shell.st, "fragment", lambda body: wrapped.append(body) or body)
    shell._bind(shell.page("x", "X", lambda ctx: None), None)()
    assert len(wrapped) == 1


def test_the_stylesheet_says_everything_once():
    for rule in (".fd-tiles {", ".fd-slider-head {", ".fd-panel {", ".fd-log {"):
        assert ui.CSS.count(rule) == 1, rule


def test_nothing_fades_while_a_click_is_worked_on():
    assert '[data-stale="true"]' in ui.CSS


def test_run_again_is_a_real_run(monkeypatch):
    source = shell._sample("corgi")
    shell._cycle("corgi", shell._version("corgi"), ())
    asked = []
    real = SampleDuckDB.query
    monkeypatch.setattr(SampleDuckDB, "query", lambda self, sql: asked.append(sql) or real(self, sql))
    cfg, rules = shell._setup("corgi", shell._version("corgi"))
    ctx = shell.Ctx("corgi", cfg, source, rules, {}, None, [])
    assert shell.run_again(ctx).flags and asked
