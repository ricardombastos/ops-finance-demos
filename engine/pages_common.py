"""Screens every demo gets for free: this week's flags, the Slack preview, and how it works."""
from __future__ import annotations

import json
from html import escape

import streamlit as st
import yaml

from engine import charts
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
    parts = [f"{as_of:%b} {as_of.day}, {as_of.year}", ctx.result.source_name]
    if ctx.overrides:
        parts.append(f"{len(ctx.overrides)} limit{'s' if len(ctx.overrides) != 1 else ''} moved")
    ui.html(f'<div class="fd-topline">{ui.badge_html(parts)}</div>')


def _counts(tracked: list) -> tuple[int, int, int]:
    now = sum(item.status == "now" for item in tracked)
    ahead = sum(item.status == "forecast" for item in tracked)
    return now, ahead, len(tracked) - now - ahead


def monitor(ctx: Ctx) -> None:
    """One view of everything the agent watches: what is tracked, what fired, what it did."""
    _topline(ctx)
    ui.page_header("Monitor")
    view = st.segmented_control("View", ["Summary", "Runs", "Activity"], default="Summary",
                                label_visibility="collapsed", key="monitor-view") or "Summary"
    if view == "Runs":
        _runs(ctx)
    elif view == "Activity":
        _activity(ctx)
    else:
        _summary(ctx)


def _summary(ctx: Ctx) -> None:
    now, ahead, inside = _counts(ctx.tracked)
    ui.tiles([
        ("Series tracked", len(ctx.tracked), ""),
        ("Past limit", now, "now"),
        ("At this rate", ahead, "forecast"),
        ("Within limit", inside, "ok"),
    ])
    if ctx.result.flags:
        ui.html(ui.panel_html(ui.flag_rows_html(ctx.result.flags, ctx.result.explanations)))
    ui.section("Everything tracked")
    ui.html(ui.tracked_table_html(ctx.tracked))


def _runs(ctx: Ctx) -> None:
    runs = monitor_data.run_history(ctx.rules, ctx.source, ctx.app, ctx.cfg.as_of, ctx.overrides)
    latest = runs[-1]
    ui.tiles([
        ("Runs", len(runs), ""),
        ("Flags, latest run", latest.now + latest.forecast, ""),
        ("New", len(latest.new), ""),
        ("Cleared", len(latest.cleared), ""),
    ])
    total, before = latest.now + latest.forecast, runs[-2].now + runs[-2].forecast if len(runs) > 1 else 0
    move = f"up from {before}" if total > before else f"down from {before}" if total < before else "same as the run before"
    ui.chart(charts.blocks_card(f"{total} flag{'' if total == 1 else 's'} in the latest run, {move}", [(f"{run.as_of:%b} {run.as_of.day}", run.now, run.forecast) for run in runs]))
    ui.html(ui.runs_table_html(runs))


def _activity(ctx: Ctx) -> None:
    result = ctx.result
    if st.button("Run again", type="primary", icon=":material/play_arrow:"):
        result = run_cycle(ctx.app, source=ctx.source, overrides=ctx.overrides)
        st.toast(f"Run finished: {len(result.flags)} flags")
    ui.html(ui.log_html(monitor_data.activity(result, ctx.tracked, ctx.rules, ctx.cfg)))


def metric_chart(item, rule) -> str:
    """One tracked series against its limit, with the path to it when it is on pace to get there."""
    return charts.trend_card(item.entity, item.history, rule.unit, limit=item.limit,
                             breach="above" if rule.op == ">" else "below", status=item.status,
                             landing=item.date_expected if item.status == "forecast" else None)


def metric_page(rule):
    """A page for one tracked metric: every item under the rule, its trend, limit and pace."""

    def render(ctx: Ctx) -> None:
        items = [item for item in ctx.tracked if item.rule_id == rule.id]
        _topline(ctx)
        base = fmt(rule.limit_for("", ctx.overrides), rule.unit)
        side = "Under" if rule.op == ">" else "Over"
        ui.page_header(short_label(rule), f"{side} {base} · {rule.owner}")
        if not items:
            ui.html('<div class="fd-empty">No data yet.</div>')
            return
        closest = min(items, key=lambda item: item.headroom)
        focus = [item for item in items if item.status != "ok"] or [closest]
        for item in focus:
            ui.chart(metric_chart(item, rule))

        ui.html(ui.tracked_table_html(items, show_metric=False))

    return render


def slack(ctx: Ctx) -> None:
    _topline(ctx)
    ui.page_header("Slack")
    statuses = st.session_state.setdefault("fd-slack-status", {})
    live = {flag.id for flag in ctx.result.flags}
    shown = {flag_id: status for flag_id, status in statuses.items() if flag_id in live}
    st.html(render_preview(ctx.result.payloads, ctx.cfg.bot_name, statuses=shown, dark=ui.mode() == "dark",
                          avatar=ui.avatar()))

    if ctx.result.flags:
        ui.section("Try the buttons")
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
    ui.section("One run")
    steps = "".join(
        f'<div><div class="fd-step-n">Step {index}</div><div class="fd-step-t">{escape(title)}</div>'
        f'<div class="fd-fig-sub">{escape(detail)}</div>'
        f'<div class="fd-fig-value ink-modeled">{_ms(result.timings[key])}</div></div>'
        for index, (key, title, detail) in enumerate(STEPS, start=1)
    )
    ui.html(f'<div class="fd-steps">{steps}</div>')

    ui.section("SQL", "Snowflake dialect")
    files = list_sql(ctx.app)
    with st.expander(f"Read the {len(files)} SQL files"):
        name = st.selectbox("File", list(files), format_func=lambda item: f"{item}.sql", label_visibility="collapsed")
        st.code(files[name], language="sql")
    ui.section("Rules")
    with st.expander("rules.yaml"):
        st.code((app_dir(ctx.app) / "rules.yaml").read_text(encoding="utf-8"), language="yaml")
    workflow = repo_root() / ".github" / "workflows" / "run-cycle-example.yml"
    if workflow.exists():
        with st.expander("Example scheduled job (GitHub Actions)"):
            st.code(workflow.read_text(encoding="utf-8"), language="yaml")


def _about(ctx: Ctx) -> None:
    ui.section("About")
    links = " · ".join(
        f'<a href="{escape(url)}" target="_blank" rel="noopener">{escape(name)}</a>'
        for name, url in ctx.cfg.links.items() if url
    )
    ui.html(f'<div class="fd-row-text">{escape(ctx.cfg.about)}</div>'
            f'<div class="fd-row-text" style="margin-top:6px">{links}</div>')
    if ui.mascot_credit():
        ui.note(ui.mascot_credit())


def how_it_works(ctx: Ctx) -> None:
    _business(ctx)
    _automation(ctx)
    _about(ctx)
