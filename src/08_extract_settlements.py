"""
08_extract_settlements.py — extract per-settlement casualty counts from each
cached Mediazona region page. Foundation for both monotown analysis (B) and
OKTMO geocoding (C).

For each cached region HTML page, parse the "Из населенных пунктов" section:
  <li>
    <a href="/Region/Settlement.html">
      <div class="tile-card">
        <div class="tile-card__text">
          <strong>SETTLEMENT_NAME</strong>
          <span class="count">N</span>

Output: long-format CSV with columns:
  federal_subject_ru  settlement_ru_raw  settlement_url_slug  casualties
"""
from __future__ import annotations
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
PAGE_CACHE = RAW / "_mediazona_all_settlements_pages"
OUT_CSV = RAW / "mediazona_settlements.csv"


# Region pages: 90 entries, of which the following are non-federal-subject
# categories and should be skipped:
SKIP = {"Иностранцы", "Неизвестно", "Байконур", "ДНР", "ЛНР"}


def parse_settlements(html: str) -> list[tuple[str, str, int]]:
    """Return list of (settlement_name_ru, url_slug, casualties_total).

    The all-settlements page (/<REGION>/населенные_пункты.html) lists every
    settlement Mediazona has attributed deaths to, not just the top-50
    shown on the overview page.
    """
    rows = []
    # The all-settlements page structure is the same per-li format.
    # Pull every <li> with a settlement card.
    item_re = re.compile(
        r'<a href="/[^/]+/([^"]+)\.html">\s*'
        r'<div class="tile-card">\s*'
        r'<div class="tile-card__text">\s*'
        r"<strong>([^<]+)</strong>\s*"
        r'<span class="count">(\d+)</span>',
        re.DOTALL,
    )
    for slug, name, cnt in item_re.findall(html):
        rows.append((name.strip(), slug.strip(), int(cnt)))
    return rows


def main() -> int:
    out_rows = []
    region_files = sorted(PAGE_CACHE.glob("*.html"))
    print(f"Parsing {len(region_files)} cached region pages")
    for path in region_files:
        # filename like "Республика_Бурятия_all.html"
        region_ru = path.stem.replace("_all", "").replace("_", " ")
        if region_ru in SKIP:
            continue
        html = path.read_text(encoding="utf-8")
        settlements = parse_settlements(html)
        for name, slug, cnt in settlements:
            out_rows.append({
                "federal_subject_ru": region_ru,
                "settlement_ru_raw": name,
                "settlement_url_slug": slug,
                "casualties": cnt,
            })

    df = pd.DataFrame(out_rows)
    df = df.sort_values(["federal_subject_ru", "casualties"], ascending=[True, False])
    df.to_csv(OUT_CSV, index=False)

    n_settlements = len(df)
    n_regions = df["federal_subject_ru"].nunique()
    total_cas = df["casualties"].sum()
    unknown = df[df["settlement_ru_raw"].str.contains("неизвест", na=False)]
    unknown_cas = unknown["casualties"].sum()
    print(f"\nExtracted {n_settlements:,} settlement-region rows across {n_regions} federal subjects")
    print(f"Total casualties accounted for: {total_cas:,}")
    print(f"  of which 'city unknown' (settlement-unspecified): {unknown_cas:,} ({unknown_cas/total_cas:.1%})")
    print(f"  named settlements: {total_cas - unknown_cas:,}")
    print(f"\nWrote {OUT_CSV}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
