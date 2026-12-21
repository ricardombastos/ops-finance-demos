"""Screens every demo gets for free: flags, Slack preview, data and automation, business notes, about."""
from __future__ import annotations

import json
from html import escape

import streamlit as st
import yaml

from engine import ui
from engine.config import app_dir, repo_root
from engine.cycle import run_cycle
from engine.shell import Ctx
from engine.slack import render_preview
from engine.sources import list_sql

STEPS = [
    ("load", "Load data", "Sample tables, uploaded CSVs or Snowflake"),
    ("flags", "Rules and forecasts", "Every limit, now and at this rate"),
    ("explain", "Explain", "Two lines per flag, numbers checked"),
    ("slack", "Slack messages", "One message per flag, ready to send"),
]


def _ms(value: float) -> str:
    return "<1 ms" if value < 1 else f"{value:,.0f} ms"


def top_flags(ctx: Ctx, count: int = 3) -> None:
    """Compact tiles for the most urgent flags. Meant for an overview page."""
    flags = ctx.result.flags[:count]
    if not flags:
        ui.tile('<div class="fd-flag-text">Nothing is past a limit, and nothing is on pace to be.</div>')
        return
    for column, flag in zip(st.columns(len(flags)), flags):
        exp = ctx.result.explanations[flag.id]
        with column:
            ui.tile(
                '<div class="fd-flag-head">'
                f'{ui.badge(ui.SEVERITY_WORDS[flag.severity], ui.COLORS[flag.severity])}</div>'
                f'<div class="fd-flag-title">{escape(flag.entity)}</div>'
                f'<div class="fd-flag-text">{escape(exp.text.splitlines()[0])}</div>'
            )


def flags(ctx: Ctx) -> None:
    ui.page_header("Flags", "What is past its limit today, and what will be if nothing changes.")
    now = [flag for flag in ctx.result.flags if flag.kind == "now"]
    ahead = [flag for flag in ctx.result.flags if flag.kind == "forecast"]
    if not ctx.result.flags:
        ui.tile('<div class="fd-flag-text">Nothing is past a limit, and nothing is on pace to be.</div>')
        return
    if now:
        st.header("Past the limit now")
        for flag in now:
            ui.flag_row(flag, ctx.result.explanations[flag.id])
    if ahead:
        st.header("At this rate")
        ui.note("A straight line through the last six periods, extended forward. The date is when that line "
                "meets the limit.")
        for flag in ahead:
            ui.flag_row(flag, ctx.result.explanations[flag.id])


def slack(ctx: Ctx) -> None:
    ui.page_header("Slack preview", f"What the team would see in {ctx.cfg.channel} after each cycle. "
                                    "This is a preview: nothing is sent.")
    statuses = st.session_state.setdefault("fd-slack-status", {})
    live = {flag.id for flag in ctx.result.flags}
    shown = {flag_id: status for flag_id, status in statuses.items() if flag_id in live}
    st.html(render_preview(ctx.result.payloads, ctx.cfg.bot_name, statuses=shown))

    if ctx.result.flags:
        st.header("Try the buttons")
        for flag in ctx.result.flags[:10]:
            name, approve, reassign, snooze, reset = st.columns([4, 1, 1, 1, 1])
            name.markdown(f"**{flag.entity}** · {flag.label}")
            if approve.button("Approve", key=f"a-{flag.id}"):
                statuses[flag.id] = f"Approved. {flag.owner} notified."
                st.rerun()
            if reassign.button("Reassign", key=f"r-{flag.id}"):
                statuses[flag.id] = "Reassigned to @finance-lead."
                st.rerun()
            if snooze.button("Snooze", key=f"s-{flag.id}"):
                statuses[flag.id] = "Snoozed for 7 days."
                st.rerun()
            if flag.id in statuses and reset.button("Undo", key=f"u-{flag.id}"):
                del statuses[flag.id]
                st.rerun()
    with st.expander("View payload JSON"):
        st.code(json.dumps(ctx.result.payloads, indent=2), language="json")


def automation(ctx: Ctx) -> None:
    ui.page_header("Data and automation", "One cycle does everything on the other screens. It can run on a "
                                          "schedule with no one watching.")
    result = ctx.result
    if st.button("Run cycle", type="primary"):
        result = run_cycle(ctx.app, source=ctx.source, overrides=ctx.overrides)
        st.toast(f"Cycle finished: {len(result.flags)} flags")
    tiles = "".join(
        f'<div class="fd-tile"><div class="fd-step-n">Step {index}</div><div class="fd-step-t">{escape(title)}</div>'
        f'<div class="fd-note">{escape(detail)}</div>'
        f'<div class="fd-fig-value small">{_ms(result.timings[key])}</div></div>'
        for index, (key, title, detail) in enumerate(STEPS, start=1)
    )
    ui.html(f'<div class="fd-steps">{tiles}</div>')
    ui.note(f"Reading from: {result.source_name}. {len(result.flags)} flags, {len(result.payloads)} Slack messages.")

    st.header("Where the data comes from")
    st.markdown(
        "- **Sample data**: fictional tables built in code, loaded into DuckDB.\n"
        "- **CSV upload**: your own tables, checked against the schema, with a clear error if a column is missing.\n"
        "- **Snowflake**: the same SQL files through `st.connection(\"snowflake\")`. "
        "SQL written for Snowflake, tested on DuckDB."
    )
    st.header("Metrics as SQL")
    ui.note("Each rule points at one of these queries. A new metric is a new file, not new code.")
    for name, sql in list_sql(ctx.app).items():
        with st.expander(f"{name}.sql"):
            st.code(sql, language="sql")
    st.header("Rules")
    st.code((app_dir(ctx.app) / "rules.yaml").read_text(encoding="utf-8"), language="yaml")
    st.header("Schedule")
    st.markdown(f"Headless run: `python -m engine.cycle --app {ctx.app}`. It writes the flags and the Slack "
                "messages as JSON, so a scheduler can post them.")
    workflow = repo_root() / ".github" / "workflows" / "run-cycle-example.yml"
    if workflow.exists():
        with st.expander("Example scheduled job (GitHub Actions)"):
            st.code(workflow.read_text(encoding="utf-8"), language="yaml")


def business(ctx: Ctx) -> None:
    data = yaml.safe_load((app_dir(ctx.app) / "business.yaml").read_text(encoding="utf-8"))
    ui.page_header("How this business works", data.get("intro", ""))
    for group in data.get("groups", []):
        st.header(group["title"])
        for item in group["items"]:
            kind = "Fact" if item["kind"] == "fact" else "Inference"
            source = ""
            if item.get("url"):
                source = (f'<a href="{escape(item["url"])}" target="_blank" rel="noopener">{escape(item["source"])}</a>'
                          f' · {escape(str(item.get("date", "")))}')
            elif item.get("source"):
                source = escape(item["source"])
            used = f'In this demo: {escape(item["used_for"])}' if item.get("used_for") else ""
            ui.tile(
                f'<div class="fd-flag-head">{ui.badge(kind)}'
                f'<span class="fd-flag-title">{escape(item["driver"])}</span></div>'
                f'<div class="fd-flag-text">{escape(item["text"])}</div>'
                f'<div class="fd-flag-meta">{used}{"<br>" if used and source else ""}{source}</div>'
            )
    ui.html(f'<div class="fd-sub" style="margin-top:1rem">{escape(data.get("closing", "All numbers in this app are fictional."))}</div>')


def about(ctx: Ctx) -> None:
    ui.page_header("About", ctx.cfg.about)
    links = " · ".join(
        f'<a href="{escape(url)}" target="_blank" rel="noopener">{escape(name)}</a>'
        for name, url in ctx.cfg.links.items() if url
    )
    if links:
        ui.tile(f'<div class="fd-flag-text">{links}</div>')
    st.header("How this is built")
    st.markdown(
        "- **Data**: fictional, shaped by public research on how the business works. Sources are on the "
        "previous screen.\n"
        "- **Metrics**: plain SQL files, written for Snowflake and tested on DuckDB.\n"
        "- **Flags**: limits in a config file, checked now and projected forward.\n"
        "- **Explanations**: a template, or text Claude wrote from the flagged rows. Any figure the engine "
        "did not produce is rejected.\n"
        "- **Slack**: real Block Kit payloads, shown as a preview. Nothing is sent.\n"
        "- **App**: Python and Streamlit."
    )
