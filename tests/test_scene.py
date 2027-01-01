"""The picture behind the headline: words on its left, white unless the demo says dark, and a black number on its sign."""
import pytest

from engine import scene
from engine.config import app_dir, load_app, repo_root
from engine.schemes import NEUTRAL, contrast, parse

WITH_A_SCENE = sorted(path.parent.name for path in (repo_root() / "apps").glob("*/scene.webp") if not path.parent.name.startswith("zz_"))


@pytest.mark.parametrize("app", WITH_A_SCENE)
def test_every_demos_scene_can_be_written_on(app):
    brand = load_app(app).brand
    sign, face = brand.get("scene_sign"), brand.get("scene_block")
    assert scene.problems(app_dir(app) / "scene.webp", sign, face=face, words=brand.get("scene_words", "light")) == []
    if brand.get("scene_dark"):
        assert scene.problems(app_dir(app) / "scene-dark.webp", sign, face=face) == []


@pytest.mark.parametrize("sky", [NEUTRAL["light"]["sky"], "#24435d", "#7a2d12"])
def test_the_starter_scene_passes_its_own_check(tmp_path, sky):
    path = tmp_path / "scene.webp"
    scene.starter({"light": {"sky": sky}}).save(path)
    assert scene.problems(path, scene.SIGN) == []


def test_a_bright_picture_a_dark_sign_and_a_wrong_shape_are_all_named(tmp_path):
    path = tmp_path / "scene.webp"
    scene.Scene("#ffffff", "#ffffff").save(path)
    assert any("headline" in line for line in scene.problems(path, scene.SIGN))
    scene.Scene("#101010", "#101010").save(path)
    assert any("sign" in line for line in scene.problems(path, scene.SIGN))
    scene.Scene("#101010", "#101010").image(100, 100).save(path)
    assert any("25 to 7" in line for line in scene.problems(path, scene.SIGN))


def test_a_sign_drawn_by_the_page_is_checked_by_its_own_color(tmp_path):
    path = tmp_path / "scene.webp"
    scene.Scene("#101010", "#101010").save(path)
    assert scene.problems(path, None, face="#74b2e4") == []
    assert any("sign" in line for line in scene.problems(path, None, face="#333333"))


def test_a_pale_picture_takes_dark_words(tmp_path):
    path = tmp_path / "scene.webp"
    scene.Scene("#f4ece6", "#f4ece6").save(path)
    assert scene.problems(path, None, face="#74b2e4", words="dark") == []
    assert any("darker left side" in line for line in scene.problems(path, None, face="#74b2e4"))
    scene.Scene("#101010", "#101010").save(path)
    assert any("lighter left side" in line for line in scene.problems(path, None, face="#74b2e4", words="dark"))


def test_a_pale_sky_is_darkened_until_white_can_be_read_on_it():
    assert contrast(parse("#ffffff"), parse(scene.dark_enough("#8fd0ff"))) >= 4.5


def test_a_heavy_picture_is_named(tmp_path):
    """It travels inside the page, so every visitor waits for it."""
    path = tmp_path / "scene.webp"
    noise = scene.np.random.default_rng(1).integers(0, 90, (560, 2000, 3), dtype="uint8")
    scene.Image.fromarray(noise).save(path, quality=90)
    assert any("60 KB" in line for line in scene.problems(path, scene.SIGN))
