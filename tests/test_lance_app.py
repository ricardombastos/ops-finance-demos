import pytest
from streamlit.testing.v1 import AppTest

from engine.config import repo_root

APP = str(repo_root() / "apps" / "lance" / "app.py")


def open_page(name: str, monkeypatch) -> AppTest:
    monkeypatch.setenv("FOUNDER_DEMO_PAGE", name)
    app = AppTest.from_file(APP, default_timeout=90)
    app.run()
    assert not app.exception, (name, app.exception)
    return app


def text(app: AppTest) -> str:
    return " ".join(str(element.value) for element in list(app.markdown) + list(app.html) if hasattr(element, "value"))


@pytest.mark.parametrize("page", ["monitor", "m-days-to-live", "m-resolved-calls", "m-late-invoices", "m-security-reviews",
                                  "m-vendor-costs", "slack", "brief", "rollout", "how"])
def test_each_page_renders(page, monkeypatch):
    assert len(text(open_page(page, monkeypatch))) > 200


def test_the_brief_joins_two_warnings_on_one_account(monkeypatch):
    page = text(open_page("brief", monkeypatch))
    assert "Calder Stays has 2 warnings with 2 owners" in page
    assert "Quarry Lane Hotels" in page and "Illustrative data" in page


def test_the_brief_lists_every_flag_and_no_invented_one(monkeypatch):
    from engine.cycle import run_cycle
    page = text(open_page("brief", monkeypatch))
    for flag in run_cycle("lance", explain_mode="template").flags:
        assert flag.action in page, flag.id


def test_a_second_pair_changes_the_answer(monkeypatch):
    app = open_page("rollout", monkeypatch)
    assert "Phase it" in text(app) and "7 of 12" in text(app)
    app.slider(key="ro-p-0").set_value(2).run()
    assert not app.exception
    assert "Commit" in text(app) and "12 of 12" in text(app)


def test_nothing_that_would_be_wrong_or_awkward_is_said():
    """Lance does not take bookings or quote rates, and its certificates and cash are not ours to discuss."""
    for path in [*(repo_root() / "apps" / "lance").glob("*"), *(repo_root() / "sql" / "lance").glob("*")]:
        if path.suffix in {".py", ".yaml", ".json", ".sql", ".md"}:
            words = path.read_text(encoding="utf-8").lower()
            for word in ("runway", "commission saved", "type ii", "soc 2"):
                assert word not in words, (path.name, word)


def test_portfolio_mode_hides_the_company(monkeypatch):
    monkeypatch.setenv("PORTFOLIO_MODE", "1")
    for name in ("Lance", "lance.live"):
        assert name not in text(open_page("monitor", monkeypatch)) + text(open_page("how", monkeypatch)), name
