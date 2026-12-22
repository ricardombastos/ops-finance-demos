"""Page art: decoration that stays out of the way of the numbers."""
from pathlib import Path

from engine import art, ui
from engine.config import load_app
from engine.slack import render_preview


def test_corgi_demo_has_its_mascot_and_moving_lines():
    ui.set_brand(art.with_files("corgi", load_app("corgi").brand))
    css = ui.brand_css()
    assert css.count("data:image/svg+xml") == 4      # lines and mascot, each moving and still
    assert "pointer-events: none" in css
    assert "@media (max-width: 900px)" in css        # hidden where it would crowd the title


def test_less_motion_means_no_motion():
    svg = Path("apps/corgi/mascot.svg").read_text()
    assert "<animate" in svg and "<animate" not in art.still(svg)
    assert "<animate" not in art.still(art.flare_svg("#ff5c00"))
    ui.set_brand(art.with_files("corgi", load_app("corgi").brand))
    assert "prefers-reduced-motion: reduce" in ui.brand_css()


def test_the_page_without_a_company_name_has_no_mascot():
    brand = art.with_files("corgi", load_app("corgi").brand, named=False)
    assert "mascot" not in brand and "avatar" not in brand and brand["backdrop"] == "flare"


def test_other_demos_stay_plain():
    ui.set_brand({})
    assert ui.brand_css() == ""


def test_slack_bot_can_wear_the_mascot():
    message = {"channel": "#x", "blocks": [
        {"text": {"text": "Heads up"}}, {"text": {"text": "Line"}}, {"elements": [{"text": "Note"}]}, {"elements": []}]}
    assert "data:image/svg+xml" in render_preview([message], "Portfolio monitor", avatar="<svg></svg>")
    assert "data:image" not in render_preview([message], "Portfolio monitor")


def test_the_drawing_says_it_is_original():
    for name in ("mascot.svg", "avatar.svg"):
        assert "original drawing" in Path("apps/corgi", name).read_text()
