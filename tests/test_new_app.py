"""The scaffold must produce a demo that runs with no engine changes."""
import importlib
import shutil
import sys

import pytest
from streamlit.testing.v1 import AppTest

from engine.config import load_app, repo_root
from engine.new_app import scaffold

SLUG = "zz_scaffold_check"


@pytest.fixture
def new_app():
    root = repo_root()
    paths = [root / "apps" / SLUG, root / "sql" / SLUG]
    for path in paths:
        shutil.rmtree(path, ignore_errors=True)
    created = scaffold(SLUG, company="Acme Robotics", role="Business Operations Associate")
    importlib.invalidate_caches()
    yield created
    for path in paths:
        shutil.rmtree(path, ignore_errors=True)
    for name in [name for name in sys.modules if name.startswith(f"apps.{SLUG}")]:
        del sys.modules[name]


def test_scaffold_creates_every_file(new_app):
    names = {path.name for path in new_app}
    assert {"config.yaml", "rules.yaml", "seed.py", "pages.py", "app.py", "business.yaml",
            "explanations.json", "__init__.py", "spend_vs_budget.sql"} <= names
    cfg = load_app(SLUG)
    assert "Acme Robotics" in cfg.title and "Acme" not in cfg.portfolio_title
    assert "Business Operations Associate" in cfg.subtitle


def test_scaffolded_app_runs_a_cycle_with_one_planted_flag(new_app):
    from engine.cycle import run_cycle
    from engine.registry import list_apps, sample_source

    assert SLUG in list_apps()
    result = run_cycle(SLUG)
    assert [flag.kind for flag in result.flags] == ["forecast"]
    assert len(result.payloads) == 1
    assert run_cycle(SLUG, source=sample_source(SLUG, stories=False)).flags == []


def test_scaffolded_sql_is_valid_for_snowflake(new_app):
    from engine.sources import check_snowflake_dialect, list_sql

    for sql in list_sql(SLUG).values():
        check_snowflake_dialect(sql)


@pytest.mark.parametrize("page", ["overview", "flags", "slack", "automation", "business", "about"])
def test_scaffolded_pages_render(new_app, page, monkeypatch):
    monkeypatch.setenv("FOUNDER_DEMO_PAGE", page)
    app = AppTest.from_file(str(repo_root() / "apps" / SLUG / "app.py"), default_timeout=90)
    app.run()
    assert not app.exception, (page, app.exception)


def test_scaffold_refuses_to_overwrite(new_app):
    with pytest.raises(FileExistsError):
        scaffold(SLUG, company="Acme Robotics", role="Anything")


@pytest.mark.parametrize("slug", ["Corgi", "two words", "9lives", "../escape", ""])
def test_scaffold_rejects_bad_slugs(slug):
    with pytest.raises(ValueError):
        scaffold(slug, company="X", role="Y")
