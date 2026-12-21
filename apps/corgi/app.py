"""Corgi demo. Run: streamlit run apps/corgi/app.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from apps.corgi import pages  # noqa: E402
from engine import pages_common as common  # noqa: E402
from engine.shell import page, run_app  # noqa: E402

run_app("corgi", {
    "This week": [
        page("overview", "Overview", pages.overview),
        page("flags", "Flags", common.flags),
        page("slack", "Slack preview", common.slack),
    ],
    "Explore": [
        page("growth", "Growth and mix", pages.growth),
        page("claims", "Claims development", pages.claims),
        page("newline", "New-line evaluation", pages.newline),
    ],
    "How it works": [
        page("automation", "Data and automation", common.automation),
        page("business", "How this business works", common.business),
        page("about", "About", common.about),
    ],
})
