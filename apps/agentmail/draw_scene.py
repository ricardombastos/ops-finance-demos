"""Draws scene.webp: a wall of mail slots at night, a few with letters in them, and a blank name plate.

    python -m apps.agentmail.draw_scene

Drawn with code from boxes only. No photo, and none of AgentMail's artwork.
"""
import numpy as np

from engine import scene
from engine.config import app_dir, load_app

COLUMNS, ROWS = 25, 7
LETTERS = ["#ff6600", "#eaeae6", "#383dd9", "#ff6600", "#c9c8c1"]


def draw(sign: list[float]) -> scene.Scene:
    rng = np.random.default_rng(5)
    picture = scene.Scene("#0c0b0a", "#171514")
    wide, high = 100 / COLUMNS, 100 / ROWS
    left, top, across, down = sign
    for column in range(COLUMNS):
        for row in range(ROWS):
            x, y = column * wide, row * high
            picture.box(x + 0.22, y + 0.8, wide - 0.44, high - 1.6, "#262220" if column > 13 else "#1a1716", 8)
            picture.box(x + 0.4, y + 1.5, wide - 0.8, high - 2.6, "#0e0d0c", 6)
            behind = left - 5 < x + wide and x < left + across + 5 and top - 14 < y + high and y < top + down + 14
            if column > 13 and not behind and rng.random() < 0.55:
                color = LETTERS[rng.integers(len(LETTERS))]
                tall = rng.uniform(0.35, 0.62) * high
                picture.box(x + 0.75, y + high - 1.4 - tall, wide - 1.5, tall, color, 3)
                picture.box(x + 0.75, y + high - 1.4 - tall, wide - 1.5, 0.5, "#0e0d0c", 0, 1)
    return picture.box(left - 2, top - 6, across + 4, down + 12, "#0c0b0a", 14, 6).sign(sign, frame="#3a3431", face="#f4f3ef", ground=top + down)


if __name__ == "__main__":
    brand = load_app("agentmail").brand
    path = app_dir("agentmail") / "scene.webp"
    draw(brand["scene_sign"]).save(path)
    print("\n".join(scene.problems(path, brand["scene_sign"])) or f"Drew {path.name}. Words can be read on it.")
