"""Color schemes for a demo: a neutral one, and any of the ready-made themes on tweakcn.com.

    python -m engine.schemes list                 # every scheme with its main colors and font
    python -m engine.schemes show supabase        # prints a brand block to paste into apps/<slug>/config.yaml

Start from the company's own colors whenever its site shows them. A scheme is the fallback, and a quick way to try a look.
"""
from __future__ import annotations

import json
import math
import re
import sys
import urllib.request

import yaml

SITE = "https://tweakcn.com/r"
NAMES = ("page", "tile", "card", "text", "soft", "muted", "faint", "border", "border-strong", "line", "data", "button",
         "on-button", "sky", "mark", "on-mark", "hot", "hot-edge", "tan", "tan-edge", "brick", "ahead")
NEUTRAL = {
    "light": {
        "page": "#fafafa", "tile": "#ffffff", "card": "#f5f5f5", "text": "#0a0a0a", "soft": "#262626", "muted": "#525252",
        "faint": "#666666", "border": "#e5e5e5", "border-strong": "#b8b8b8", "line": "#ededed", "data": "#262626",
        "button": "#171717", "on-button": "#ffffff", "sky": "#0a0a0a", "mark": "#0a0a0a", "on-mark": "#ffffff",
        "hot": "#ffd58a", "hot-edge": "#d9a23c", "tan": "#d4d4d4", "tan-edge": "#8a8a8a", "brick": "#b0301c", "ahead": "#8a6500",
    },
    "dark": {
        "page": "#0a0a0a", "tile": "#171717", "card": "#262626", "text": "#fafafa", "soft": "#d9d9d9", "muted": "#a1a1a1",
        "faint": "#8f8f8f", "border": "#2e2e2e", "border-strong": "#525252", "line": "#262626", "data": "#e5e5e5",
        "button": "#fafafa", "on-button": "#0a0a0a", "sky": "#0a0a0a", "mark": "#fafafa", "on-mark": "#0a0a0a",
        "hot": "#7a5a1e", "hot-edge": "#c08f34", "tan": "#737373", "tan-edge": "#b5b5b5", "brick": "#f2917f", "ahead": "#e5c76b",
    },
}
Color = tuple[float, float, float]  # red, green, blue from 0 to 1


# ---------- color math ----------

def parse(text: str) -> Color:
    """#hex, oklch(L C H) or hsl(H S% L%), the three ways tweakcn writes a color."""
    text = text.strip()
    if text.startswith("#"):
        digits = text[1:] if len(text) > 4 else "".join(two * 2 for two in text[1:])
        return tuple(int(digits[at:at + 2], 16) / 255 for at in (0, 2, 4))
    numbers = [float(number) for number in re.findall(r"-?\d*\.?\d+", text)[:3]]
    if text.startswith("oklch"):
        light, chroma, hue = numbers[0] / (100 if "%" in text.split()[0] else 1), numbers[1], math.radians(numbers[2])
        a, b = chroma * math.cos(hue), chroma * math.sin(hue)
        l, m, s = ((light + 0.3963377774 * a + 0.2158037573 * b) ** 3, (light - 0.1055613458 * a - 0.0638541728 * b) ** 3,
                   (light - 0.0894841775 * a - 1.2914855480 * b) ** 3)
        linear = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
                  -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)
        curve = lambda value: 12.92 * value if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055
        return tuple(min(max(curve(max(value, 0.0)), 0.0), 1.0) for value in linear)
    if text.startswith("hsl"):
        hue, saturation, light = numbers[0], numbers[1] / 100, numbers[2] / 100
        part = lambda n: light - saturation * min(light, 1 - light) * max(-1, min((n + hue / 30) % 12 - 3, 9 - (n + hue / 30) % 12, 1))
        return part(0), part(8), part(4)
    raise ValueError(f"Cannot read the color '{text}'")


def to_hex(color: Color) -> str:
    return "#" + "".join(f"{round(value * 255):02x}" for value in color)


def mix(one: Color, two: Color, share: float) -> Color:
    """share of the first color, the rest from the second."""
    return tuple(a * share + b * (1 - share) for a, b in zip(one, two))


def contrast(one: Color, two: Color) -> float:
    def light(color: Color) -> float:
        parts = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in color]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]
    high, low = sorted((light(one), light(two)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def readable(color: Color, grounds: list[Color], toward: Color, least: float = 4.6) -> Color:
    """The color, moved toward the text color only as far as it takes to be read on every ground."""
    for step in range(21):
        tried = mix(toward, color, step / 20)
        if all(contrast(tried, ground) >= least for ground in grounds):
            return tried
    return toward


def ink_on(ground: Color) -> Color:
    return max(((0.04, 0.04, 0.04), (1.0, 1.0, 1.0)), key=lambda ink: contrast(ink, ground))


def glass(tile: Color, ink: Color, least: float = 0.66) -> float:
    """How solid a floating bar has to be for its labels to be read over the lightest and the darkest thing that scrolls
    under it. As clear as possible, but never clearer than `least`."""
    for step in range(round(least * 100), 100):
        if all(contrast(ink, mix(tile, behind, step / 100)) >= 4.5 for behind in ((1.0, 1.0, 1.0), (0.0, 0.0, 0.0))):
            return step / 100
    return 1.0


# ---------- a scheme from a theme ----------

def _mode(theme: dict[str, str], mode: str) -> dict[str, str]:
    get = lambda name: parse(theme[name])
    page, tile, text = get("background"), get("card"), get("foreground")
    grounds = [page, tile, get("muted")]
    text = readable(text, grounds, ink_on(tile), 7)
    colorful = lambda color: max(color) - min(color) > 0.12
    mark = next((color for color in (get("primary"), get("chart-1"), get("accent")) if colorful(color)), get("primary"))
    button = get("primary")
    sky = text if mode == "light" else page
    status = NEUTRAL[mode]
    muted = get("muted-foreground")
    if contrast(muted, tile) > contrast(mix(text, tile, 0.75), tile):  # some themes make small text as strong as body text
        muted = mix(text, tile, 0.75)
    muted = readable(muted, grounds, text)
    if not colorful(mark) and contrast(mark, tile) < 1.6:  # the active tab has to stand out from the bar it sits on
        mark = ink_on(tile)
    # The tint behind a picked filter: as much of the brand color as still lets text be read on it.
    tints = [mix(mark, tile, share / 20) for share in range(10 if colorful(mark) else 6, 0, -1)]
    hot = next((tint for tint in tints if contrast(text, tint) >= 4.6), tile)
    colors = {
        "page": page, "tile": tile, "card": get("muted"), "text": text, "soft": mix(text, tile, 0.88), "muted": muted,
        "faint": readable(mix(muted, tile, 0.85), grounds, text), "border": mix(text, tile, 0.13), "border-strong": mix(text, tile, 0.34),
        "line": mix(text, tile, 0.09), "data": mix(text, tile, 0.88), "button": button, "on-button": ink_on(button),
        "sky": sky, "mark": mark, "on-mark": ink_on(mark),
        "hot": hot, "hot-edge": mix(mark, text, 0.75), "tan": mix(muted, tile, 0.42), "tan-edge": mix(muted, tile, 0.85),
        "brick": readable(parse(status["brick"]), grounds, text), "ahead": readable(parse(status["ahead"]), grounds, text),
    }
    return {name: to_hex(colors[name]) for name in NAMES}


def from_theme(item: dict) -> dict:
    """A tweakcn registry item as a `brand:` block. Text colors are nudged until they pass 4.5 to 1."""
    css = item["cssVars"]
    font = css.get("theme", {}).get("font-sans", "").split(",")[0].strip(" '\"")
    if not font or font.lower() in ("ui-sans-serif", "system-ui", "sans-serif", "inherit"):
        font = "Archivo"  # the kit carries this one
    radius = css.get("theme", {}).get("radius", "0.5rem")
    pixels = min(round(float(re.findall(r"[\d.]+", radius)[0]) * (16 if "rem" in radius else 1)) + 4, 16)
    return {"heading_font": font, "heading_font_query": f"{font}:wght@400..700", "titles": "plain", "radius": "8px",
            "card_radius": f"{pixels}px", "light": _mode(css["light"], "light"), "dark": _mode({**css["light"], **css["dark"]}, "dark")}


def complete(brand: dict) -> dict[str, dict[str, str]]:
    """Both modes with every color the kit uses. What a demo leaves out comes from the neutral scheme."""
    return {mode: {**NEUTRAL[mode], **(brand.get(mode) or {})} for mode in ("light", "dark")}


def fetch(path: str) -> dict:
    if not re.fullmatch(r"[a-z0-9/-]+", path):
        raise ValueError("Scheme names use lowercase letters, digits and dashes.")
    request = urllib.request.Request(f"{SITE}/{path}.json", headers={"User-Agent": "bi-kit"})
    with urllib.request.urlopen(request, timeout=15) as answer:
        return json.load(answer)


def as_yaml(brand: dict) -> str:
    return yaml.safe_dump({"brand": brand}, sort_keys=False, allow_unicode=True)


def describe(item: dict) -> str:
    """One line per scheme, enough to choose from: the colors a visitor would notice, and the font."""
    brand = from_theme(item)
    light = brand["light"]
    return f"{item['name']:<22} page {light['page']}  picked {light['mark']}  button {light['button']}  dark page {brand['dark']['page']}  {brand['heading_font']}"


def main(words: list[str]) -> None:
    if words == ["list"]:
        print("\n".join(describe(item) for item in fetch("registry")["items"] if "cssVars" in item))
    elif len(words) == 2 and words[0] == "show":
        print("# Colors and type only. Keep your own scene and scene_sign lines under brand:")
        print(as_yaml(from_theme(fetch(f"themes/{words[1]}"))), end="")
    else:
        raise SystemExit("Use: python -m engine.schemes list | show <name>")


if __name__ == "__main__":
    main(sys.argv[1:])
