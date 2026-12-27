"""Draws scene.webp: pines, a lake and a blank sign in evening mist. No photo, no outside artwork.

    python -m apps.hud.draw_scene
"""
import numpy as np

from engine import scene
from engine.config import app_dir, load_app

W, H = scene.WIDE * 2, scene.HIGH * 2


def pines(picture: scene.Scene, spots: list[tuple[float, float, float]], color: str, blur: float) -> None:
    """Each spot is (left, foot, height) in percent of the picture."""
    def draw(pen):
        for left, foot, high in spots:
            x, y, tall = left * W / 100, foot * H / 100, high * H / 100
            pen.rectangle([x - tall * 0.018, y - tall * 0.2, x + tall * 0.018, y + 6], fill=255)
            for layer in range(6):
                top, half = y - tall * (1 - layer * 0.13), tall * (0.06 + layer * 0.034)
                pen.polygon([(x, top), (x - half, top + tall * 0.24), (x + half, top + tall * 0.24)], fill=255)
        return color
    picture._shape(blur, draw)


if __name__ == "__main__":
    brand = load_app("hud").brand
    path, dice = app_dir("hud") / "scene.webp", np.random.default_rng(5)
    row = lambda start, stop, count, foot, high: [
        (float(left), foot + float(dice.normal(0, 0.8)), high * float(dice.uniform(0.7, 1.25))) for left in np.linspace(start, stop, count) + dice.normal(0, 0.5, count)]

    picture = scene.Scene("#22323f", "#b08c80")
    picture.box(88, 13, 3.1, 11, "#f3dcc6", 400, blur=1)  # the moon
    picture.ridge(62, "#5d6f7b", [(20, 16, 14), (52, 12, 8), (93, 14, 20)], blur=5)
    pines(picture, row(1, 60, 34, 66, 13), "#4d606c", 2.5)
    picture.ridge(70, "#465966", [(8, 18, 9), (100, 16, 10)], blur=4)
    picture.box(-5, 73, 110, 30, "#8c8580", blur=5)  # the lake
    for left, top, wide in ((58, 79, 13), (83, 77, 9), (90, 84, 12), (30, 82, 16), (6, 87, 14)):
        picture.box(left, top, wide, 0.7, "#c3aca0", 6, blur=1.5)
    pines(picture, row(3, 40, 13, 82, 30), "#2b3c44", 1)
    picture.ridge(83, "#2b3c44", [(16, 20, 5)], blur=1.5)
    picture.sign(brand["scene_sign"], frame="#1b1a19", face="#f7f3ec", ground=82)
    picture.ridge(94, "#1c2a2c", [(75.5, 17, 15), (2, 20, 6)], blur=1)
    pines(picture, [(61.2, 86, 40), (63.4, 84, 27), (88.6, 85, 46), (91.2, 88, 32), (95.5, 95, 52)], "#1c2a2c", 0.6)
    picture.save(path)
    print("\n".join(scene.problems(path, brand["scene_sign"])) or f"Drew {path.name}. Words can be read on it.")
