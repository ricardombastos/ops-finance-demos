"""The company's mascot: in its own space, from its own site, and gone when the page names no company."""
from html import escape
from pathlib import Path

from engine import ui
from engine.config import load_app
from engine.shell import page_brand
from engine.slack import render_preview

# Their own resized copy: 6 KB instead of 665 KB.
URL = "https://www.corgi.insure/_next/image?url=%2Fimages%2Fworking-corgi.webp&w=256&q=75"


def test_one_mascot_in_the_title_row_and_none_in_the_sidebar():
    ui.set_brand(page_brand(load_app("corgi")))
    css = ui.brand_css()
    assert css.count("url(") == 1 and URL in css
    assert ".block-container::after" in css and "stSidebar" not in css
    assert "pointer-events: none" in css
    assert "@media (max-width: 1000px)" in css        # hidden where it would touch the title or tabs


def test_nothing_moves_behind_the_page():
    ui.set_brand(page_brand(load_app("corgi")))
    assert "animat" not in ui.brand_css() and "stMain" not in ui.brand_css()


def test_the_page_without_a_company_name_has_no_mascot(monkeypatch):
    monkeypatch.setenv("PORTFOLIO_MODE", "1")
    brand = page_brand(load_app("corgi"))
    assert "mascot" not in brand and "mascot_credit" not in brand


def test_other_demos_stay_plain():
    ui.set_brand({})
    assert ui.brand_css() == ""


def test_slack_bot_wears_the_mascot():
    message = {"channel": "#x", "blocks": [
        {"text": {"text": "Heads up"}}, {"text": {"text": "Line"}}, {"elements": [{"text": "Note"}]}, {"elements": []}]}
    assert escape(URL) in render_preview([message], "Portfolio monitor", avatar=URL)
    assert ">PM</div>" in render_preview([message], "Portfolio monitor")


def test_the_artwork_is_credited_and_not_copied_into_the_repo():
    assert "belongs to Corgi" in load_app("corgi").brand["mascot_credit"]
    assert not [path for path in Path("apps/corgi").iterdir() if path.suffix in (".svg", ".avif", ".png", ".webp")]
