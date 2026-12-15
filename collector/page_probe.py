#!/usr/bin/env python3
"""Inspect a BFilmy date page to discover its real data-loading resources.

This is diagnostic only: it does not invent records or write venue totals.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from urllib.parse import urljoin, urlparse

class PageResources(HTMLParser):
    def __init__(self, base_url: str):
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.scripts = []
        self.links = []
        self.data_attrs = []
        self.title_parts = []
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag.lower() == "title":
            self.in_title = True
        if tag.lower() == "script" and attrs.get("src"):
            self.scripts.append(urljoin(self.base_url, attrs["src"]))
        if tag.lower() in {"link", "a"} and attrs.get("href"):
            self.links.append(urljoin(self.base_url, attrs["href"]))
        for key, value in attrs.items():
            if key.startswith("data-") and value:
                self.data_attrs.append({"name": key, "value": value[:1000]})

    def handle_endtag(self, tag):
        if tag.lower() == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title and data.strip():
            self.title_parts.append(data.strip())

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--output-dir", default="output/page_probe")
    args = ap.parse_args()

    parsed = urlparse(args.url)
    if parsed.scheme != "https" or parsed.hostname != "bfilmy.pages.dev":
        ap.error("URL must be an HTTPS bfilmy.pages.dev page")

    req = Request(args.url, headers={
        "User-Agent": "Mozilla/5.0 (compatible; BFilmy-Venue-Archive/1.0)",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    })
    status, final_url, headers, body, error = None, args.url, {}, b"", None
    try:
        with urlopen(req, timeout=45) as response:
            status = response.status
            final_url = response.geturl()
            headers = dict(response.headers.items())
            body = response.read()
    except HTTPError as exc:
        status, final_url = exc.code, exc.geturl()
        headers = dict(exc.headers.items()) if exc.headers else {}
        body = exc.read()
        error = f"HTTP_{exc.code}"
    except (URLError, TimeoutError, OSError) as exc:
        error = f"{type(exc).__name__}: {exc}"

    html = body.decode("utf-8", errors="replace")
    parser = PageResources(final_url)
    parser.feed(html)

    # Capture resource-looking URLs from inline scripts and HTML attributes.
    candidates = set(parser.scripts + parser.links)
    for match in re.findall(r"""(?:https?:)?//[^\s"'<>\\]+|(?:/|\.\./)[^\s"'<>\\]+""", html):
        clean = match.rstrip(");,]")
        if re.search(r"(api|json|daily|data|graphql|supabase|firebase)", clean, re.I):
            candidates.add(urljoin(final_url, clean))

    # Download JavaScript bundles and inspect likely data-loading references.
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    script_reports = []
    for index, script_url in enumerate(sorted(set(parser.scripts)), start=1):
        report = {"url": script_url, "status": None, "error": None, "saved_as": None, "resource_candidates": []}
        try:
            script_req = Request(script_url, headers={"User-Agent": "Mozilla/5.0 (compatible; BFilmy-Venue-Archive/1.0)"})
            with urlopen(script_req, timeout=45) as response:
                script_body = response.read()
                report["status"] = response.status
            script_text = script_body.decode("utf-8", errors="replace")
            matches = re.findall(r"""(?:https?:)?//[^\\s"'<>\\\\]+|(?:/|\\.\\./)[^\\s"'<>\\\\]+""", script_text)
            report["resource_candidates"] = sorted(set(
                urljoin(script_url, item.rstrip(");,]"))
                for item in matches
                if re.search(r"(api|json|daily|data|graphql|supabase|firebase|\\.json)", item, re.I)
            ))
            report["text_length"] = len(script_text)
            report["saved_as"] = f"script_{index}.js"
            (out / report["saved_as"]).write_text(script_text, encoding="utf-8")
        except Exception as exc:
            report["error"] = f"{type(exc).__name__}: {exc}"
        script_reports.append(report)

    (out / "page.html").write_text(html, encoding="utf-8")
    result = {
        "requested_url": args.url,
        "final_url": final_url,
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "http_status": status,
        "error": error,
        "content_type": headers.get("Content-Type"),
        "content_length_bytes": len(body),
        "page_title": " ".join(parser.title_parts),
        "script_urls": sorted(set(parser.scripts)),
        "resource_candidates": sorted(candidates),
        "script_reports": script_reports,
        "data_attributes": parser.data_attrs,
        "html_saved_as": "page.html",
        "note": "Diagnostic evidence only. No sales records are inferred from this page probe.",
    }
    (out / "page_probe.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
