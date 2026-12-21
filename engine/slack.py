"""Slack messages as Block Kit payloads, plus an in-app preview. Nothing here sends anything."""
from __future__ import annotations

import re
from html import escape

from engine.explain import Explanation
from engine.rules import Flag, fmt

SEVERITY_WORDS = {"high": "Action needed", "medium": "Heads up", "watch": "Watch"}
SEVERITY_DOTS = {"high": "var(--fd-brick, #e5938c)", "medium": "var(--fd-accent, #8db6de)", "watch": "var(--fd-muted, #a1a1a1)"}
BUTTONS = (("approve", "Approve"), ("reassign", "Reassign"), ("snooze", "Snooze"))


def build_payload(flag: Flag, exp: Explanation, channel: str) -> dict:
    actual, limit = fmt(flag.actual, flag.unit), fmt(flag.threshold, flag.unit)
    if flag.kind == "forecast":
        line = f"*Now {actual}*, limit {limit}. Expected to reach it around {flag.date_expected:%b} {flag.date_expected.day}."
    else:
        line = f"*{actual}* against a {limit} limit."
    header = f"{SEVERITY_WORDS[flag.severity]} \u00b7 {flag.label} \u00b7 {flag.entity}"
    return {
        "channel": channel,
        "text": f"{header}: {actual} vs {limit}",
        "metadata": {"flag_id": flag.id, "severity": flag.severity, "kind": flag.kind},
        "blocks": [
            {"type": "header", "text": {"type": "plain_text", "text": header}},
            {"type": "section", "text": {"type": "mrkdwn", "text": f"{line}\n{exp.text}\n_Suggested: {exp.action}_"}},
            {"type": "context", "elements": [
                {"type": "mrkdwn", "text": f"Owner {exp.owner} \u00b7 {exp.source_label} \u00b7 Illustrative data"}
            ]},
            {"type": "actions", "elements": [
                {"type": "button", "action_id": action_id, "value": flag.id,
                 "text": {"type": "plain_text", "text": label}}
                for action_id, label in BUTTONS
            ]},
        ],
    }


def _mrkdwn(text: str) -> str:
    """Tiny mrkdwn subset: *bold*, _italic_ (only around whole phrases), newlines. Escapes first."""
    out = escape(text)
    out = re.sub(r"\*(.+?)\*", r"<b>\1</b>", out)
    out = re.sub(r"(?<![\w])_(.+?)_(?![\w])", r"<i>\1</i>", out)
    return out.replace("\n", "<br>")


CSS = """
<style>
  .slack{font-family:Geist,-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:var(--fd-tile, #171717);
    border:1px solid var(--fd-border, rgba(255,255,255,.1));border-radius:10px;color:var(--fd-text, #fafafa);overflow:hidden}
  .slack .chan{padding:12px 16px;border-bottom:1px solid var(--fd-border, rgba(255,255,255,.1));font-weight:700;font-size:15px}
  .slack .chan span{color:var(--fd-muted, #a1a1a1);font-weight:400;font-size:12px;margin-left:8px}
  .slack .msg{display:flex;gap:10px;padding:12px 16px}
  .slack .msg + .msg{border-top:1px solid var(--fd-line, rgba(255,255,255,.06))}
  .slack .av{flex:none;width:36px;height:36px;border-radius:8px;background:var(--fd-hover, #262626);
    border:1px solid var(--fd-border, rgba(255,255,255,.1));display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:700}
  .slack .body{min-width:0;flex:1}
  .slack .who{font-weight:700;font-size:14px}
  .slack .who .app{font-size:10px;font-weight:600;color:var(--fd-muted, #a1a1a1);border:1px solid var(--fd-border-strong, rgba(255,255,255,.15));
    border-radius:4px;padding:0 4px;margin:0 6px}
  .slack .who .time{color:var(--fd-muted, #a1a1a1);font-weight:400;font-size:12px}
  .slack .head{font-weight:700;font-size:15px;margin:4px 0 2px;display:flex;align-items:center;gap:8px}
  .slack .dot{flex:none;width:8px;height:8px;border-radius:50%}
  .slack .text{font-size:14px;line-height:1.45;color:var(--fd-soft, #e5e5e5);overflow-wrap:anywhere}
  .slack .ctx{font-size:12px;color:var(--fd-muted, #a1a1a1);margin-top:6px}
  .slack .btns{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}
  .slack .btn{font-size:13px;font-weight:600;padding:4px 12px;border-radius:6px;background:transparent;
    border:1px solid var(--fd-border-strong, rgba(255,255,255,.25));color:var(--fd-text, #fafafa)}
  .slack .done{font-size:13px;color:var(--fd-muted, #a1a1a1)}
  .slack .more,.slack .none{padding:12px 16px;color:var(--fd-muted, #a1a1a1);font-size:13px;border-top:1px solid var(--fd-line, rgba(255,255,255,.06))}
</style>
"""


def render_preview(payloads: list[dict], bot_name: str, limit: int = 10, time_label: str = "9:00 AM",
                   statuses: dict[str, str] | None = None) -> str:
    statuses = statuses or {}
    channel = payloads[0]["channel"] if payloads else ""
    parts = [CSS, '<div class="slack">']
    parts.append(f'<div class="chan">{escape(channel) or "Slack"}<span>Preview only. Nothing is sent.</span></div>')
    if not payloads:
        parts.append('<div class="none">No flags this cycle.</div>')
    initials = escape("".join(word[0] for word in bot_name.split()[:2]).upper())
    for payload in payloads[:limit]:
        header, section, context, actions = payload["blocks"]
        dot = SEVERITY_DOTS.get(payload.get("metadata", {}).get("severity", ""), "var(--fd-muted, #a1a1a1)")
        status = statuses.get(payload.get("metadata", {}).get("flag_id", ""))
        if status:
            buttons = f'<span class="done">{escape(status)}</span>'
        else:
            buttons = "".join(
                f'<span class="btn">{escape(element["text"]["text"])}</span>' for element in actions["elements"]
            )
        parts.append(
            f'<div class="msg"><div class="av">{initials}</div><div class="body">'
            f'<div class="who">{escape(bot_name)}<span class="app">APP</span><span class="time">{escape(time_label)}</span></div>'
            f'<div class="head"><span class="dot" style="background:{dot}"></span>{escape(header["text"]["text"])}</div>'
            f'<div class="text">{_mrkdwn(section["text"]["text"])}</div>'
            f'<div class="ctx">{_mrkdwn(context["elements"][0]["text"])}</div>'
            f'<div class="btns">{buttons}</div></div></div>'
        )
    if len(payloads) > limit:
        parts.append(f'<div class="more">and {len(payloads) - limit} more flags</div>')
    parts.append("</div>")
    return "".join(parts)
