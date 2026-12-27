"""Pika's own part of the board: the budget table, the cost steps and the words around them."""
import pytest

from apps.pika import board
from apps.pika.growth import Channel, move_budget, move_verdict
from engine import bi


@pytest.fixture(scope="module")
def ctx():
    return bi.context("pika")


@pytest.fixture(scope="module")
def pages(ctx):
    return {page["key"]: page for page in bi.view_model(ctx, board.build(ctx))["pages"]}


def one(pages, page, kind):
    return next(item for item in pages[page]["blocks"] if item["kind"] == kind)


def test_pages_in_order(pages):
    assert list(pages) == ["overview", "explore", "budget", "test", "agent", "about"]


def test_every_cell_of_the_budget_table_is_the_real_calculation(ctx, pages):
    data = one(pages, "budget", "whatif")
    source, target, amounts, fades = (axis["options"] for axis in data["axes"])
    channels = {row.name: row for row in board.channels(ctx)[1]}
    size = len(target) * len(amounts) * len(fades)
    assert len(data["cells"]) == len(source) * size
    checked = 0
    for i, a in enumerate(source):
        for j, b in enumerate(target):
            for k in (0, len(amounts) // 2, len(amounts) - 1):
                for m in (0, len(fades) - 1):
                    cell = data["cells"][i * size + (j * len(amounts) + k) * len(fades) + m]
                    if a["value"] == b["value"]:
                        assert cell is None
                        continue
                    move = move_budget(channels[a["value"]], channels[b["value"]], amounts[k]["value"], fades[m]["value"])
                    value, low, high, call, payers = cell
                    assert [value, low, high, payers] == [round(move.revenue), round(move.low), round(move.high), round(move.payers, 1)]
                    assert data["calls"][call]["name"] == move_verdict(move)
                    checked += 1
    assert checked == 72


def test_the_default_move_is_worst_to_best_and_says_move_it(pages):
    data = one(pages, "budget", "whatif")
    index, stride = 0, len(data["cells"])
    picked = []
    for axis in data["axes"]:
        stride //= len(axis["options"])
        index += axis["default"] * stride
        picked.append(axis["options"][axis["default"]]["value"])
    assert picked[:2] == ["TikTok", "Google"] and data["calls"][data["cells"][index][3]]["name"] == "Move it"


@pytest.mark.parametrize("channel, cause", [("TikTok", "click_rate"), ("Creator launches", "signup_rate"), ("Google", None)])
def test_the_flow_names_the_planted_cause(channel, cause, pages, ctx):
    split = one(pages, "overview", "flow")["splits"][channel]["2026-11-30"]
    assert split["cause"] == cause
    assert sum(split["effects"].values()) == pytest.approx(split["after"] - split["before"], abs=0.02)


def test_the_headline_changes_with_the_reading(pages):
    words = one(pages, "overview", "hero")["headline"]
    assert words["reported"] == "{leader} looks best" and words["once"] == "{leader} earns the next dollar"


def test_meta_leads_only_as_reported(ctx):
    rows = board.channels(ctx)[1]
    assert max(rows, key=lambda row: row.reported_value).name == "Meta" and rows[0].name == "Google"


def test_one_channel_is_not_a_comparison():
    assert board.budget([Channel("Only", 100.0, 40.0, 900.0, 4, 40.0)], "November 2026") is None


def test_the_note_says_why_the_reports_are_wrong(pages):
    why = one(pages, "budget", "whatif")["why"]
    assert "Meta looks best in the reports at 0.44x" in why and "Counted once it returns 0.31x, and Google returns 0.42x" in why
