"""Async Playwright scraping and optional JSON webhook notifier."""

import asyncio
import json
from urllib import request
from urllib.parse import urljoin
from playwright.async_api import async_playwright

from .state import MonitoredItem, MonitorTarget


async def _scrape_single_target(
    browser,
    target: MonitorTarget,
    semaphore: asyncio.Semaphore,
    timeout_ms: int = 20_000,
) -> list[MonitoredItem]:
    async with semaphore:
        context = await browser.new_context()
        page = await context.new_page()
        try:
            await page.goto(target.url, wait_until="domcontentloaded", timeout=timeout_ms)
            await page.wait_for_selector(target.item_selector, timeout=timeout_ms)
            elements = await page.query_selector_all(target.item_selector)
            items: list[MonitoredItem] = []

            for el in elements[: target.limit]:
                title_el = await el.query_selector(target.title_selector)
                if not title_el:
                    continue
                title = (await title_el.inner_text()).strip()
                link = target.url
                if target.link_selector:
                    link_el = await el.query_selector(target.link_selector)
                    if link_el:
                        href = await link_el.get_attribute("href")
                        if href:
                            link = urljoin(target.url, href.strip())
                meta = ""
                if target.meta_selector:
                    meta_el = await el.query_selector(target.meta_selector)
                    if meta_el:
                        meta = (await meta_el.inner_text()).strip()
                if title:
                    items.append(
                        MonitoredItem(
                            target_id=target.id,
                            title=title,
                            link=link,
                            meta=meta,
                        )
                    )
            return items
        finally:
            await context.close()


async def scrape_all_targets(
    targets: list[MonitorTarget],
    max_concurrency: int = 3,
) -> dict[str, list[MonitoredItem]]:
    """Concurrently scrape all configured targets using one headless Chromium instance."""
    semaphore = asyncio.Semaphore(max(1, max_concurrency))
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        try:
            results = await asyncio.gather(
                *[_scrape_single_target(browser, t, semaphore) for t in targets]
            )
        finally:
            await browser.close()

    return {target.id: items for target, items in zip(targets, results)}


def send_webhook_alert(webhook_url: str, target_id: str, added_items: list[MonitoredItem]) -> None:
    """Post a compact JSON summary of newly detected items to a webhook endpoint."""
    if not webhook_url or not added_items:
        return
    lines = [f"- {item.title} ({item.meta}) -> {item.link}" for item in added_items[:10]]
    payload = json.dumps(
        {
            "target_id": target_id,
            "new_count": len(added_items),
            "text": f"[{target_id}] {len(added_items)} new item(s) detected:\n" + "\n".join(lines),
        }
    ).encode("utf-8")
    req = request.Request(
        webhook_url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with request.urlopen(req, timeout=10):
        pass
