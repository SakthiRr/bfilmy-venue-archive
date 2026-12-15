#!/usr/bin/env python3
"""Capture the real browser network traffic used by a BFilmy date page.

This is diagnostic only. JSON responses are saved verbatim; no totals are inferred.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from playwright.async_api import async_playwright


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--output-dir", default="output/page_probe")
    ap.add_argument("--wait-seconds", type=int, default=12)
    args = ap.parse_args()

    parsed = urlparse(args.url)
    if parsed.scheme != "https" or parsed.hostname != "bfilmy.pages.dev":
        ap.error("URL must be an HTTPS bfilmy.pages.dev page")

    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    events: list[dict] = []
    saved: list[dict] = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(
            user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        )

        async def on_request(request):
            if request.resource_type in {"fetch", "xhr"}:
                events.append({
                    "event": "request",
                    "url": request.url,
                    "method": request.method,
                    "resource_type": request.resource_type,
                    "post_data": request.post_data,
                })

        async def on_response(response):
            request = response.request
            if request.resource_type not in {"fetch", "xhr"}:
                return
            item = {
                "event": "response",
                "url": response.url,
                "status": response.status,
                "resource_type": request.resource_type,
                "content_type": response.headers.get("content-type", ""),
            }
            events.append(item)
            ctype = item["content_type"].lower()
            if "json" in ctype or re.search(r"\\.json(?:$|[?])", response.url, re.I):
                try:
                    body = await response.body()
                    if len(body) <= 15 * 1024 * 1024:
                        name = f"response_{len(saved)+1:03d}.json"
                        (out / name).write_bytes(body)
                        item["saved_as"] = name
                        item["body_bytes"] = len(body)
                        saved.append({"url": response.url, "status": response.status,
                                      "content_type": ctype, "saved_as": name,
                                      "body_bytes": len(body)})
                    else:
                        item["body_skipped"] = "over 15 MiB"
                except Exception as exc:
                    item["body_error"] = f"{type(exc).__name__}: {exc}"

        async def on_failed(request):
            events.append({
                "event": "request_failed",
                "url": request.url,
                "resource_type": request.resource_type,
                "failure": request.failure,
            })

        page.on("request", on_request)
        page.on("response", on_response)
        page.on("requestfailed", on_failed)

        navigation_error = None
        try:
            await page.goto(args.url, wait_until="domcontentloaded", timeout=60000)
            await page.wait_for_timeout(args.wait_seconds * 1000)
            # Trigger lazy-loaded table sections without changing page state.
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await page.wait_for_timeout(2000)
            await page.evaluate("window.scrollTo(0, 0)")
            await page.wait_for_timeout(1000)
            title = await page.title()
            text = await page.locator("body").inner_text()
            (out / "rendered_page_text.txt").write_text(text, encoding="utf-8")
        except Exception as exc:
            title = None
            navigation_error = f"{type(exc).__name__}: {exc}"
        finally:
            await browser.close()

    report = {
        "requested_url": args.url,
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "page_title": title,
        "navigation_error": navigation_error,
        "events": events,
        "saved_json_responses": saved,
        "note": "Network evidence only. Response bodies are saved verbatim; no sales totals are inferred.",
    }
    (out / "browser_network.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({
        "page_title": title,
        "navigation_error": navigation_error,
        "network_events": len(events),
        "saved_json_responses": saved,
        "output_dir": str(out),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
