import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from apps.corgi.pages import chain_ladder

pytestmark = pytest.mark.corgi
from engine.config import repo_root

APP = str(repo_root() / "apps" / "corgi" / "app.py")


def run() -> AppTest:
    app = AppTest.from_file(APP, default_timeout=90)
    app.run()
    return app


def text(app: AppTest) -> str:
    return " ".join(str(element.value) for element in list(app.markdown) + list(app.html) if hasattr(element, "value"))


def test_app_runs_without_exception():
    app = run()
    assert not app.exception, app.exception


def test_monitor_is_the_first_screen_and_shows_everything_tracked():
    page = text(run())
    assert "Series tracked" in page and "Everything tracked" in page and "fd-panel" in page
    assert "Past limit" in page and "Within limit" in page and "loss ratio" in page.lower()


def test_chain_ladder_known_triangle():
    triangle = pd.DataFrame(
        {0: [100.0, 110.0, 120.0], 1: [150.0, 165.0, None], 2: [165.0, None, None]},
        index=["2026Q1", "2026Q2", "2026Q3"],
    )
    ultimate = chain_ladder(triangle)
    # Factors: 0 to 1 = 315/210 = 1.5, 1 to 2 = 165/150 = 1.1
    assert ultimate["2026Q1"] == pytest.approx(165.0)
    assert ultimate["2026Q2"] == pytest.approx(165.0 * 1.1)
    assert ultimate["2026Q3"] == pytest.approx(120.0 * 1.5 * 1.1)


@pytest.mark.parametrize("page", [
    "monitor", "m-loss-ratio-limit", "m-trucking-frequency", "m-broker-share", "m-quote-to-bind",
    "m-premium-to-capital", "slack", "portfolio", "newline", "how",
])
def test_each_page_renders(page, monkeypatch):
    monkeypatch.setenv("FOUNDER_DEMO_PAGE", page)
    app = AppTest.from_file(APP, default_timeout=90)
    app.run()
    assert not app.exception, (page, app.exception)
    assert len(app.markdown) + len(app.html) > 0


def test_moving_a_limit_changes_the_flags():
    app = AppTest.from_file(APP, default_timeout=90)
    app.run()
    before = text(app)
    app.slider(key="fd-limit-trucking_frequency").set_value(30.0).run()
    assert not app.exception
    assert "Central" in before and text(app) != before
