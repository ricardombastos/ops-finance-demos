"""Slack messages as Block Kit payloads, plus an in-app preview. Nothing here sends anything."""
from __future__ import annotations

import re
from html import escape

from engine.explain import Explanation
from engine.rules import Flag, fmt, fmt_limit, limit_word

SEVERITY_WORDS = {"high": "Action needed", "medium": "Heads up", "watch": "Watch"}
BUTTONS = (("approve", "Approve"), ("reassign", "Reassign"), ("snooze", "Snooze"))


def build_payload(flag: Flag, exp: Explanation, channel: str) -> dict:
    actual, limit = fmt(flag.actual, flag.unit), fmt(flag.threshold, flag.unit)
    if flag.kind == "forecast":
        line = f"*Now {actual}*, {limit_word(flag.op)} {limit}. Expected to reach it around {flag.date_expected:%b} {flag.date_expected.day}."
    else:
        line = f"*{actual}* against a {fmt_limit(flag.threshold, flag.unit)} {limit_word(flag.op)}."
    header = f"{SEVERITY_WORDS[flag.severity]} \u00b7 {flag.label} \u00b7 {flag.entity}"
    return {
        "channel": channel,
        "text": f"{header}: {actual} vs {limit}",
        "metadata": {"flag_id": flag.id, "severity": flag.severity, "kind": flag.kind},
        "blocks": [
            {"type": "header", "text": {"type": "plain_text", "text": header}},
            {"type": "section", "text": {"type": "mrkdwn", "text": f"{line}\n{exp.text}\n_Suggested: {exp.action}_"},
             "fields": [{"type": "mrkdwn", "text": text} for text in _fields(flag, exp, actual, limit)]},
            {"type": "context", "elements": [
                {"type": "mrkdwn", "text": f"{exp.source_label} \u00b7 Illustrative data"}
            ]},
            {"type": "actions", "elements": [
                {"type": "button", "action_id": action_id, "value": flag.id,
                 "text": {"type": "plain_text", "text": label}, **({"style": "primary"} if action_id == "approve" else {})}
                for action_id, label in BUTTONS
            ]},
        ],
    }


def _fields(flag: Flag, exp: Explanation, actual: str, limit: str) -> list[str]:
    fields = [f"*Now*\n{actual}", f"*{limit_word(flag.op).capitalize()}*\n{limit}"]
    if flag.kind == "forecast" and flag.date_expected:
        fields.append(f"*Expected*\n{flag.date_expected:%b} {flag.date_expected.day}")
    fields.append(f"*Owner*\n{exp.owner}")
    return fields


def _mrkdwn(text: str) -> str:
    """Tiny mrkdwn subset: *bold*, _italic_ (only around whole phrases), newlines. Escapes first."""
    out = escape(text)
    out = re.sub(r"\*(.+?)\*", r"<b>\1</b>", out)
    out = re.sub(r"(?<![\w])_(.+?)_(?![\w])", r"<i>\1</i>", out)
    return out.replace("\n", "<br>")


# The preview borrows Slack's layout and its own light and dark colors, so it reads as a channel, not as this app.
CSS = """
<style>
  .slack{--s-bg:#ffffff;--s-text:#1d1c1d;--s-muted:#616061;--s-line:#e8e8e8;--s-border:#bbbabb;--s-chip:#f0f0f0;
    --s-link:#1264a3;--s-green:#007a5b;--s-bar:#dddddd;
    font-family:Lato,'Slack-Lato',-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:var(--s-bg);
    color:var(--s-text);border:1px solid var(--s-line);border-radius:8px;overflow:hidden;font-size:15px;line-height:1.47}
  .slack.dark{--s-bg:#1a1d21;--s-text:#d1d2d3;--s-muted:#ababad;--s-line:#35373b;--s-border:#565856;--s-chip:#2c2d30;
    --s-link:#1d9bd1;--s-green:#007a5b;--s-bar:#565856}
  .slack .chan{display:flex;align-items:baseline;gap:8px;padding:12px 20px;border-bottom:1px solid var(--s-line);
    font-weight:900;font-size:18px}
  .slack .chan small{color:var(--s-muted);font-weight:400;font-size:13px}
  .slack .tabs{display:flex;gap:20px;padding:0 20px;border-bottom:1px solid var(--s-line);font-size:13px;color:var(--s-muted)}
  .slack .tabs span{padding:8px 0}
  .slack .tabs .on{color:var(--s-text);font-weight:700;box-shadow:inset 0 -2px 0 var(--s-text)}
  .slack .day{display:flex;align-items:center;gap:12px;padding:14px 20px 4px;color:var(--s-text);font-size:13px;font-weight:700}
  .slack .day::before,.slack .day::after{content:"";flex:1;height:1px;background:var(--s-line)}
  .slack .msg{display:flex;gap:8px;padding:8px 20px}
  .slack .av{flex:none;width:36px;height:36px;border-radius:4px;background:var(--fd-accent, #4a154b);color:var(--fd-on-button, #ffffff);
    display:flex;align-items:center;justify-content:center;font-size:14px;font-weight:900}
  .slack .av.pic{background:#ffe4d5 no-repeat -4px -10px / 88px auto;}
  .slack .body{min-width:0;flex:1}
  .slack .who{font-weight:900;font-size:15px}
  .slack .who .app{font-size:10px;font-weight:700;color:var(--s-muted);background:var(--s-chip);border-radius:2px;
    padding:1px 3px;margin:0 6px 0 4px;vertical-align:1px}
  .slack .who .time{color:var(--s-muted);font-weight:400;font-size:12px}
  .slack .head{font-weight:900;font-size:18px;line-height:1.33;margin:4px 0}
  .slack .text{overflow-wrap:anywhere}
  .slack .s-fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px 16px;margin:8px 0;max-width:420px}
  .slack .s-fields b{display:block}
  .slack .ctx{font-size:13px;color:var(--s-muted);margin-top:6px}
  .slack .btns{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0 4px}
  .slack .btn{font-size:13px;font-weight:700;line-height:26px;padding:0 12px;border-radius:4px;background:var(--s-bg);
    border:1px solid var(--s-border);color:var(--s-text)}
  .slack .btn.primary{background:var(--s-green);border-color:var(--s-green);color:#ffffff}
  .slack .done{font-size:13px;color:var(--s-muted)}
  .slack .more,.slack .none{padding:8px 20px 8px 64px;color:var(--s-muted);font-size:13px}
  .slack .composer{margin:12px 20px 16px;border:1px solid var(--s-border);border-radius:8px;padding:10px 12px;
    color:var(--s-muted);font-size:14px;display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
</style>
"""


def _field(text: str) -> str:
    label, _, value = text.partition("\n")
    return f"<div>{_mrkdwn(label)}{escape(value)}</div>"


def render_preview(payloads: list[dict], bot_name: str, limit: int = 10, time_label: str = "9:00 AM",
                   statuses: dict[str, str] | None = None, dark: bool = False,
                   avatar: str | None = None) -> str:
    """avatar: the address of a picture for the bot, cropped to its head. Without one it shows its initials."""
    statuses = statuses or {}
    channel = payloads[0]["channel"] if payloads else ""
    name = escape(channel) or "Slack"
    parts = [CSS, f'<div class="slack{" dark" if dark else ""}">']
    parts.append(f'<div class="chan">{name}<small>{len(payloads)} from the last run</small></div>')
    parts.append('<div class="tabs"><span class="on">Messages</span><span>Canvas</span><span>Files</span></div>')
    parts.append('<div class="day">Today</div>')
    if not payloads:
        parts.append('<div class="none">No flags this cycle.</div>')
    initials = escape("".join(word[0] for word in bot_name.split()[:2]).upper())
    face = f'<div class="av pic" style="background-image:url({escape(avatar)})"></div>' if avatar else f'<div class="av">{initials}</div>'
    for payload in payloads[:limit]:
        header, section, context, actions = payload["blocks"]
        status = statuses.get(payload.get("metadata", {}).get("flag_id", ""))
        if status:
            buttons = f'<span class="done">{escape(status)}</span>'
        else:
            buttons = "".join(
                f'<span class="btn{" primary" if element.get("style") == "primary" else ""}">'
                f'{escape(element["text"]["text"])}</span>' for element in actions["elements"]
            )
        fields = "".join(_field(field["text"]) for field in section.get("fields", []))
        parts.append(
            f'<div class="msg">{face}<div class="body">'
            f'<div class="who">{escape(bot_name)}<span class="app">APP</span><span class="time">{escape(time_label)}</span></div>'
            f'<div class="head">{escape(header["text"]["text"])}</div>'
            f'<div class="text">{_mrkdwn(section["text"]["text"])}</div>'
            f'<div class="s-fields">{fields}</div>'
            f'<div class="ctx">{_mrkdwn(context["elements"][0]["text"])}</div>'
            f'<div class="btns">{buttons}</div></div></div>'
        )
    if len(payloads) > limit:
        parts.append(f'<div class="more">and {len(payloads) - limit} more flags</div>')
    parts.append(f'<div class="composer"><span>Message {name}</span><span>Preview only. Nothing is sent.</span></div>')
    parts.append("</div>")
    return "".join(parts)
