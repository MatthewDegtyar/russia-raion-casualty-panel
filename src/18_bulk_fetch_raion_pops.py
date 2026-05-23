"""
18_bulk_fetch_raion_pops.py — bulk fetch Wikipedia populations for all
candidate raions (those whose GeoNames-denominator rate is plausibly above
their federal subject's rate after denominator correction).

Reuses the proxy + extractor from src/17_fetch_raion_pops.py but operates on
the full candidate list from data/processed/raion_candidates.csv.

Outputs: data/processed/raion_populations_bulk.csv
"""
from __future__ import annotations

import sys
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

# Bright Data account-wide rate limit is 100 req/min. Run at ~90 req/min
# (one request every 0.67s globally) to leave headroom.
_RATE_LOCK = threading.Lock()
_NEXT_SLOT = [0.0]
_MIN_INTERVAL = 60.0 / 90.0  # seconds between requests


def rate_limit():
    """Token-bucket-style global throttle, shared across all worker threads."""
    with _RATE_LOCK:
        now = time.monotonic()
        wait = _NEXT_SLOT[0] - now
        if wait > 0:
            time.sleep(wait)
            now = time.monotonic()
        _NEXT_SLOT[0] = now + _MIN_INTERVAL

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import importlib.util
spec = importlib.util.spec_from_file_location("m17", ROOT / "src" / "17_fetch_raion_pops.py")
m17 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m17)


def title_candidates(raion_ru: str, federal_subject_ru: str) -> list[str]:
    """Russian Wikipedia titles to try for a given raion. Try a few variants
    since titles can be (a) bare raion name, (b) suffixed with FS for
    disambiguation, or (c) use 'улус' (Sakha) or 'кожуун' (Tuva) instead
    of 'район'."""
    titles = [raion_ru]
    # Strip 'муниципальный' for the Tazovsky-style names
    if "муниципальный район" in raion_ru:
        titles.append(raion_ru.replace("муниципальный район", "район").strip())
    # Sakha alternates
    if federal_subject_ru.startswith("Республика Саха"):
        titles.append(raion_ru.replace("район", "улус").strip())
    # Tuva alternates
    if federal_subject_ru.startswith("Республика Тыва"):
        titles.append(raion_ru.replace("район", "кожуун").strip())
    # Disambiguation suffix when needed
    titles.append(f"{raion_ru} ({federal_subject_ru})")
    return list(dict.fromkeys(titles))  # preserve order, dedupe


def worker(args):
    proxy_user, proxy_pass, raion_ru, fs_name = args
    opener = m17.make_opener(proxy_user, proxy_pass)
    last_err = ""
    for title in title_candidates(raion_ru, fs_name):
        rate_limit()  # global throttle — never exceed 90 req/min
        r = m17.fetch_pop(opener, title)
        if "pop" in r:
            r["raion_ru"] = raion_ru
            r["federal_subject_ru"] = fs_name
            r["resolved_title"] = title
            return r
        err = r.get("error", "")
        last_err = err
        # If we hit 429 despite throttling, sleep one bucket-refill window
        if "429" in err or "exceeded" in err.lower():
            time.sleep(60)
        # Try next title variant; HTTP 404 means wrong title not rate limit
    return {"raion_ru": raion_ru, "federal_subject_ru": fs_name,
            "error": last_err or "no title resolved"}


def main() -> None:
    proxies = m17.load_proxies()
    print(f"Loaded {len(proxies)} proxies")

    candidates = pd.read_csv(ROOT / "data" / "processed" / "raion_candidates.csv")
    print(f"Fetching {len(candidates)} candidates through {len(proxies)} proxies")

    work = []
    for i, row in candidates.iterrows():
        proxy = proxies[i % len(proxies)]
        work.append((proxy[0], proxy[1], row.raion_ru, row.federal_subject_ru))

    # Skip raions we already resolved in a prior run to make retries efficient.
    existing_path = ROOT / "data" / "processed" / "raion_populations_bulk.csv"
    already_resolved = set()
    if existing_path.exists():
        prev = pd.read_csv(existing_path)
        prev_ok = prev[prev["wiki_pop"].notna()]
        already_resolved = set(zip(prev_ok["raion_ru"], prev_ok["federal_subject_ru"]))
        print(f"Skipping {len(already_resolved)} already-resolved raions")
    work = [w for w in work if (w[2], w[3]) not in already_resolved]
    print(f"Remaining: {len(work)} to fetch")

    results = []
    n_done = 0
    # Many parallel workers — the global rate-limit gate handles throttling.
    # Higher concurrency = better latency hiding for slow proxy responses.
    max_workers = min(12, len(proxies) * 2)
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(worker, w): w for w in work}
        for fut in as_completed(futures):
            r = fut.result()
            results.append(r)
            n_done += 1
            if n_done % 20 == 0 or n_done == len(work):
                ok = sum(1 for x in results if "pop" in x)
                print(f"  {n_done}/{len(work)} done — {ok} resolved")

    rows = []
    for r in results:
        rows.append({
            "raion_ru": r["raion_ru"],
            "federal_subject_ru": r["federal_subject_ru"],
            "wiki_pop": r.get("pop"),
            "wiki_year": r.get("year"),
            "resolved_title": r.get("resolved_title", ""),
            "error": r.get("error", ""),
        })
    new_rows = pd.DataFrame(rows)
    # Merge with prior results
    if existing_path.exists():
        prev = pd.read_csv(existing_path)
        out = pd.concat([prev, new_rows], ignore_index=True)
        out = out.drop_duplicates(subset=["raion_ru", "federal_subject_ru"], keep="last")
    else:
        out = new_rows
    out.to_csv(existing_path, index=False)
    print(f"\nWrote {existing_path}")
    print(f"Total resolved: {out['wiki_pop'].notna().sum()} / {len(out)}")


if __name__ == "__main__":
    main()
