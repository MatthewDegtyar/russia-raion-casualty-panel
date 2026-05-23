"""
09_scrape_mediazona_settlements.py — fetch the per-region "all settlements"
pages from Mediazona to get the FULL settlement-level data (not just the
truncated top-50 shown on the region overview page).

URL pattern: https://200.zona.media/<REGION_RU>/населенные_пункты.html

Outputs: cached HTML in data/raw/_mediazona_all_settlements_pages/.
"""
from __future__ import annotations
import sys
import time
from pathlib import Path
from urllib.parse import quote

import urllib.request

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
INDEX_CACHE = RAW / "_mediazona_index.html"
ALL_SETTLEMENTS_CACHE = RAW / "_mediazona_all_settlements_pages"
ALL_SETTLEMENTS_CACHE.mkdir(parents=True, exist_ok=True)

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) memo-research/1.0"

# Skip non-federal-subject categories
SKIP = {"Иностранцы", "Неизвестно", "Байконур", "ДНР", "ЛНР"}


def fetch(url: str, cache: Path | None = None) -> str | None:
    if cache and cache.exists():
        return cache.read_text(encoding="utf-8")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ru,en"})
        with urllib.request.urlopen(req, timeout=30) as r:
            text = r.read().decode("utf-8")
    except Exception as e:
        print(f"  FETCH FAIL: {e}", file=sys.stderr)
        return None
    if cache:
        cache.write_text(text, encoding="utf-8")
    return text


def main() -> int:
    import re
    index_html = INDEX_CACHE.read_text(encoding="utf-8")
    # Get all region URLs from the index
    region_paths = []
    seen = set()
    for m in re.finditer(r'<a href="(/[^"]+\.html)"', index_html):
        p = m.group(1)
        if p not in seen:
            seen.add(p)
            region_paths.append(p)

    print(f"Found {len(region_paths)} region URLs")
    fetched = 0
    for i, path in enumerate(region_paths, 1):
        from urllib.parse import unquote
        region_ru = unquote(path[1:-len(".html")]).replace("_", " ")
        if region_ru in SKIP:
            continue
        # Build settlements URL: /<REGION>/населенные_пункты.html — percent-encode Cyrillic
        region_slug = path[1:-len(".html")]  # raw Cyrillic slug
        url = "https://200.zona.media" + quote(f"/{region_slug}/населенные_пункты.html", safe="/()-.")
        cache_filename = f"{region_slug.replace('/', '_')}_all.html"
        cache_path = ALL_SETTLEMENTS_CACHE / cache_filename
        was_cached = cache_path.exists()
        html = fetch(url, cache_path)
        if html is None:
            continue
        # Count settlements in the all-settlements page
        n_li = html.count("<li>")
        print(f"  [{i}/{len(region_paths)}] {region_ru}: ~{n_li} li tags{' (cached)' if was_cached else ''}")
        fetched += 1
        if not was_cached:
            time.sleep(1.0)  # polite delay between uncached fetches

    print(f"\nFetched/used cached: {fetched} all-settlements pages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
