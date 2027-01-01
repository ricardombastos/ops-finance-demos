"""Draws scene.webp and scene-dark.webp, the picture behind the headline: engraved lines and a plain card, both from a formula.

    python -m apps.arq.draw_scene

It is in the manner of the engraving on bank notes and cards, and copies nobody's artwork. The card has no name on it.
The ground is the page's own color in each mode, so the top of the page is one sheet of paper.
The page draws the sign, a flat block over the right 22 percent (scene_block). The lines run on behind it, because on a
phone part of them shows above the block.
"""
import math

from PIL import Image, ImageDraw

from engine import scene
from engine.config import app_dir, load_app
from engine.schemes import mix, parse, to_hex

DAY = {"ground": "#f4ece6", "line": "#cdb9a8", "card": "#00301c", "engraving": "#3f8a66"}
NIGHT = {"ground": "#0a0a0a", "line": "#3a3a3a", "card": "#0c4a30", "engraving": "#4b9a74"}
CHIP = "#e9d9c8"
FINE = 2  # fine lines are drawn this much larger again, then shrunk, so they come out smooth
SCALE = scene.WIDE * 2 * FINE / 1440  # the drawing was laid out on a page 1440 wide


def ring(x: float, y: float, radius: float, petals: int, depth: float, turn: float) -> list[tuple[float, float]]:
    """A circle with a wave in it. Many of them, each turned a little further, make the engraved pattern."""
    points = []
    for step in range(361):
        angle = math.radians(step)
        reach = radius * (1 + depth * math.sin(petals * angle + turn))
        points.append((x + reach * math.cos(angle), y + reach * math.sin(angle)))
    return points


def strength(share: float) -> float:
    """How strong the lines are across the picture: almost nothing behind the headline, full beside the card."""
    stops = [(0, 0.0), (0.3, 0.05), (0.5, 0.3), (0.62, 1.0), (1, 1.0)]
    for (left, low), (right, high) in zip(stops, stops[1:]):
        if share <= right:
            return low + (high - low) * (share - left) / (right - left)
    return 1.0


def card(colors: dict[str, str], wide: int = 318, high: int = 200) -> Image.Image:
    size = (round(wide * SCALE), round(high * SCALE))
    face = Image.new("RGB", size, colors["card"])
    pen = ImageDraw.Draw(face)
    for index in range(40):
        pen.line([(x * SCALE, y * SCALE) for x, y in ring(236, 112, 7 + index * 7.2, 9, 0.09, index * 0.21)], colors["engraving"], 2 * FINE, "curve")
    left, top, right, bottom = (value * SCALE for value in (24, 72, 66, 104))
    pen.rounded_rectangle([left, top, right, bottom], 5 * SCALE, CHIP)
    middle, across = (top + bottom) / 2, (left + right) / 2
    for line in ([(left, middle), (across - 7 * SCALE, middle)], [(across + 7 * SCALE, middle), (right, middle)],
                 [(across - 7 * SCALE, top), (across - 7 * SCALE, bottom)], [(across + 7 * SCALE, top), (across + 7 * SCALE, bottom)]):
        pen.line(line, colors["card"], 3 * FINE)
    corners = Image.new("L", size)
    ImageDraw.Draw(corners).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], 12 * SCALE, 255)
    face.putalpha(corners)
    return face


def draw(colors: dict[str, str]) -> scene.Scene:
    ground, line = parse(colors["ground"]), parse(colors["line"])
    picture = scene.Scene(colors["ground"], colors["ground"])
    size = picture.picture.size
    paper = Image.new("RGB", (size[0] * FINE, size[1] * FINE), colors["ground"])  # flat: no grain under fine lines
    pen, wide = ImageDraw.Draw(paper), paper.width
    for index in range(60):
        points = [(x * SCALE, y * SCALE) for x, y in ring(958, 207, 26 + index * 11.4, 14, 0.055, index * 0.16)]
        for start, end in zip(points, points[1:]):
            if (shown := strength(start[0] / wide)) > 0.02:
                pen.line([start, end], to_hex(mix(line, ground, shown)), 2 * FINE)
    turned = card(colors).resize((round(318 * 0.84 * SCALE), round(200 * 0.84 * SCALE)), Image.LANCZOS).rotate(9, Image.BICUBIC, expand=True)
    paper.paste(turned, (round(822 * SCALE), round(94 * SCALE)), turned)
    picture.picture = paper.resize(size, Image.LANCZOS)
    return picture


if __name__ == "__main__":
    block = load_app("arq").brand["scene_block"]
    for name, colors, words in (("scene.webp", DAY, "dark"), ("scene-dark.webp", NIGHT, "light")):
        path = app_dir("arq") / name
        draw(colors).save(path)
        print("\n".join(scene.problems(path, None, face=block, words=words)) or f"Drew {name}, {path.stat().st_size // 1000} KB. Words can be read on it.")
