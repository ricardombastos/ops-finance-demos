"""Screens every demo gets for free: this week's flags, the Slack preview, and how it works."""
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
    ("load", "Load data", "Sample tables, CSVs or Snowflake"),
    ("flags", "Check limits", "Now, and at this rate"),
    ("explain", "Explain", "Two lines per flag, numbers checked"),
    ("slack", "Write messages", "One Slack message per flag"),
]


def _ms(value: float) -> str:
    return "<1 ms" if value < 1 else f"{value:,.0f} ms"


def this_week(ctx: Ctx) -> None:
    """The answer first: one sentence, then the flags as rows."""
    as_of = ctx.cfg.as_of
    ui.html(f'<div class="fd-eyebrow">Week of {as_of:%b} {as_of.day}</div>'
            f'<div class="fd-headline">{escape(ui.headline(ctx.result.flags))}</div>')
    ui.flag_rows(ctx.result.flags, ctx.result.explanations)


def slack(ctx: Ctx) -> None:
    ui.page_header("Slack preview", f"What {ctx.cfg.channel} would get after each run. Nothing is sent.")
    statuses = st.session_state.setdefault("fd-slack-status", {})
    live = {flag.id for flag in ctx.result.flags}
    shown = {flag_id: status for flag_id, status in statuses.items() if flag_id in live}
    st.html(render_preview(ctx.result.payloads, ctx.cfg.bot_name, statuses=shown))

    if ctx.result.flags:
        ui.section("Try the buttons", "They change this preview only")
        for flag in ctx.result.flags[:6]:
            with st.container(horizontal=True, vertical_alignment="center", gap="small"):
                st.markdown(f"**{flag.entity}**", width=220)
                if st.button("Approve", key=f"a-{flag.id}"):
                    statuses[flag.id] = f"Approved. {flag.owner} notified."
                    st.rerun()
                if st.button("Reassign", key=f"r-{flag.id}"):
                    statuses[flag.id] = "Reassigned to the next owner."
                    st.rerun()
                if st.button("Snooze", key=f"s-{flag.id}"):
                    statuses[flag.id] = "Snoozed for 7 days."
                    st.rerun()
                if flag.id in statuses and st.button("Undo", key=f"u-{flag.id}"):
                    del statuses[flag.id]
                    st.rerun()
    with st.expander("Message payload (Slack Block Kit JSON)"):
        st.code(json.dumps(ctx.result.payloads, indent=2), language="json")


def _business(ctx: Ctx) -> None:
    data = yaml.safe_load((app_dir(ctx.app) / "business.yaml").read_text(encoding="utf-8"))
    ui.page_header("How it works", data.get("intro", ""))
    for group in data.get("groups", []):
        ui.section(group["title"])
        rows = []
        for item in group["items"]:
            kind = "Fact" if item["kind"] == "fact" else "My inference"
            source = ""
            if item.get("url"):
                source = (f'<a href="{escape(item["url"])}" target="_blank" rel="noopener">{escape(item["source"])}</a>'
                          f', {escape(str(item.get("date", "")))}')
            elif item.get("source"):
                source = escape(item["source"])
            used = f'In this demo: {escape(item["used_for"])}' if item.get("used_for") else ""
            rows.append(
                f'<div class="fd-fact"><div class="fd-kind">{kind}</div><div>'
                f'<div class="fd-row-title">{escape(item["driver"])}</div>'
                f'<div class="fd-row-text">{escape(item["text"])}</div>'
                f'<div class="fd-row-meta">{used}{"<br>" if used and source else ""}{source}</div></div></div>'
            )
        ui.html("".join(rows))
    ui.html(f'<div class="fd-note" style="margin-top:12px">{escape(data.get("closing", "All numbers in this app are fictional."))}</div>')


def _automation(ctx: Ctx) -> None:
    ui.section("One run does everything", "It can run on a schedule with no one watching")
    result = ctx.result
    if st.button("Run again", type="primary"):
        result = run_cycle(ctx.app, source=ctx.source, overrides=ctx.overrides)
        st.toast(f"Run finished: {len(result.flags)} flags")
    steps = "".join(
        f'<div><div class="fd-step-n">Step {index}</div><div class="fd-step-t">{escape(title)}</div>'
        f'<div class="fd-fig-sub">{escape(detail)}</div>'
        f'<div class="fd-fig-value ink-modeled">{_ms(result.timings[key])}</div></div>'
        for index, (key, title, detail) in enumerate(STEPS, start=1)
    )
    ui.html(f'<div class="fd-steps">{steps}</div>')
    ui.note(f"Reading from {result.source_name.lower()}: {len(result.flags)} flags, {len(result.payloads)} Slack "
            "messages. The Data button at the top switches to your own CSVs or shows the Snowflake setup.")

    ui.section("Metrics are SQL files", "Written for Snowflake, tested on DuckDB")
    files = list_sql(ctx.app)
    with st.expander(f"Read the {len(files)} SQL files"):
        name = st.selectbox("File", list(files), format_func=lambda item: f"{item}.sql", label_visibility="collapsed")
        st.code(files[name], language="sql")
    ui.section("Limits are a config file")
    with st.expander("rules.yaml"):
        st.code((app_dir(ctx.app) / "rules.yaml").read_text(encoding="utf-8"), language="yaml")
    workflow = repo_root() / ".github" / "workflows" / "run-cycle-example.yml"
    if workflow.exists():
        with st.expander("Example scheduled job (GitHub Actions)"):
            st.code(workflow.read_text(encoding="utf-8"), language="yaml")
    ui.note(f"Headless run: python -m engine.cycle --app {ctx.app}")


def _about(ctx: Ctx) -> None:
    ui.section("About")
    links = " · ".join(
        f'<a href="{escape(url)}" target="_blank" rel="noopener">{escape(name)}</a>'
        for name, url in ctx.cfg.links.items() if url
    )
    ui.html(f'<div class="fd-row-text">{escape(ctx.cfg.about)}</div>'
            f'<div class="fd-row-text" style="margin-top:6px">{links}</div>')
    ui.note("Explanations are a template, or text Claude wrote from the flagged rows. Any figure the engine did "
            "not produce is rejected. Slack messages are real Block Kit payloads shown as a preview.")


def how_it_works(ctx: Ctx) -> None:
    _business(ctx)
    _automation(ctx)
    _about(ctx)
