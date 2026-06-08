#!/usr/bin/env python3
"""
Etsy search scraper built on Scrapling's StealthyFetcher.

WHY A STEALTH BROWSER (and not plain HTTP):
    Etsy is protected by DataDome. A plain `Fetcher.get()` returns 403 almost
    every time. StealthyFetcher drives a real (Camoufox/Firefox-based) browser
    with anti-detection patches, which is the only approach that has a realistic
    chance against DataDome.

REALITY CHECK:
    DataDome runs a per-site ML model plus intent-based detection. There is no
    guaranteed bypass. To get consistent results you will almost certainly need
    good residential/mobile proxies (pass --proxy) and to keep request volume
    low and human-paced. Datacenter IPs and aggressive paging get blocked fast.
    Consider Etsy's official Open API (https://developers.etsy.com/) if your use
    case allows it -- it is stable and within ToS.

USAGE:
    pip install "scrapling[fetchers]"
    scrapling install            # one-time: downloads the stealth browser
    python etsy_scraper.py "handmade mug" --pages 2 --out results.json
    python etsy_scraper.py "leather wallet" --proxy http://user:pass@host:port
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
import time
from dataclasses import dataclass, asdict
from typing import Optional
from urllib.parse import quote_plus, urljoin

try:
    from scrapling.fetchers import StealthyFetcher
except ImportError:
    sys.exit(
        'Scrapling is not installed. Run:\n'
        '    pip install "scrapling[fetchers]"\n'
        '    scrapling install'
    )

BASE = "https://www.etsy.com"

# Etsy changes its markup often and A/B-tests layouts, so every field tries
# several selectors and takes the first that hits. If extraction silently
# returns empty, dump page.html_content and refresh these.
CARD_SELECTORS = [
    "div[data-listing-id]",
    "li.wt-list-unstyled div.v2-listing-card",
    "div.v2-listing-card",
]
TITLE_SELECTORS = [
    "h3::text",
    "h3.v2-listing-card__title::text",
    "a.listing-link::text",
]
PRICE_SELECTORS = [
    "span.currency-value::text",
    "span.lc-price span.currency-value::text",
    "p.lc-price span.currency-value::text",
]
LINK_SELECTORS = [
    "a.listing-link::attr(href)",
    "a[data-listing-id]::attr(href)",
    "a::attr(href)",
]
SHOP_SELECTORS = [
    "p.wt-text-truncate::text",
    "span.wt-text-truncate::text",
    "div.v2-listing-card__shop p::text",
]
RATING_SELECTORS = [
    "span.wt-text-caption.wt-text-gray::text",
    "input[name='rating']::attr(value)",
    "span.screen-reader-only::text",
]


@dataclass
class Listing:
    title: Optional[str]
    price: Optional[str]
    currency: Optional[str]
    shop: Optional[str]
    rating: Optional[str]
    listing_id: Optional[str]
    url: Optional[str]


def _first(card, selectors: list[str]) -> Optional[str]:
    """Return the first non-empty match across a list of selectors."""
    for sel in selectors:
        value = card.css(sel).get()
        if value and value.strip():
            return value.strip()
    return None


def search_url(query: str, page: int) -> str:
    url = f"{BASE}/search?q={quote_plus(query)}"
    if page > 1:
        url += f"&page={page}"
    return url


def parse_page(page) -> list[Listing]:
    cards = []
    for sel in CARD_SELECTORS:
        cards = page.css(sel)
        if cards:
            break

    listings: list[Listing] = []
    for card in cards:
        href = _first(card, LINK_SELECTORS)
        listing_id = card.attrib.get("data-listing-id") if hasattr(card, "attrib") else None
        currency = _first(card, ["span.currency-symbol::text"])
        listings.append(
            Listing(
                title=_first(card, TITLE_SELECTORS),
                price=_first(card, PRICE_SELECTORS),
                currency=currency,
                shop=_first(card, SHOP_SELECTORS),
                rating=_first(card, RATING_SELECTORS),
                listing_id=listing_id,
                url=urljoin(BASE, href) if href else None,
            )
        )
    # Drop empty shells (ads / skeleton cards with no title and no link).
    return [l for l in listings if l.title or l.url]


def fetch_page(url: str, proxy: Optional[str], headless: bool) -> object:
    return StealthyFetcher.fetch(
        url,
        headless=headless,
        network_idle=True,          # wait for XHR-driven content to settle
        solve_cloudflare=True,      # harmless if not Cloudflare; helps if it is
        google_search=True,         # arrive with a google.com referer
        wait_selector="div[data-listing-id]",  # block until results render
        wait_selector_state="attached",
        proxy=proxy,                # None is fine; strongly recommended for Etsy
        timeout=60000,
    )


def scrape(query: str, pages: int, proxy: Optional[str], headless: bool) -> list[Listing]:
    all_listings: list[Listing] = []
    for page_num in range(1, pages + 1):
        url = search_url(query, page_num)
        print(f"[page {page_num}/{pages}] {url}", file=sys.stderr)
        try:
            page = fetch_page(url, proxy, headless)
        except Exception as exc:  # noqa: BLE001 - report and continue
            print(f"  ! fetch failed: {exc}", file=sys.stderr)
            continue

        status = getattr(page, "status", None)
        if status and status >= 400:
            print(f"  ! blocked (HTTP {status}) -- DataDome likely. "
                  f"Try a residential --proxy or run with --no-headless.",
                  file=sys.stderr)
            continue

        found = parse_page(page)
        print(f"  -> {len(found)} listings", file=sys.stderr)
        all_listings.extend(found)

        if page_num < pages:
            time.sleep(random.uniform(4, 9))  # be a polite, human-paced client
    return all_listings


def save(listings: list[Listing], out_path: str) -> None:
    rows = [asdict(l) for l in listings]
    if out_path.endswith(".csv"):
        if not rows:
            print("Nothing to write.", file=sys.stderr)
            return
        with open(out_path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
    else:
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump(rows, fh, indent=2, ensure_ascii=False)
    print(f"Saved {len(rows)} listings -> {out_path}", file=sys.stderr)


def main() -> None:
    ap = argparse.ArgumentParser(description="Scrape Etsy search results via Scrapling.")
    ap.add_argument("query", help="Search term, e.g. 'handmade mug'")
    ap.add_argument("--pages", type=int, default=1, help="Number of result pages (default 1)")
    ap.add_argument("--out", default="etsy_results.json", help="Output .json or .csv")
    ap.add_argument("--proxy", default=None,
                    help="Proxy URL, e.g. http://user:pass@host:port (residential recommended)")
    ap.add_argument("--no-headless", dest="headless", action="store_false",
                    help="Show the browser window (often helps against DataDome)")
    args = ap.parse_args()

    listings = scrape(args.query, args.pages, args.proxy, args.headless)
    if not listings:
        print("\nNo listings extracted. Most likely DataDome blocked the request, "
              "or Etsy changed its markup. See the module docstring for options.",
              file=sys.stderr)
    save(listings, args.out)


if __name__ == "__main__":
    main()
