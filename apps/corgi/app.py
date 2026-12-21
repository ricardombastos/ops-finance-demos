"""Corgi demo. Run: streamlit run apps/corgi/app.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from apps.corgi import pages  # noqa: E402
from engine import pages_common as common  # noqa: E402
from engine.shell import page, run_app  # noqa: E402

run_app("corgi", [
    page("overview", "This week", pages.overview),
    page("slack", "Slack", common.slack),
    page("portfolio", "Portfolio", pages.portfolio),
    page("newline", "New line", pages.newline),
    page("how", "How it works", common.how_it_works),
])
