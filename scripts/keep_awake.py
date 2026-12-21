"""Open each deployed demo so a free host does not put it to sleep.

Usage: APP_URLS="https://one.example,https://two.example" python scripts/keep_awake.py
"""
from __future__ import annotations

import os
import sys

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright


def _app_is_up(page, seconds: int = 120) -> bool:
    """A hosted app is drawn inside a frame, so look in every frame, not only the top page."""
    for _ in range(seconds // 2):
        for frame in page.frames:
            try:
                if frame.query_selector('[data-testid="stApp"]'):
                    return True
            except Exception:  # a frame that is still navigating
                continue
        page.wait_for_timeout(2_000)
    return False


def main() -> int:
    urls = [url.strip() for url in os.environ.get("APP_URLS", "").split(",") if url.strip()]
    if not urls:
        print("APP_URLS is empty. Nothing to do.")
        return 0
    failures = 0
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        for url in urls:
            try:
                page.goto(url, timeout=60_000)
                wake = page.get_by_role("button", name="Yes, get this app back up")
                if wake.count():
                    wake.first.click()
                if not _app_is_up(page):
                    raise PlaywrightTimeout("app did not load")
                print(f"awake: {url}")
            except PlaywrightTimeout:
                failures += 1
                print(f"timed out: {url}")
        browser.close()
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
