"""The picture behind the headline: draw one with code, and check that words can be read on it.

    python -m apps.<slug>.draw_scene      # draws apps/<slug>/scene.webp, then checks it

The page writes white words over the left 56 percent (black ones with `scene_words: dark`) and a dark number on the sign.
The key figures cover the bottom strip, and a phone shows only the part around the sign. All positions are percent of the picture: left, top, width, height.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from engine.schemes import complete, contrast, mix, parse, to_hex

WIDE, HIGH = 2000, 560  # 25 to 7, the shape the page expects unless the brand block sets scene_shape
SIGN = [64.7, 22.9, 19.6, 36.4]  # goes into config.yaml as scene_sign
WORDS = (0, 18, 56, 48)  # where the headline sits
HEAVY = 60_000  # bytes
WHITE, BLACK, SMALL_PRINT, INK = parse("#ffffff"), parse("#000000"), parse("#45423b"), parse("#111111")


class Scene:
    """A sky with shapes on it. Drawn at twice the size and shrunk, so edges are smooth."""

    def __init__(self, top: str, low: str):
        rows = np.linspace(0, 1, HIGH * 2)[:, None, None]
        sky = np.array(parse(top)) * (1 - rows) + np.array(parse(low)) * rows
        grain = np.random.default_rng(3).normal(0, 0.004, (HIGH * 2, WIDE * 2, 1))  # stops visible steps in a slow gradient
        self.picture = Image.fromarray(((sky + grain).clip(0, 1) * 255).round().astype("uint8"))

    def _shape(self, blur: float, draw) -> "Scene":
        mask = Image.new("L", self.picture.size)
        color = draw(ImageDraw.Draw(mask))
        self.picture.paste(Image.new("RGB", self.picture.size, color), mask=mask.filter(ImageFilter.GaussianBlur(blur * 2)) if blur else mask)
        return self

    def box(self, left: float, top: float, wide: float, high: float, color: str, corner: float = 0, blur: float = 0) -> "Scene":
        x, y = WIDE * 2 / 100, HIGH * 2 / 100
        def draw(pen):
            pen.rounded_rectangle([left * x, top * y, (left + wide) * x, (top + high) * y], corner * 2, fill=255)
            return color
        return self._shape(blur, draw)

    def ridge(self, height: float, color: str, bumps: list[tuple[float, float, float]] = (), blur: float = 0) -> "Scene":
        """Ground from the bottom edge up to `height` percent from the top. Each bump is (center, width, rise)."""
        def draw(pen):
            across = [part / 4 for part in range(401)]
            line = [height - sum(rise * math.exp(-(((x - center) / width) ** 2)) for center, width, rise in bumps) for x in across]
            pen.polygon([(0, HIGH * 2), *((x / 100 * WIDE * 2, y / 100 * HIGH * 2) for x, y in zip(across, line)), (WIDE * 2, HIGH * 2)], fill=255)
            return color
        return self._shape(blur, draw)

    def sign(self, place: list[float] = SIGN, frame: str = "#1d1c1a", face: str = "#f6f2e8", ground: float = 100) -> "Scene":
        left, top, wide, high = place
        edge_x, edge_y = 0.6, 0.6 * WIDE / HIGH
        for post in (0.2, 0.76):
            self.box(left + wide * post, top + high, wide * 0.04, ground - top - high, frame)
        return self.box(left - edge_x, top - edge_y, wide + 2 * edge_x, high + 2 * edge_y, frame, 6).box(left, top, wide, high, face)

    def image(self, wide: int = WIDE, high: int = HIGH) -> Image.Image:
        return self.picture.resize((wide, high), Image.LANCZOS)

    def save(self, path: Path) -> None:
        self.image().save(path, quality=72, method=6)


def dark_enough(color: str) -> str:
    """The color, darkened only as far as white small print needs."""
    shades = (mix(parse(color), BLACK, 1 - step / 40) for step in range(41))
    return to_hex(next(shade for shade in shades if contrast(shade, WHITE) >= 5.5))


def starter(brand: dict) -> Scene:
    """Hills and a sign in the brand's own sky color. A placeholder: draw something from the company's world instead."""
    sky = parse(dark_enough(complete(brand)["light"]["sky"]))
    ground = lambda share: to_hex(mix(sky, BLACK, share))
    scene = Scene(to_hex(mix(sky, BLACK, 0.8)), dark_enough(to_hex(mix(sky, WHITE, 0.72))))
    scene.ridge(80, ground(0.78), [(22, 20, 7), (96, 18, 5)], blur=3)
    scene.sign(ground=74)
    return scene.ridge(90, ground(0.5), [(74.5, 24, 21), (8, 24, 4)], blur=1)


def problems(path: Path, sign: list[float] | None, shape: float = WIDE / HIGH, face: str | None = None, words: str = "light") -> list[str]:
    """What would make the words on this picture hard to read. Empty when it is fine.

    face: the color of a sign the page draws itself (scene_block). Then the picture has none.
    words: `light` or `dark`, the demo's scene_words."""
    with Image.open(path) as opened:
        picture = opened.convert("RGB")
    found = []
    if abs(picture.width / picture.height / shape - 1) > 0.01:
        found.append(f"The picture is {picture.width} by {picture.height}. Draw it {'25 to 7' if shape == WIDE / HIGH else f'{shape:.2f} to 1'}, or set scene_shape.")
    if path.stat().st_size > HEAVY:
        found.append(f"The picture is {path.stat().st_size // 1000} KB, and it travels inside the page. Keep it under {HEAVY // 1000} KB: less grain, softer edges.")
    pixels = np.asarray(picture.resize((500, 140))) / 255
    def weakest(place, ink) -> float:
        left, top, wide, high = place
        part = pixels[round(top * 1.4):round((top + high) * 1.4), round(left * 5):round((left + wide) * 5)].reshape(-1, 3)
        return float(np.percentile([contrast(tuple(pixel), ink) for pixel in part[::7]], 10))  # a few stars or edges are fine
    if (least := weakest(WORDS, WHITE if words == "light" else BLACK)) < 4.5:
        need = "White words need a darker left side" if words == "light" else "Dark words need a lighter left side"
        found.append(f"{need}: {least:.1f} to 1 under the headline, 4.5 is the least.")
    if (number := contrast(parse(face), INK) if face else weakest(sign, SMALL_PRINT)) < 4.5:
        found.append(f"The sign is too dark for its number, or scene_sign points beside it: {number:.1f} to 1, 4.5 is the least.")
    if not face and sign[1] + sign[3] > 72:
        found.append("The sign reaches into the strip that the key figures cover. End it above 72 percent.")
    return found
