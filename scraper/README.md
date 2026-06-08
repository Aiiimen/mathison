# Etsy scraper (Scrapling)

A small command-line scraper for Etsy search results, built on
[Scrapling](https://github.com/D4Vinci/Scrapling)'s `StealthyFetcher`.

> **Run this on your own machine, not in the Claude Code web sandbox.**
> The cloud sandbox's network allowlist blocks both `etsy.com` and the stealth
> browser download (`Host not in allowlist`), so it cannot reach Etsy. Your PC
> can.

## Will this actually work?

Etsy is protected by **DataDome**, one of the toughest anti-bot systems:

- A plain HTTP request (`Fetcher.get`) returns **403** almost every time.
- `StealthyFetcher` (a real anti-detect browser) is the only approach with a
  realistic chance — and even then, success is **not guaranteed**.
- DataDome uses a per-site ML model + intent-based detection. For consistent
  results you'll almost certainly need **residential/mobile proxies**
  (`--proxy`) and low, human-paced request volume.

If your use case allows it, prefer Etsy's official
[Open API](https://developers.etsy.com/) — it's stable and within Etsy's ToS.
Scraping the site works against Etsy's Terms of Service; make sure your usage is
something you're comfortable with.

## Setup

```bash
cd scraper
pip install -r requirements.txt
scrapling install        # one-time: downloads the stealth browser (~hundreds of MB)
```

## Usage

```bash
# Basic search, 1 page, JSON output
python etsy_scraper.py "handmade mug"

# Multiple pages -> CSV
python etsy_scraper.py "leather wallet" --pages 3 --out wallets.csv

# With a residential proxy (strongly recommended for reliability)
python etsy_scraper.py "ceramic vase" --proxy http://user:pass@host:port

# Show the browser window — often improves DataDome pass rate
python etsy_scraper.py "wool scarf" --no-headless
```

## Output fields

`title`, `price`, `currency`, `shop`, `rating`, `listing_id`, `url`

## Troubleshooting

- **"No listings extracted" / HTTP 403:** DataDome blocked you. Add a
  residential `--proxy`, try `--no-headless`, and keep `--pages` low.
- **Empty fields but a page loaded:** Etsy changed its markup. Update the
  `*_SELECTORS` lists at the top of `etsy_scraper.py` (dump `page.html_content`
  to inspect the current DOM).
