"""Page art a demo can ask for in its brand block: thin moving lines and a small mascot, both decoration only."""
from __future__ import annotations

import re
from urllib.parse import quote

from engine.config import app_dir

LINES = 7
WIDTH, HEIGHT = 360, 104


def with_files(app: str, brand: dict, named: bool = True) -> dict:
    """The brand block with its drawings read in. A page that names no company (named=False) drops the mascot too."""
    brand = dict(brand)
    for key in ("mascot", "avatar"):
        name = brand.pop(key, None)
        if name and named:
            brand[key] = (app_dir(app) / name).read_text(encoding="utf-8")
    return brand


def data_uri(svg: str) -> str:
    return f"data:image/svg+xml,{quote(svg)}"


def css(mascot: str | None, backdrop: str | None, color: str) -> str:
    """Both sit behind the page, right of the title, and only where there is room for them."""
    box = 'content: ""; position: absolute; pointer-events: none; z-index: 0; background: no-repeat right top / contain'
    layers = []
    if backdrop == "flare":
        layers.append(('[data-testid="stMain"]::before', flare_svg(color), f"top: 3.75rem; right: 0; width: {WIDTH}px; height: {HEIGHT}px"))
    if mascot:
        layers.append((".block-container::after", mascot, "top: 4.4rem; right: 5rem; width: 62px; height: 85px"))
    if not layers:
        return ""
    rules = "".join(f"{where} {{ {box}; {place}; background-image: url(\"{data_uri(svg)}\"); }}\n" for where, svg, place in layers)
    calm = "".join(f"{where} {{ background-image: url(\"{data_uri(still(svg))}\"); }}\n" for where, svg, _ in layers)
    hidden = ", ".join(where for where, _, _ in layers)
    return (f".block-container, .block-container > * {{ position: relative; }}\n.block-container > * {{ z-index: 1; }}\n{rules}"
            f"@media (prefers-reduced-motion: reduce) {{ {calm} }}\n@media (max-width: 900px) {{ {hidden} {{ display: none; }} }}\n")


def still(svg: str) -> str:
    """The same drawing with its movement taken out, for people who ask their device for less motion."""
    return re.sub(r"<animate(?:Transform)?\b[^>]*/>", "", svg)


def flare_svg(color: str) -> str:
    """Thin lines that leave one point on the left and open toward the right edge, swaying slowly."""
    paths = []
    for index in range(LINES):
        spread = index / (LINES - 1)
        end = 4 + spread * (HEIGHT - 22)

        def line(sway: float) -> str:
            return (f"M0 {HEIGHT - 12} C{WIDTH * .34:.0f} {HEIGHT - 12 - sway:.1f} "
                    f"{WIDTH * .56:.0f} {end + 34 * (1 - spread) + sway:.1f} {WIDTH} {end - sway * .5:.1f}")

        low, high = line(-7 - 5 * (1 - spread)), line(9 + 6 * (1 - spread))
        paths.append(
            f'<path d="{low}" stroke-opacity="{.5 - .32 * spread:.2f}">'
            f'<animate attributeName="d" values="{low};{high};{low}" dur="{11 + index}s" repeatCount="indefinite" '
            'calcMode="spline" keyTimes="0;.5;1" keySplines=".45 0 .55 1;.45 0 .55 1"/></path>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}">'
            f'<g fill="none" stroke="{color}" stroke-width="1.25" stroke-linecap="round">{"".join(paths)}</g></svg>')
