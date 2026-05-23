"""
05_scrape_mediazona.py — pull per-region confirmed casualty counts from Mediazona.

Source: https://200.zona.media/все_регионы.html
Each region has a dedicated page (e.g. /Республика_Бурятия.html) whose `<h2>`
includes a "Всего известно о N погибших..." line. We extract N for each.

This script is polite: 1s sleep between requests, sets a real User-Agent,
caches the all-regions index locally if already downloaded.

Outputs:
  data/raw/mediazona_casualties.csv     federal_subject_ru, casualties_total

Run once per memo update. Mediazona updates roughly monthly.
"""
from __future__ import annotations
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote, unquote

import urllib.request

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

INDEX_URL = "https://200.zona.media/все_регионы.html"
INDEX_CACHE = RAW / "_mediazona_index.html"
OUT_CSV = RAW / "mediazona_casualties.csv"
PAGE_CACHE = RAW / "_mediazona_pages"
ALL_SETTLEMENTS_CACHE = RAW / "_mediazona_all_settlements_pages"
PAGE_CACHE.mkdir(parents=True, exist_ok=True)
ALL_SETTLEMENTS_CACHE.mkdir(parents=True, exist_ok=True)

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) memo-research/1.0"


def fetch(url: str, cache: Path | None = None) -> str:
    if cache and cache.exists():
        return cache.read_text(encoding="utf-8")
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ru,en"})
    with urllib.request.urlopen(req, timeout=30) as r:
        text = r.read().decode("utf-8")
    if cache:
        cache.write_text(text, encoding="utf-8")
    return text


def parse_index(html: str) -> list[tuple[str, str]]:
    """Return list of (region_ru_name, url_path) from the index page."""
    out = []
    seen = set()
    for m in re.finditer(r'<a href="(/[^"]+\.html)"', html):
        path = m.group(1)
        if path in seen:
            continue
        seen.add(path)
        # the region name is the URL path with underscores -> spaces, %xx decoded
        name_ru = unquote(path[1:-len(".html")]).replace("_", " ")
        out.append((name_ru, path))
    return out


def parse_casualty_total(html: str) -> int | None:
    """Extract N from <h2>Всего известно о N погибших... or similar.

    Handles variants: 'Всего известно о 4 563 погибших', '4563', etc.
    """
    # The h2 contains: "Всего известно о N погибших"
    m = re.search(r"Всего известно о ([\d \s]+) погибш", html)
    if not m:
        return None
    digits = re.sub(r"[^\d]", "", m.group(1))
    return int(digits) if digits else None


def main() -> int:
    print("Fetching index page...")
    index_html = fetch(INDEX_URL, INDEX_CACHE)
    regions = parse_index(index_html)
    print(f"Found {len(regions)} region URLs in index")

    results = []
    skipped = []
    for i, (name_ru, path) in enumerate(regions, 1):
        # Skip non-federal-subject entries: foreigners, unknown, occupied territories
        if name_ru in ("Иностранцы", "Неизвестно", "Байконур", "ДНР", "ЛНР"):
            skipped.append(name_ru)
            continue
        # Build URL: 200.zona.media requires URL-encoding for Cyrillic in the path
        url = "https://200.zona.media" + quote(path, safe="/().-")
        cache = PAGE_CACHE / (path[1:].replace("/", "_"))
        try:
            html = fetch(url, cache)
        except Exception as e:
            print(f"  [{i}/{len(regions)}] FETCH FAIL {name_ru}: {e}", file=sys.stderr)
            skipped.append(f"{name_ru} (fetch fail)")
            time.sleep(1.0)
            continue
        total = parse_casualty_total(html)
        if total is None:
            print(f"  [{i}/{len(regions)}] PARSE FAIL {name_ru}", file=sys.stderr)
            skipped.append(f"{name_ru} (parse fail)")
        else:
            print(f"  [{i}/{len(regions)}] {name_ru}: {total:,}")
            results.append((name_ru, total))
        if not cache.exists() or cache.stat().st_size < 100:
            time.sleep(1.0)  # be polite to Mediazona on uncached fetches

    print(f"\nGot {len(results)} federal subjects with casualty totals")
    if skipped:
        print(f"Skipped {len(skipped)}: {', '.join(skipped)}")

    # Write CSV
    with open(OUT_CSV, "w", encoding="utf-8") as f:
        f.write("federal_subject_ru,casualties_total\n")
        for name, total in sorted(results, key=lambda r: -r[1]):
            # naive CSV: quote names with commas (none in Russian region names)
            f.write(f"{name},{total}\n")
    print(f"Wrote {OUT_CSV}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
