"""
17_fetch_raion_pops.py — pull Rosstat-style raion populations from Russian
Wikipedia via Bright Data residential proxies. One call per proxy in parallel.

The Wikipedia API rate-limits direct calls from a single IP; proxies route
each call from a different residential IP, so we can fan out across the
~20 raions we need without throttling.

Outputs: data/processed/raion_populations_wiki.csv
  raion_ru, federal_subject_ru, geonames_summed_pop, wiki_pop, wiki_year, wiki_url
"""
from __future__ import annotations

import os
import re
import ssl
import sys
import time
import urllib.parse
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

# Bright Data residential proxies MITM SSL with a self-signed cert. We're
# fetching public Wikipedia content (no auth), so bypass verification.
SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE

ROOT = Path(__file__).resolve().parent.parent
SHARE = ROOT / "share"
PROC = ROOT / "data" / "processed"
ENV = Path.home() / "Desktop" / "projects" / "job_applier" / ".env"

BRD_HOST = "brd.superproxy.io"
BRD_PORT = "33335"
UA = "Mozilla/5.0 (ISW-memo research, matt@example.com)"


def load_proxies() -> list[tuple[str, str]]:
    """Read BRD_PROXY_URL_N + BRD_PASSWORD_N pairs from .env."""
    pairs: dict[int, dict[str, str]] = {}
    for line in ENV.read_text().splitlines():
        m = re.match(r"BRD_(PROXY_URL|PASSWORD)_(\d+)=(.+)", line.strip())
        if not m:
            continue
        kind, n, val = m.group(1), int(m.group(2)), m.group(3)
        pairs.setdefault(n, {})[kind] = val
    out: list[tuple[str, str]] = []
    for n in sorted(pairs):
        d = pairs[n]
        if "PROXY_URL" in d and "PASSWORD" in d:
            out.append((d["PROXY_URL"], d["PASSWORD"]))
    return out


def make_opener(user: str, password: str) -> urllib.request.OpenerDirector:
    proxy_url = f"http://{user}:{password}@{BRD_HOST}:{BRD_PORT}"
    handler = urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url})
    https_handler = urllib.request.HTTPSHandler(context=SSL_CTX)
    opener = urllib.request.build_opener(handler, https_handler)
    opener.addheaders = [("User-Agent", UA), ("Accept-Language", "ru,en;q=0.7")]
    return opener


# Build a list of search titles. The standard Russian Wikipedia title for a
# raion is "<X>ский район" or sometimes "<X>ский улус" (Sakha) or
# "<X>ский кожуун" (Tuva). For ambiguous names like "Чесменский" or
# "Байкаловский" the article is suffixed with the federal subject.
RAION_QUERIES = [
    ("Дульдургинский район",                 "Забайкальский край"),
    ("Олёкминский улус",                     "Республика Саха (Якутия)"),
    ("Улуг-Хемский кожуун",                  "Республика Тыва"),
    ("Хоринский район",                      "Республика Бурятия"),
    ("Байкаловский район (Свердловская область)", "Свердловская область"),
    ("Чесменский район",                     "Челябинская область"),
    ("Еравнинский район",                    "Республика Бурятия"),
    ("Ординский район",                      "Пермский край"),
    ("Тункинский район",                     "Республика Бурятия"),
    ("Тазовский район",                      "Ямало-Ненецкий автономный округ"),
    ("Кяхтинский район",                     "Республика Бурятия"),
    ("Бардымский район",                     "Пермский край"),
    ("Парабельский район",                   "Томская область"),
    ("Таштыпский район",                     "Республика Хакасия"),
    ("Приаргунский район",                   "Забайкальский край"),
    ("Могойтуйский район",                   "Забайкальский край"),
    ("Закаменский район",                    "Республика Бурятия"),
    ("Тандинский кожуун",                    "Республика Тыва"),
    ("Оловяннинский район",                  "Забайкальский край"),
]


POP_PATTERNS = [
    # Rendered HTML infobox: <th>Население</th><td>14 500 ↗ (2021)</td>
    re.compile(
        r"Население[^<]*</th>\s*<td[^>]*>\s*"
        r"(?:<[^>]+>\s*)*?"
        r"([\d  \s]{3,}\d)",
        re.DOTALL,
    ),
    # Wikitext: население = {{Население|Дульдургинский район|тс}} ... ({{Население|...|г}})
    # Fallback: literal число in wikitext
    re.compile(r"насел[её]ние\s*=\s*([\d\s ]+)\b", re.IGNORECASE),
]


def extract_latest_population(html: str) -> tuple:
    """Russian Wikipedia 'Численность населения' section is rendered as two
    parallel rows: years (2002 2007 ... 2021) and populations (15 316 ↗ 14 905 ↘ ...).
    Strip HTML, tokenize, pair year->population, return the most recent year."""
    sec = re.search(r"Численность населения.*?(?=<h[1-3]|<div class=\"mw-heading)",
                    html, re.DOTALL)
    if not sec:
        return None, "no population section"
    txt = re.sub(r"<sup[^>]*>.*?</sup>", "", sec.group(0), flags=re.DOTALL)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = re.sub(r"&[a-z]+;", " ", txt)
    txt = re.sub(r"\s+", " ", txt)

    # Years: 4-digit tokens in plausible census range
    years = []
    for m in re.finditer(r"\b(?:19|20)\d{2}\b", txt):
        y = int(m.group(0))
        if 1989 <= y <= 2026:
            years.append(y)

    # Populations must be adjacent to a trend arrow (↗ ↘ ↔ —) — Wikipedia's
    # marker for sequential census values. This filters out chart-JS literals,
    # axis labels, dates, and stray numbers elsewhere on the page.
    pops = []
    arrow_pop_re = re.compile(r"[↗↘↔—]\s*(\d[\d\s\u00a0\u202f]{2,8})|(\d[\d\s\u00a0\u202f]{2,8})\s*[↗↘↔—]")
    for m in arrow_pop_re.finditer(txt):
        raw = m.group(1) or m.group(2)
        digits = re.sub(r"[^\d]", "", raw)
        try:
            p = int(digits)
            if 1_000 <= p <= 500_000:
                pops.append(p)
        except ValueError:
            pass

    # The first-year column has no leading arrow. Grab the number right after
    # the first year token in the section, before any arrow.
    first_year_m = re.search(r"\b(?:19|20)\d{2}\b", txt)
    if first_year_m:
        tail = txt[first_year_m.end():first_year_m.end() + 400]
        arrow_pos = re.search(r"[↗↘↔—]", tail)
        head = tail[:arrow_pos.start()] if arrow_pos else tail[:200]
        mf = re.search(r"(\d[\d\s\u00a0\u202f]{2,8})", head)
        if mf:
            digits = re.sub(r"[^\d]", "", mf.group(1))
            try:
                p = int(digits)
                if 1_000 <= p <= 500_000:
                    pops.insert(0, p)
            except ValueError:
                pass

    if not years or not pops:
        return None, f"empty years({len(years)}) or pops({len(pops)})"
    n = min(len(years), len(pops))
    pairs = list(zip(years[:n], pops[:n]))
    latest = max(pairs, key=lambda p: p[0])
    return latest[1], str(latest[0])


def clean_int(raw: str) -> int | None:
    digits = re.sub(r"[^\d]", "", raw)
    if not digits:
        return None
    try:
        n = int(digits)
        return n if 100 <= n <= 5_000_000 else None
    except ValueError:
        return None


def fetch_pop(opener: urllib.request.OpenerDirector, title: str) -> dict:
    """Hit ru.wikipedia.org rendered HTML; parse population from infobox."""
    url = f"https://ru.wikipedia.org/wiki/{urllib.parse.quote(title)}"
    try:
        with opener.open(url, timeout=20) as r:
            html = r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return {"title": title, "url": url, "error": f"HTTP {e.code}"}
    except Exception as e:
        return {"title": title, "url": url, "error": str(e)[:100]}

    pop, year_or_err = extract_latest_population(html)
    if pop is None:
        return {"title": title, "url": url, "error": year_or_err}
    return {"title": title, "url": url, "pop": pop, "year": year_or_err}


def worker(args):
    proxy_user, proxy_pass, raion_title, fs_name = args
    opener = make_opener(proxy_user, proxy_pass)
    result = fetch_pop(opener, raion_title)
    result["federal_subject_ru"] = fs_name
    return result


def main() -> None:
    proxies = load_proxies()
    print(f"Loaded {len(proxies)} proxies from .env")
    print(f"Fetching {len(RAION_QUERIES)} raion populations in parallel\n")

    # Pair each query with a proxy round-robin
    work = []
    for i, (title, fs) in enumerate(RAION_QUERIES):
        proxy = proxies[i % len(proxies)]
        work.append((proxy[0], proxy[1], title, fs))

    results = []
    with ThreadPoolExecutor(max_workers=len(proxies)) as pool:
        futures = {pool.submit(worker, w): w[2] for w in work}
        for fut in as_completed(futures):
            r = fut.result()
            results.append(r)
            mark = "OK " if "pop" in r else "FAIL"
            print(f"  [{mark}] {r['title']:<55s}  "
                  f"{r.get('pop','-'):>10}  "
                  f"({r.get('year','-')}) "
                  f"{r.get('error','')}")

    # Merge with our GeoNames-summed populations for comparison
    s = pd.read_csv(SHARE / "russia_mediazona_settlements_geocoded.csv")
    sp = s.dropna(subset=["raion_ru", "population"]).copy()
    sp = sp[sp["population"] > 0]
    geon = sp.groupby(["federal_subject_ru", "raion_ru"]).agg(
        geonames_pop=("population", "sum"),
        casualties=("casualties", "sum"),
    ).reset_index()

    rows = []
    for r in results:
        row = {
            "raion_query": r["title"],
            "federal_subject_ru": r["federal_subject_ru"],
            "wiki_pop": r.get("pop"),
            "wiki_year": r.get("year"),
            "wiki_url": r["url"],
            "error": r.get("error", ""),
        }
        rows.append(row)
    out = pd.DataFrame(rows)
    out_path = PROC / "raion_populations_wiki.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")

    # Print comparison table
    print("\nRosstat-style vs GeoNames-summed populations:")
    print(f"{'raion':<40s} {'wiki_pop':>10} {'geo_pop':>10} {'gn/wiki':>8} {'cas':>6}")
    # Build lookup of GeoNames summed pop by normalized raion key
    def norm(s):
        s = re.sub(r"\s*\(.*\)$", "", s)  # strip parenthetical
        s = re.sub(r"\s+муниципальный\s+район$", "", s, flags=re.IGNORECASE)
        s = re.sub(r"\s+(район|улус|кожуун)$", "", s, flags=re.IGNORECASE)
        return s.lower().strip()
    geon["norm"] = geon["raion_ru"].map(norm)
    geon_lookup = dict(zip(geon["norm"], zip(geon["geonames_pop"], geon["casualties"])))
    for r in sorted(results, key=lambda x: -(x.get("pop") or 0)):
        if "pop" not in r:
            continue
        k = norm(r["title"])
        gn = geon_lookup.get(k, (None, None))
        gn_pop, cas = gn
        ratio = (gn_pop / r["pop"]) if (gn_pop and r["pop"]) else None
        print(f"{r['title']:<40s} {r['pop']:>10,} "
              f"{gn_pop or '-':>10}  "
              f"{ratio:>7.2f}  " if ratio else
              f"{r['title']:<40s} {r['pop']:>10,} "
              f"{'?':>10}  {'?':>7}  "
              f"{cas or '-':>6}")


if __name__ == "__main__":
    main()
