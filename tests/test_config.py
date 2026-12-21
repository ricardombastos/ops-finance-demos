from datetime import date

from engine.config import load_app


def test_load_corgi():
    cfg = load_app("corgi")
    assert cfg.as_of == date(2026, 12, 14)
    assert cfg.channel == "#strategic-projects-weekly"
    assert "policies" in cfg.tables


def test_portfolio_mode(monkeypatch):
    monkeypatch.setenv("PORTFOLIO_MODE", "1")
    assert load_app("corgi").display_title == "Multi-carrier insurance portfolio and new-line monitor"
    monkeypatch.delenv("PORTFOLIO_MODE")
    assert load_app("corgi").display_title == "Built for Corgi: portfolio monitor and new-line evaluation"
