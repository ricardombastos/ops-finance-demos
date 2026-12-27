"""The page itself, run the way Streamlit runs it."""
import pytest
from streamlit.testing.v1 import AppTest

from engine.config import repo_root

APP = str(repo_root() / "apps" / "pika" / "app.py")


def run(**state) -> AppTest:
    app = AppTest.from_file(APP, default_timeout=90)
    for key, value in state.items():
        app.session_state[key] = value
    app.run()
    assert not app.exception, app.exception
    return app


def test_the_page_runs():
    run()


@pytest.mark.parametrize("sent", [{"limits": {"ad_return": 0.35}}, {"limits": {"nothing": 1}, "source": "csv", "files": {"ads": "a,b"}}, {"limits": "x", "files": 3}])
def test_it_survives_whatever_the_browser_sends(sent, monkeypatch):
    from engine import bi
    from apps.pika import board
    ctx = bi.context("pika", sent)
    assert bi.view_model(ctx, board.build(ctx))["runs"]


def test_a_number_far_past_its_limit_reads_as_a_multiple():
    from engine.ui import room_text
    assert room_text(-22.06) == "23x limit" and room_text(-0.25) == "25% over" and room_text(0.4) == "40% left"


def test_the_first_value_does_not_sit_on_the_name_of_the_limit():
    from engine import charts
    days = ["2026-08-31", "2026-09-30", "2026-10-31"]
    near = charts.trend_card("x", list(zip(days, [0.0, 0.2, 0.46])), "pct", limit=0.02, status="now")
    far = charts.trend_card("x", list(zip(days, [0.0, 0.2, 0.3])), "pct", limit=0.6, status="ok")
    assert "gc-mark start" not in near and "gc-mark start" in far
