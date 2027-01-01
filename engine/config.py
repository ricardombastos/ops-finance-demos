"""App configuration. One folder per demo under apps/<slug>/, described by config.yaml."""
from __future__ import annotations

import base64
import os
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import yaml


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class AppConfig:
    app: str
    title: str
    portfolio_title: str
    subtitle: str
    as_of: date
    channel: str
    bot_name: str
    about: str = ""
    links: dict[str, str] = field(default_factory=dict)
    tables: dict[str, list[str]] = field(default_factory=dict)
    brand: dict = field(default_factory=dict)

    @property
    def names_company(self) -> bool:
        """Off in portfolio mode, where the demo is shown as a general work sample."""
        return os.environ.get("PORTFOLIO_MODE") != "1"

    @property
    def display_title(self) -> str:
        return self.title if self.names_company else self.portfolio_title


def app_dir(app: str) -> Path:
    return repo_root() / "apps" / app


def load_app(app: str) -> AppConfig:
    raw = yaml.safe_load((app_dir(app) / "config.yaml").read_text(encoding="utf-8"))
    brand = dict(raw.get("brand") or {})
    for name in ("stylesheet", "art"):  # a demo can bring its own CSS and drawing, kept as files in its folder
        if brand.get(name):
            text = (app_dir(app) / brand[name]).read_text(encoding="utf-8")
            brand[name] = re.sub(r"/\*.*?\*/", "", text, flags=re.S)  # comments stay out of the public page
    for name in ("scene", "scene_dark"):  # pictures we made for the top panel, carried inside the page
        if brand.get(name):
            picture = base64.b64encode((app_dir(app) / brand[name]).read_bytes()).decode()
            brand[name] = f"data:image/webp;base64,{picture}"
    as_of = raw["as_of"]
    if not isinstance(as_of, date):
        as_of = date.fromisoformat(str(as_of))
    return AppConfig(
        app=app,
        title=raw["title"],
        portfolio_title=raw["portfolio_title"],
        subtitle=raw.get("subtitle", ""),
        as_of=as_of,
        channel=raw["channel"],
        bot_name=raw["bot_name"],
        about=raw.get("about", ""),
        links=dict(raw.get("links") or {}),
        tables={name: list(cols) for name, cols in (raw.get("tables") or {}).items()},
        brand=brand,
    )
