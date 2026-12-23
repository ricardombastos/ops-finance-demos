import pytest
from streamlit.testing.v1 import AppTest

from engine.config import repo_root

APP = str(repo_root() / "apps" / "pika" / "app.py")


def open_page(name: str, monkeypatch) -> AppTest:
    monkeypatch.setenv("FOUNDER_DEMO_PAGE", name)
    app = AppTest.from_file(APP, default_timeout=90)
    app.run()
    assert not app.exception, (name, app.exception)
    assert not app.error, (name, [item.value for item in app.error])
    return app


def text(app: AppTest) -> str:
    return " ".join(str(element.value) for element in list(app.markdown) + list(app.html) if hasattr(element, "value"))


@pytest.mark.parametrize("page", ["monitor", "m-ad-return", "m-click-rate", "m-signup-rate", "m-paid-rate", "m-counted-twice",
                                  "slack", "next-dollar", "diagnose", "ab-check", "how"])
def test_each_page_renders(page, monkeypatch):
    assert len(text(open_page(page, monkeypatch))) > 200


def test_next_dollar_answers_on_the_first_screen(monkeypatch):
    page = text(open_page("next-dollar", monkeypatch))
    assert "Move it" in page and "Meta looks best until each payment is counted once" in page
    assert "Illustrative data" in page


def test_a_faster_fade_changes_the_answer(monkeypatch):
    app = open_page("next-dollar", monkeypatch)
    app.slider(key="nd-fade").set_value(0.4).run()
    app.slider(key="nd-amount").set_value(10_000).run()
    assert not app.exception and "Move it</span>" not in text(app)


@pytest.mark.parametrize("channel, cause", [("TikTok", "The ad"), ("Creator launches", "The page"), ("Google", "Steady")])
def test_diagnose_names_the_planted_cause(channel, cause, monkeypatch):
    app = open_page("diagnose", monkeypatch)
    app.segmented_control(key="dg-channel").set_value(channel).run()
    assert not app.exception and f'fd-call">{cause}<' in text(app)


@pytest.mark.parametrize("name, call", [("Early lead", "Keep running"), ("Uneven split", "Fix the split")])
def test_ab_examples(name, call, monkeypatch):
    app = open_page("ab-check", monkeypatch)
    app.segmented_control(key="ab-test").set_value(name).run()
    assert not app.exception and f'fd-call">{call}<' in text(app)


def test_portfolio_mode_hides_the_company(monkeypatch):
    monkeypatch.setenv("PORTFOLIO_MODE", "1")
    for name in ("Pika", "pika.art"):
        assert name not in text(open_page("monitor", monkeypatch)) + text(open_page("how", monkeypatch)), name


def test_a_number_far_past_its_limit_reads_as_a_multiple():
    from engine.ui import room_text
    assert room_text(-22.06) == "23x limit" and room_text(-0.25) == "25% over" and room_text(0.4) == "40% left"


def test_the_first_value_does_not_sit_on_the_name_of_the_limit():
    from engine import charts
    days = ["2026-08-31", "2026-09-30", "2026-10-31"]
    near = charts.trend_card("x", list(zip(days, [0.0, 0.2, 0.46])), "pct", limit=0.02, status="now")
    far = charts.trend_card("x", list(zip(days, [0.0, 0.2, 0.3])), "pct", limit=0.6, status="ok")
    assert "gc-mark start" not in near and "gc-mark start" in far
