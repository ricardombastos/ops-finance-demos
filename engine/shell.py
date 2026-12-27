"""The frame every demo shares: page setup, sidebar, data source switch, limits, one cycle per run.

A demo's app.py only lists its pages:

    run_app("corgi", {"This week": [page("overview", "Overview", pages.overview), ...]})
"""
from __future__ import annotations

import io
import os
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import pandas as pd
import streamlit as st

from engine import monitor, ui
from engine.config import AppConfig, app_dir, load_app, repo_root
from engine.cycle import CycleResult, run_cycle
from engine.registry import sample_source
from engine.rules import Rule, fmt, load_rules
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
    problem: str = ""  # why an upload was not used


@dataclass(frozen=True)
class PageDef:
    key: str
    title: str
    render: Callable[[Ctx], None]
    icon: str | None = None


def page(key: str, title: str, render: Callable[[Ctx], None], icon: str | None = None) -> PageDef:
    """icon: a Material Symbols name, for example "pie_chart"."""
    return PageDef(key, title, render, icon)


# ---------- kept between clicks ----------
# The sample data never changes while the app runs, so its queries and results are worked out once and
# shared. Every saved result carries the version of the files behind it, so an update starts fresh.

def _source_files(app: str) -> list[Path]:
    folders = [repo_root() / "engine", app_dir(app), repo_root() / "sql" / app]
    return [path for folder in folders for path in folder.glob("*") if path.suffix in {".py", ".yaml", ".sql", ".json", ".css", ".svg", ".webp"}]


def _version(app: str) -> float:
    return max(path.stat().st_mtime for path in _source_files(app))


@st.cache_resource(show_spinner=False, max_entries=4)
def _setup(app: str, version: float) -> tuple[AppConfig, list[Rule]]:
    return load_app(app), load_rules(app)


@st.cache_resource(show_spinner=False, max_entries=4)
def _database(app: str, version: float) -> SampleDuckDB:
    return sample_source(app)


@st.cache_data(show_spinner=False, max_entries=200)
def _answer(app: str, version: float, sql: str) -> pd.DataFrame:
    return _database(app, version).query(sql)


class SavedSample:
    """The sample data, asking the database each question only once."""

    name = "Sample data"

    def __init__(self, app: str):
        self._app, self._version = app, _version(app)

    @property
    def tables(self) -> dict[str, pd.DataFrame]:
        return _database(self._app, self._version).tables

    def query(self, sql: str) -> pd.DataFrame:
        return _answer(self._app, self._version, sql)


@st.cache_data(show_spinner=False, max_entries=100)
def _cycle(app: str, version: float, limits: tuple) -> tuple[CycleResult, list]:
    return _work_out(app, SavedSample(app), dict(limits))


@st.cache_data(show_spinner=False, max_entries=50)
def _history(app: str, version: float, limits: tuple) -> list:
    cfg, rules = _setup(app, version)
    return monitor.run_history(rules, SavedSample(app), app, cfg.as_of, dict(limits))


def _work_out(app: str, source: DataSource, overrides: dict[str, float]) -> tuple[CycleResult, list]:
    cfg, rules = _setup(app, _version(app))
    result = run_cycle(app, source=source, overrides=overrides)
    return result, monitor.tracked_series(rules, source, app, cfg.as_of, overrides, flags=result.flags)


def _results(app: str, source: DataSource, overrides: dict[str, float]) -> tuple[CycleResult, list]:
    if isinstance(source, SavedSample):
        return _cycle(app, _version(app), tuple(sorted(overrides.items())))
    return _work_out(app, source, overrides)


def history(ctx: "Ctx") -> list:
    if isinstance(ctx.source, SavedSample):
        return _history(ctx.app, _version(ctx.app), tuple(sorted(ctx.overrides.items())))
    return monitor.run_history(ctx.rules, ctx.source, ctx.app, ctx.cfg.as_of, ctx.overrides)


def run_again(ctx: "Ctx") -> CycleResult:
    """A real run: it skips everything saved, so its timings are true."""
    source = _database(ctx.app, _version(ctx.app)) if isinstance(ctx.source, SavedSample) else ctx.source
    return run_cycle(ctx.app, source=source, overrides=ctx.overrides)


def _sample(app: str) -> SavedSample:
    return SavedSample(app)


def _template_zip(app: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for table, frame in _sample(app).tables.items():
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
                return CsvUpload(files, cfg.tables, reference=_sample(app).tables)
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
    scale, step = {"pct": (100.0, 0.5), "ratio": (1.0, 0.05)}.get(rule.unit, (1.0, None))
    start = rule.threshold * scale
    top = max(abs(start) * 2, 1.0)
    if step is None:
        step = 10.0 ** (len(str(int(top))) - 3)  # about a hundred steps across the range
    value = ui.slider(common_label(rule), 0.0, float(top), float(start), float(step), key=key,
                      show=lambda chosen: fmt(chosen / scale, rule.unit))
    return None if abs(value - start) < 1e-9 else value / scale


def common_label(rule: Rule) -> str:
    return rule.label.split(" (")[0]


def _pick_limits(rules: list[Rule]) -> dict[str, float]:
    overrides: dict[str, float] = {}
    for rule in rules:
        value = _limit_widget(rule)
        if value is not None:
            overrides[rule.id] = value
    return overrides


def page_brand(cfg: AppConfig) -> dict:
    """The demo's look. A page that does not name the company does not show its mascot either."""
    named = cfg.names_company
    return {key: value for key, value in cfg.brand.items() if named or not key.startswith("mascot")}


def run_app(app: str, pages: list[PageDef] | None = None) -> None:
    """Every demo gets Monitor, one page per tracked metric, Slack and How it works.
    `pages` are the screens only this business needs; they sit under Workspace."""
    from engine import pages_common as common  # here to avoid a circular import

    cfg, rules = _setup(app, _version(app))
    st.set_page_config(page_title=cfg.display_title, layout="wide", initial_sidebar_state="auto")
    ui.set_brand(page_brand(cfg))
    ui.apply_theme()

    with st.sidebar:
        ui.html(f'<div class="fd-side-brand">{cfg.display_title.split(":")[0]}</div>'
                '<div class="fd-side-sub">Fictional data</div>')
        with st.popover("Limits", icon=":material/tune:", width="stretch"):
            overrides = _pick_limits(rules)
        with st.popover("Data", icon=":material/database:", width="stretch"):
            source = _pick_source(app, cfg)
        st.toggle("Dark", key="fd-dark")
    try:
        result, tracked = _results(app, source, overrides)
    except Exception as error:  # an uploaded file that passes the schema check but breaks a query
        st.error("The uploaded tables loaded, but the metrics could not be computed from them "
                 f"({type(error).__name__}). Showing the sample data instead.")
        source = _sample(app)
        result, tracked = _results(app, source, overrides)
    ctx = Ctx(app, cfg, source, rules, overrides, result, tracked)

    sections: dict[str, list[PageDef]] = {
        "": [page("monitor", "Monitor", common.monitor, "monitoring")],
        "Metrics": [
            page("m-" + rule.id.replace("_", "-"), common.short_label(rule), common.metric_page(rule), "show_chart")
            for rule in rules
        ],
        "Tools": [page("slack", "Slack", common.slack, "chat"), *(pages or []),
                  page("how", "How it works", common.how_it_works, "info")],
    }
    start = os.environ.get("FOUNDER_DEMO_PAGE", "")
    known = {definition.key for group in sections.values() for definition in group}
    default_key = start if start in known else "monitor"
    navigation = {
        title: [
            st.Page(_bind(definition, ctx), title=definition.title, url_path=definition.key,
                    icon=f":material/{definition.icon}:" if definition.icon else None,
                    default=definition.key == default_key)
            for definition in group
        ]
        for title, group in sections.items()
    }
    st.navigation(navigation, position="sidebar").run()


def _bind(definition: PageDef, ctx: Ctx) -> Callable[[], None]:
    def body() -> None:
        try:
            definition.render(ctx)
        except Exception as error:  # uploaded data that passes the checks but cannot fill this screen
            st.error(f"This screen could not be drawn from the current data ({type(error).__name__}). "
                     "Switch the data source back to sample data in the sidebar.")

    body.__qualname__ = f"body_{definition.key}"

    def render() -> None:
        st.fragment(body)()  # a control on the page reruns the page, not the sidebar, rules and styles

    render.__name__ = f"page_{definition.key}"
    return render
