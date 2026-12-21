"""Corgi demo. Run: streamlit run apps/corgi/app.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from apps.corgi import pages  # noqa: E402
from engine.shell import page, run_app  # noqa: E402

# Monitor, one page per tracked metric, Slack and How it works come from the engine.
run_app("corgi", [
    page("portfolio", "Portfolio", pages.portfolio, "pie_chart"),
    page("newline", "New line", pages.newline, "add_circle"),
])

# Build marker: change this line when only engine/ changed, so the hosted app restarts. 2026-12-21b
