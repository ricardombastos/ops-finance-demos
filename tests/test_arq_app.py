"""The page itself, run the way Streamlit runs it, and the look."""
from streamlit.testing.v1 import AppTest

from engine import bi
from engine.config import app_dir, load_app, repo_root


def test_the_page_runs():
    app = AppTest.from_file(str(repo_root() / "apps" / "arq" / "app.py"), default_timeout=90)
    app.run()
    assert not app.exception, app.exception


def test_the_look_is_square_light_and_our_own():
    theme = bi._theme(load_app("arq").brand)
    assert (theme["corners"], theme["weight"], theme["font"]) == ("square", 300, "Libre Franklin")
    assert theme["scene"].startswith("data:image/webp;base64,") and "arqfinance" not in str(theme)
    assert (app_dir("arq") / "scene.webp").stat().st_size < 60_000
