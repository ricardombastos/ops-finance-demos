"""Pika's look comes from its own files, and only Pika gets it."""
import datetime as dt
import re

from engine import charts, ui
from engine.config import app_dir, load_app
from engine.shell import page_brand


def _css(app: str) -> str:
    ui.set_brand(page_brand(load_app(app)))
    return ui.brand_css()


def test_the_top_panel_holds_our_own_picture():
    css = _css("pika")
    assert "--fd-scene: url(" in css and "data:image/webp;base64," in css
    assert "pika.art" not in css                              # nothing is loaded from their site
    assert (app_dir("pika") / "scene.webp").stat().st_size < 60_000


def test_other_demos_do_not_get_it():
    assert "--fd-scene" not in _css("corgi") and "--fd-scene" not in _css("lance")


def test_titles_are_wide_capitals_in_one_family():
    css = _css("pika")
    assert "Archivo" in css and "font-stretch: 125%" in css and "text-transform: uppercase" in css
    assert load_app("pika").brand["heading_font"] == "Archivo"


def test_no_pills_and_no_side_stripes():
    css = load_app("pika").brand["stylesheet"]
    assert not re.search(r"border-radius: (99+px|50%)", css) and "border-left: 3px" not in css


def test_a_flat_series_is_drawn_flat():
    days = [dt.date(2026, month, 28) for month in range(1, 9)]
    path = lambda values: [float(y) for y in re.findall(r"[ML ][\d.]+,([\d.]+)", re.search(r'class="gc-path" d="([^"]+)"', charts.mini_card("Pays", list(zip(days, values)), "pct")).group(1))]
    flat = path([.0350, .0348, .0352, .0349, .0351, .0348, .0352, .0350])
    steep = path([.040, .039, .037, .035, .033, .031, .029, .027])
    assert max(flat) - min(flat) < 8
    assert max(steep) - min(steep) > 55


def test_a_date_never_breaks_across_two_lines():
    from tests.helpers import forecast_flag
    assert re.search(r"[A-Z][a-z]{2}\u00a0\d", ui.limit_text(forecast_flag()))
