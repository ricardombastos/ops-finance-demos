"""The page itself, run the way Streamlit runs it, and the look."""
from streamlit.testing.v1 import AppTest

from engine import bi
from engine.config import app_dir, load_app, repo_root


def test_the_page_runs():
    app = AppTest.from_file(str(repo_root() / "apps" / "snapmagic" / "app.py"), default_timeout=90)
    app.run()
    assert not app.exception, app.exception


def test_the_scene_is_our_own_picture_with_a_place_for_the_number():
    theme = bi._theme(load_app("snapmagic").brand)
    assert theme["scene"].startswith("data:image/webp;base64,") and "snapmagic.com" not in str(theme)
    assert (app_dir("snapmagic") / "scene.webp").stat().st_size < 60_000


def test_only_a_demo_that_asks_for_it_gets_a_two_color_headline():
    assert bi._theme(load_app("snapmagic").brand)["headline"] == ["#5cc8ea", "#4a9bee"]
    assert bi._theme(load_app("pika").brand)["headline"] is None
