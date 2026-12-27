"""Pika's look comes from its own files, and only Pika gets it."""
import datetime as dt
import re

from engine import bi, charts, ui
from engine.config import app_dir, load_app


def test_the_scene_is_our_own_picture_with_a_place_for_the_number():
    theme = bi._theme(load_app("pika").brand)
    assert theme["scene"].startswith("data:image/webp;base64,") and "pika.art" not in str(theme)
    assert (app_dir("pika") / "scene.webp").stat().st_size < 60_000
    left, top, width, height = theme["sign"]
    assert left + width < 100 and top + height < 100


def test_titles_are_wide_capitals_in_the_font_the_kit_carries():
    theme = bi._theme(load_app("pika").brand)
    assert theme["font"] == "Archivo" and theme["titles"] == "wide" and theme["font_url"] == ""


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
