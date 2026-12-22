"""Lance's look comes from its own files, and only Lance gets it."""
import re

import pytest

from apps.lance.pages import street_html
from engine import ui
from engine.config import load_app
from engine.shell import page_brand


def test_a_demo_can_bring_its_own_stylesheet_and_drawing():
    ui.set_brand(page_brand(load_app("lance")))
    css = ui.brand_css()
    assert ".fd-tile-value" in css and "Libre+Franklin" in css
    assert max(m.start() for m in re.finditer("@import", css)) < css.index("{")  # after a rule, browsers ignore it
    assert "/*" not in css  # notes in the file name the company


def test_other_demos_do_not_get_it():
    ui.set_brand(page_brand(load_app("corgi")))
    assert "ln-street" not in ui.brand_css() and "Libre+Franklin" not in ui.brand_css()
    assert not load_app("corgi").brand.get("art")


def test_the_drawing_is_plain_line_art_and_ours():
    art = load_app("lance").brand["art"]
    assert art.startswith("<svg") and "currentColor" in art and "lance.live" not in art
    assert "<script" not in art and "http" not in art.replace("http://www.w3.org/2000/svg", "")


@pytest.mark.parametrize("on_time, hotels", [(0, 1), (1, 1), (8, 12), (0, 12), (12, 12), (17, 40), (60, 60)])
def test_one_drawing_per_hotel_and_the_late_ones_are_faint(on_time, hotels):
    html = street_html(on_time, hotels, 6)
    assert html.count("<svg") == hotels
    assert html.count("ln-hotel late") == hotels - on_time
    assert (" later<" in html) == (on_time < hotels)
    assert f"{on_time} of {hotels} hotels live by week 6" in html


def test_sidebar_text_stays_readable_on_black():
    css = load_app("lance").brand["stylesheet"]
    block = css.split('[data-testid="stSidebar"] {')[1].split("}")[0]

    def light(color: str) -> float:
        parts = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = (p / 12.92 if p <= .03928 else ((p + .055) / 1.055) ** 2.4 for p in parts)
        return .2126 * r + .7152 * g + .0722 * b

    for name in ("text", "soft", "muted", "faint"):
        color = re.search(rf"--fd-{name}: (#\w{{6}})", block).group(1)
        assert (light(color) + .05) / .05 >= 4.5, name
