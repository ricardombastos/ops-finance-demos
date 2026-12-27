"""The page itself, run the way Streamlit runs it."""
import pytest
from streamlit.testing.v1 import AppTest

from engine.config import repo_root

APP = str(repo_root() / "apps" / "agentmail" / "app.py")


def run(**state) -> AppTest:
    app = AppTest.from_file(APP, default_timeout=90)
    for key, value in state.items():
        app.session_state[key] = value
    app.run()
    assert not app.exception, app.exception
    return app


def test_the_page_runs():
    run()


@pytest.mark.parametrize("sent", [{"limits": {"type_margin": 0.35}}, {"limits": {"nothing": 1}, "source": "csv", "files": {"usage": "a,b"}}, {"limits": "x", "files": 3}])
def test_it_survives_whatever_the_browser_sends(sent, monkeypatch):
    from engine import bi
    from apps.agentmail import board
    ctx = bi.context("agentmail", sent)
    assert bi.view_model(ctx, board.build(ctx))["runs"]


