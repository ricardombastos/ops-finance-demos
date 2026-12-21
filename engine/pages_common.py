"""Screens every demo gets for free: this week's flags, the Slack preview, and how it works."""
from __future__ import annotations

import json
from html import escape

import plotly.graph_objects as go
import streamlit as st
import yaml

from engine import monitor as monitor_data
from engine import ui
from engine.config import app_dir, repo_root
from engine.cycle import run_cycle
from engine.rules import fmt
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


def short_label(rule) -> str:
    """Sidebar name for a tracked metric: the label without its bracketed detail."""
    return rule.label.split(" (")[0]


def _topline(ctx: Ctx) -> None:
    as_of = ctx.cfg.as_of
    moved = len(ctx.overrides)
    parts = [f"Last run {as_of:%b} {as_of.day}, {as_of.year}", f"{len(ctx.tracked)} series checked",
             f"{ctx.result.source_name}, fictional"]
    if moved:
        parts.append(f"{moved} limit{'s' if moved != 1 else ''} moved")
    ui.html(f'<div class="fd-topline">{ui.badge_html(parts)}</div>')


def _counts(tracked: list) -> tuple[int, int, int]:
    now = sum(item.status == "now" for item in tracked)
    ahead = sum(item.status == "forecast" for item in tracked)
    return now, ahead, len(tracked) - now - ahead


def monitor(ctx: Ctx) -> None:
    """One view of everything the agent watches: what is tracked, what fired, what it did."""
    _topline(ctx)
    ui.page_header("Monitor", "Every limit the agent checks, what it flagged, and what it did about it.")
    view = st.segmented_control("View", ["Summary", "Runs", "Agent activity"], default="Summary",
                                label_visibility="collapsed", key="monitor-view") or "Summary"
    if view == "Runs":
        _runs(ctx)
    elif view == "Agent activity":
        _activity(ctx)
    else:
        _summary(ctx)


def _summary(ctx: Ctx) -> None:
    now, ahead, inside = _counts(ctx.tracked)
    ui.tiles([
        ("Series tracked", len(ctx.tracked), f"{len(ctx.rules)} rules"),
        ("Past limit", now, "Needs action now", "now"),
        ("At this rate", ahead, "Will reach a limit", "forecast"),
        ("Within limit", inside, "No action", "ok"),
    ])
    ui.section("Needs attention", ui.headline(ctx.result.flags))
    ui.flag_rows(ctx.result.flags, ctx.result.explanations)
    ui.section("Everything tracked", "Worst first")
    ui.html(ui.tracked_table_html(ctx.tracked))
    ui.note("Illustrative data. Dashed line is the limit. Room is how far the latest value is from its limit.")


def _runs(ctx: Ctx) -> None:
    runs = monitor_data.run_history(ctx.rules, ctx.source, ctx.app, ctx.cfg.as_of, ctx.overrides)
    latest = runs[-1]
    ui.tiles([
        ("Runs shown", len(runs), "One per month"),
        ("Flags, latest run", latest.now + latest.forecast, f"{latest.now} past limit, {latest.forecast} at this rate"),
        ("New since the run before", len(latest.new), "First time flagged"),
        ("Cleared since the run before", len(latest.cleared), "Back within limit"),
    ])
    ui.section("Flags per run")
    labels = [f"{run.as_of:%b} {run.as_of.day}" for run in runs]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=labels, y=[run.now for run in runs], name="Past limit", marker={"color": ui.COLORS["brick"]}))
    fig.add_trace(go.Bar(x=labels, y=[run.forecast for run in runs], name="At this rate",
                         marker={"color": ui.COLORS["accent"]}))
    ui.style_fig(fig, height=240)
    fig.update_layout(barmode="stack")
    fig.update_xaxes(type="category", tickformat=None, nticks=len(runs))
    fig.update_yaxes(dtick=1, rangemode="tozero")
    ui.show_fig(fig, key="runs-chart")
    ui.section("Run log", "Newest first")
    ui.html(ui.runs_table_html(runs))
    ui.note("The same rules replayed on each earlier month of the data, so you can see when each flag first fired.")


def _activity(ctx: Ctx) -> None:
    ui.section("Latest run", "Runs on a schedule with no one watching")
    result = ctx.result
    if st.button("Run again", type="primary"):
        result = run_cycle(ctx.app, source=ctx.source, overrides=ctx.overrides)
        st.toast(f"Run finished: {len(result.flags)} flags")
    ui.html(ui.log_html(monitor_data.activity(result, ctx.tracked, ctx.rules, ctx.cfg)))
    ui.note("Explanations are a template, or text Claude wrote from the flagged rows. Any figure the engine did "
            "not produce is rejected. The Slack preview shows the drafted messages.")


def metric_page(rule):
    """A page for one tracked metric: every item under the rule, its trend, limit and pace."""

    def render(ctx: Ctx) -> None:
        items = [item for item in ctx.tracked if item.rule_id == rule.id]
        flags = [flag for flag in ctx.result.flags if flag.rule_id == rule.id]
        _topline(ctx)
        base = fmt(rule.limit_for("", ctx.overrides), rule.unit)
        side = "under" if rule.op == ">" else "over"
        ui.page_header(rule.label, f"Keep each {(rule.entity_label or 'item').lower()} {side} {base}. "
                                   f"Owner {rule.owner}.")
        if not items:
            ui.html('<div class="fd-empty">No data for this metric yet.</div>')
            return
        now, ahead, inside = _counts(items)
        closest = min(items, key=lambda item: item.headroom)
        ui.tiles([
            (f"{rule.entity_label or 'Item'}s tracked", len(items), "Checked every run"),
            ("Past limit", now, "Needs action now", "now"),
            ("At this rate", ahead, "Will reach the limit", "forecast"),
            ("Closest to its limit", closest.entity, ui.room_text(closest.headroom)),
        ])

        ui.section("Trend", "Dashed line is the limit, dotted line is the current pace")
        fig = go.Figure()
        quiet_shown = False
        for item in sorted(items, key=lambda item: -monitor_data.STATUS_ORDER[item.status]):
            dates = [day for day, _ in item.history]
            values = [value for _, value in item.history]
            if item.status == "ok":
                fig.add_trace(go.Scatter(x=dates, y=values, mode="lines", name="Within limit", legendgroup="ok",
                                         showlegend=not quiet_shown, line={"color": ui.COLORS["baseline"], "width": 1.25},
                                         hovertemplate=f"{item.entity}: %{{y}}<extra></extra>"))
                quiet_shown = True
                continue
            color = ui.COLORS["brick"] if item.status == "now" else ui.COLORS["accent"]
            fig.add_trace(go.Scatter(x=dates, y=values, mode="lines+markers", name=item.entity,
                                     line={"color": color, "width": 2}, marker={"size": 5}))
            if item.status == "forecast" and item.date_expected:
                fig.add_trace(go.Scatter(x=[dates[-1], item.date_expected], y=[values[-1], item.limit], mode="lines",
                                         showlegend=False, hoverinfo="skip",
                                         line={"color": color, "width": 2, "dash": "dot"}))
        for limit in sorted({item.limit for item in items if item.status != "ok"} or {items[0].limit}):
            fig.add_hline(y=limit, line={"color": ui.COLORS["muted"], "width": 1, "dash": "dash"})
        ui.style_fig(fig, height=320, unit=rule.unit)
        fig.update_layout(hovermode="closest")
        ui.show_fig(fig, key=f"metric-{rule.id}")

        if flags:
            ui.section("Flags on this metric")
            ui.flag_rows(flags, ctx.result.explanations)
        ui.section(f"By {(rule.entity_label or 'item').lower()}", "Worst first")
        ui.html(ui.tracked_table_html(items, show_metric=False))
        ui.note(f"Suggested when flagged: {rule.action}.")

    return render


def slack(ctx: Ctx) -> None:
    _topline(ctx)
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
    result = ctx.result
    ui.section("One run does everything", "It can run on a schedule with no one watching")
    steps = "".join(
        f'<div><div class="fd-step-n">Step {index}</div><div class="fd-step-t">{escape(title)}</div>'
        f'<div class="fd-fig-sub">{escape(detail)}</div>'
        f'<div class="fd-fig-value ink-modeled">{_ms(result.timings[key])}</div></div>'
        for index, (key, title, detail) in enumerate(STEPS, start=1)
    )
    ui.html(f'<div class="fd-steps">{steps}</div>')
    ui.note("The Data source button in the sidebar switches to your own CSVs or shows the Snowflake setup.")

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


def how_it_works(ctx: Ctx) -> None:
    _business(ctx)
    _automation(ctx)
    _about(ctx)
