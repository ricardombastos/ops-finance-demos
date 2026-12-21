"""The frame every demo shares: page setup, sidebar, data source switch, limits, one cycle per run.

A demo's app.py only lists its pages:

    run_app("corgi", {"This week": [page("overview", "Overview", pages.overview), ...]})
"""
from __future__ import annotations

import io
import os
import zipfile
from dataclasses import dataclass, field
from typing import Callable

import pandas as pd
import streamlit as st

from engine import monitor, ui
from engine.config import AppConfig, load_app
from engine.cycle import CycleResult, run_cycle
from engine.registry import sample_source
from engine.rules import Rule, load_rules
from engine.sources import CsvUpload, DataSource, SampleDuckDB, SchemaError

SOURCES = ["Sample data", "CSV upload", "Snowflake"]
SNOWFLAKE_SNIPPET = """# .streamlit/secrets.toml
[connections.snowflake]
account = "your_account"
user = "service_user"
private_key_file = "rsa_key.p8"
warehouse = "ANALYTICS_WH"
database = "FINANCE"
schema = "MART"
"""


@dataclass
class Ctx:
    app: str
    cfg: AppConfig
    source: DataSource
    rules: list[Rule]
    overrides: dict[str, float]
    result: CycleResult
    tracked: list = field(default_factory=list)


@dataclass(frozen=True)
class PageDef:
    key: str
    title: str
    render: Callable[[Ctx], None]


def page(key: str, title: str, render: Callable[[Ctx], None]) -> PageDef:
    return PageDef(key, title, render)


@st.cache_data(show_spinner=False)
def _sample_tables(app: str) -> dict[str, pd.DataFrame]:
    return sample_source(app).tables


def _sample(app: str) -> SampleDuckDB:
    return SampleDuckDB(_sample_tables(app))


def _template_zip(app: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for table, frame in _sample_tables(app).items():
            archive.writestr(f"{table}.csv", frame.to_csv(index=False))
    return buffer.getvalue()


def _pick_source(app: str, cfg: AppConfig) -> DataSource:
    choice = st.radio("Read from", SOURCES, key="fd-source", horizontal=True)
    if choice == "CSV upload":
        st.caption("One CSV per table, named like the table: " + ", ".join(f"{t}.csv" for t in cfg.tables))
        st.download_button("Download the sample tables", _template_zip(app), f"{app}-sample-tables.zip",
                           "application/zip", key="fd-template")
        uploads = st.file_uploader("CSV files", type="csv", accept_multiple_files=True,
                                   label_visibility="collapsed", key="fd-upload")
        if uploads:
            files = {upload.name.rsplit(".", 1)[0]: upload.getvalue() for upload in uploads}
            try:
                return CsvUpload(files, cfg.tables, reference=_sample_tables(app))
            except SchemaError as error:
                st.error(f"{error}. Showing the sample data instead.")
    elif choice == "Snowflake":
        st.caption("SQL written for Snowflake, tested on DuckDB. Not connected in this demo.")
        st.code(SNOWFLAKE_SNIPPET, language="toml")
        st.caption("With these secrets set, the same SQL files run through st.connection(\"snowflake\").")
    return _sample(app)


def _limit_widget(rule: Rule) -> float | None:
    """A slider that starts exactly on the rule's limit. Returns the new limit, or None if untouched."""
    key = f"fd-limit-{rule.id}"
    scale, step, fmt_spec = {
        "pct": (100.0, 0.5, "%.1f%%"),
        "ratio": (1.0, 0.05, "%.2fx"),
    }.get(rule.unit, (1.0, None, None))
    start = rule.threshold * scale
    top = max(abs(start) * 2, 1.0)
    if step is None:
        step = 10.0 ** (len(str(int(top))) - 3)  # about a hundred steps across the range
        fmt_spec = "%.0f" if step >= 1 else f"%.{len(str(step).split('.')[-1])}f"
    value = st.slider(rule.label, 0.0, float(top), float(start), float(step), format=fmt_spec, key=key)
    return None if abs(value - start) < 1e-9 else value / scale


def _pick_limits(rules: list[Rule]) -> dict[str, float]:
    overrides: dict[str, float] = {}
    st.caption("Move a limit and every flag, chart and Slack message is recomputed. "
               "Where a rule has its own limit per item, each one moves by the same amount.")
    for rule in rules:
        value = _limit_widget(rule)
        if value is not None:
            overrides[rule.id] = value
    return overrides


def run_app(app: str, pages: list[PageDef] | None = None) -> None:
    """Every demo gets Monitor, one page per tracked metric, Slack and How it works.
    `pages` are the screens only this business needs; they sit under Workspace."""
    from engine import pages_common as common  # here to avoid a circular import

    cfg = load_app(app)
    st.set_page_config(page_title=cfg.display_title, layout="wide", initial_sidebar_state="auto")
    ui.set_brand(cfg.brand)
    ui.apply_theme()

    rules = load_rules(app)
    with st.sidebar:
        ui.html(f'<div class="fd-side-brand">{cfg.display_title.split(":")[0]}</div>'
                f'<div class="fd-side-sub">{cfg.bot_name}. Fictional data.</div>')
        with st.popover("Limits", width="stretch"):
            overrides = _pick_limits(rules)
        with st.popover("Data source", width="stretch"):
            source = _pick_source(app, cfg)
    try:
        result = run_cycle(app, source=source, overrides=overrides)
        tracked = monitor.tracked_series(rules, source, app, cfg.as_of, overrides, flags=result.flags)
    except Exception as error:  # an uploaded file that passes the schema check but breaks a query
        st.error("The uploaded tables loaded, but the metrics could not be computed from them "
                 f"({type(error).__name__}). Showing the sample data instead.")
        source = _sample(app)
        result = run_cycle(app, source=source, overrides=overrides)
        tracked = monitor.tracked_series(rules, source, app, cfg.as_of, overrides, flags=result.flags)
    ctx = Ctx(app, cfg, source, rules, overrides, result, tracked)

    sections: dict[str, list[PageDef]] = {
        "": [page("monitor", "Monitor", common.monitor)],
        "Tracked metrics": [
            page("m-" + rule.id.replace("_", "-"), common.short_label(rule), common.metric_page(rule)) for rule in rules
        ],
        "Workspace": [page("slack", "Slack preview", common.slack), *(pages or [])],
        "About": [page("how", "How it works", common.how_it_works)],
    }
    start = os.environ.get("FOUNDER_DEMO_PAGE", "")
    known = {definition.key for group in sections.values() for definition in group}
    default_key = start if start in known else "monitor"
    navigation = {
        title: [
            st.Page(_bind(definition, ctx), title=definition.title, url_path=definition.key,
                    default=definition.key == default_key)
            for definition in group
        ]
        for title, group in sections.items()
    }
    st.navigation(navigation, position="sidebar").run()


def _bind(definition: PageDef, ctx: Ctx) -> Callable[[], None]:
    def render() -> None:
        try:
            definition.render(ctx)
        except Exception as error:  # uploaded data that passes the checks but cannot fill this screen
            st.error(f"This screen could not be drawn from the current data ({type(error).__name__}). "
                     "Switch the data source back to sample data in the sidebar.")

    render.__name__ = f"page_{definition.key}"
    return render
