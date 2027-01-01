"""Ready-made color schemes: every one has to end up readable, whatever the theme's author chose."""
import pytest

from engine import bi, schemes
from engine.config import load_app, repo_root
from engine.schemes import NAMES, NEUTRAL, complete, contrast, from_theme, mix, parse, to_hex

# Three real shapes: plain gray, a pale brand color with small text as dark as body text, and low contrast in hsl.
PLAIN = {"background": "oklch(0.99 0 0)", "foreground": "oklch(0 0 0)", "card": "oklch(1 0 0)", "muted": "oklch(0.97 0 0)",
         "muted-foreground": "oklch(0.44 0 0)", "primary": "oklch(0 0 0)", "accent": "oklch(0.94 0 0)", "chart-1": "oklch(0.81 0.17 75.35)"}
PALE = {**PLAIN, "primary": "#72e3ad", "muted-foreground": "#101010"}
FAINT = {**PLAIN, "foreground": "hsl(220 10% 45%)", "muted-foreground": "hsl(220 10% 75%)", "primary": "hsl(50 100% 80%)"}


@pytest.mark.parametrize("theme", [PLAIN, PALE, FAINT])
def test_text_is_readable_in_every_scheme(theme):
    dark = {**theme, "background": "#0a0a0a", "card": "#171717", "muted": "#262626", "foreground": "#eeeeee"}
    brand = from_theme({"cssVars": {"theme": {"font-sans": "Outfit, sans-serif", "radius": "0.5rem"}, "light": theme, "dark": dark}})
    for mode in ("light", "dark"):
        colors = {name: parse(value) for name, value in brand[mode].items()}
        assert set(colors) == set(NAMES)
        for ink in ("text", "soft", "muted", "faint", "brick", "ahead"):
            for ground in ("page", "tile"):
                assert contrast(colors[ink], colors[ground]) >= 4.5, (mode, ink, ground)
        for ink, ground in (("on-button", "button"), ("on-mark", "mark"), ("text", "hot")):
            assert contrast(colors[ink], colors[ground]) >= 4.5, (mode, ink, ground)
        assert contrast(parse("#fff"), colors["sky"]) >= 4.5
        assert contrast(colors["soft"], colors["tile"]) >= contrast(colors["muted"], colors["tile"])


def test_colors_are_read_in_all_three_ways():
    assert to_hex(parse("oklch(1 0 0)")) == to_hex(parse("hsl(0 0% 100%)")) == to_hex(parse("#fff")) == "#ffffff"
    assert to_hex(parse("oklch(0.628 0.2577 29.23)")) == "#ff0000"
    with pytest.raises(ValueError):
        parse("papayawhip")


def test_a_demo_without_colors_gets_the_neutral_scheme():
    assert complete({}) == NEUTRAL and complete({"light": {"page": "#123456"}})["light"]["page"] == "#123456"
    assert set(NEUTRAL["light"]) == set(NEUTRAL["dark"]) == set(NAMES)


ON_THE_KIT = sorted(path.parent.name for path in (repo_root() / "apps").glob("*/board.py") if not path.parent.name.startswith("zz_"))


@pytest.mark.parametrize("brand", [{}, *(load_app(name).brand for name in ON_THE_KIT)], ids=["neutral", *ON_THE_KIT])
def test_what_is_written_on_a_color_can_be_read(brand):
    theme = bi._theme(brand)
    for mode, colors in complete(brand).items():
        for ink, ground in (("on-button", "button"), ("on-mark", "mark"), ("text", "hot"), ("muted", "tile"), ("muted", "page")):
            assert contrast(parse(colors[ink]), parse(colors[ground])) >= 4.5, (mode, ink, ground)
        assert contrast(parse(theme[mode]["on-scene"]), parse(colors["sky"])) >= 4.5, "the headline is written on this"
    if theme["bar"]:
        assert contrast(parse(theme["on_bar"]), parse(theme["bar"])) >= 4.5


@pytest.mark.parametrize("brand", [{}, *(load_app(name).brand for name in ON_THE_KIT)], ids=["neutral", *ON_THE_KIT])
def test_a_demo_only_names_colors_the_kit_uses(brand):
    extra = {name for mode in ("light", "dark") for name in brand.get(mode, {})} - set(NAMES)
    assert not extra, f"The kit draws nothing in these colors, so take them out of brand: {', '.join(sorted(extra))}"


@pytest.mark.parametrize("tile, ink", [("#ffffff", "#111111"), ("#1c1b1a", "#fcfaf7"), ("#f8f4ee", "#4a3b33"), ("#ffffff", "#5a5a5a")])
def test_glass_is_readable_over_the_lightest_and_the_darkest_content(tile, ink):
    share = schemes.glass(parse(tile), parse(ink))
    assert 0.66 <= share <= 1
    for behind in ("#ffffff", "#000000"):
        assert contrast(parse(ink), mix(parse(tile), parse(behind), share)) >= 4.5 or share == 1


def test_a_system_font_name_is_never_asked_of_google():
    brand = from_theme({"cssVars": {"theme": {"font-sans": "ui-sans-serif, system-ui"}, "light": PLAIN, "dark": PLAIN}})
    assert brand["heading_font"] == "Archivo"


@pytest.mark.parametrize("name", ["../x", "https://evil", "a b", ""])
def test_only_plain_names_are_fetched(name):
    with pytest.raises(ValueError):
        schemes.fetch(f"themes/{name} ")


def test_the_list_says_what_each_scheme_looks_like():
    item = {"name": "plain-gray", "cssVars": {"theme": {"font-sans": "Outfit, sans-serif"}, "light": PALE, "dark": {**PALE, "background": "#0a0a0a", "card": "#171717", "foreground": "#eeeeee"}}}
    line = schemes.describe(item)
    assert line.startswith("plain-gray") and "#72e3ad" in line and "Outfit" in line
