"""Draws scene.webp: an original circuit, with a chip whose blank label takes the live number. No outside artwork.

    python -m apps.snapmagic.draw_scene
"""
from engine import scene
from engine.config import app_dir, load_app

W, H = scene.WIDE * 2, scene.HIGH * 2
NAVY, WIRE, BRIGHT, ORANGE = "#05172c", "#3f78ad", "#5cc8ea", "#ff7a2b"


def wires(picture: scene.Scene, paths: list[list[tuple[float, float]]], color: str, wide: int = 5, node: bool = True) -> None:
    """Each path is a list of (left, top) corners in percent. It ends in a small open ring."""
    def draw(pen):
        for path in paths:
            points = [(x * W / 100, y * H / 100) for x, y in path]
            pen.line(points, fill=255, width=wide, joint="curve")
            if node:
                x, y = points[-1]
                pen.ellipse([x - 15, y - 15, x + 15, y + 15], fill=0, outline=255, width=wide)
        return color
    picture._shape(0, draw)


def ground(picture: scene.Scene, x: float, y: float) -> None:
    wires(picture, [[(x - half, y + step * 1.9), (x + half, y + step * 1.9)] for step, half in enumerate((1.3, 0.8, 0.35))], WIRE, node=False)


if __name__ == "__main__":
    brand = load_app("snapmagic").brand
    path = app_dir("snapmagic") / "scene.webp"
    left, top, wide, high = brand["scene_sign"]
    right, low = left + wide, top + high

    picture = scene.Scene(NAVY, NAVY)
    picture.box(63, 2, 32, 82, "#1d4a80", 500, blur=150)  # the soft light behind the chip
    picture.box(71, 22, 16, 42, "#2b66a8", 300, blur=110)

    # Wires leave the pins, turn a corner and end in a ring.
    picture_left = [[(left - 1.5, y), (left - 3.2 - step * 1.1, y), (left - 3.2 - step * 1.1, end), (stop, end)]
                    for step, (y, end, stop) in enumerate([(27, 9, 60), (35.3, 20, 61.5), (43.6, 43.6, 63), (51.9, 66, 60.5)])]
    picture_right = [[(right + 1.5, y), (right + 2.8 + step * 0.9, y), (right + 2.8 + step * 0.9, end), (stop, end)]
                     for step, (y, end, stop) in enumerate([(27, 8, 98.6), (35.3, 24, 97.6), (43.6, 43.6, 99), (51.9, 67, 97.6)])]
    wires(picture, picture_left[:2] + picture_left[3:] + picture_right[:3], WIRE)
    wires(picture, [picture_left[2]], BRIGHT, 7)
    wires(picture, [picture_right[3]], ORANGE, 7)
    for x in (73.5, 78.5, 83.5):
        wires(picture, [[(x, top - 5), (x, 6)]], WIRE)
    wires(picture, [[(78.5, low + 5), (78.5, 74)]], WIRE, node=False)
    ground(picture, 78.5, 74)
    # A capacitor on one wire: two plates across it.
    picture.box(62.4, 18.9, 0.7, 2.2, NAVY)
    wires(picture, [[(62.4, 14), (62.4, 26)], [(63.1, 14), (63.1, 26)]], WIRE, 7, node=False)

    # The chip, its pins and its blank label.
    for y in (27, 35.3, 43.6, 51.9):
        picture.box(left - 1.9, y - 1.3, 1.9, 2.6, "#9fb6cc", 3).box(right, y - 1.3, 1.9, 2.6, "#9fb6cc", 3)
    for x in (73.5, 78.5, 83.5):
        picture.box(x - 0.4, top - 6.2, 0.8, 5, "#9fb6cc", 3).box(x - 0.4, low + 1.2, 0.8, 5, "#9fb6cc", 3)
    picture.box(left - 0.8, top - 2.9, wide + 1.6, high + 5.8, "#0b1220", 14).box(left, top, wide, high, "#f3f7fb", 6)
    picture.save(path)
    print("\n".join(scene.problems(path, brand["scene_sign"])) or f"Drew {path.name}. Words can be read on it.")
