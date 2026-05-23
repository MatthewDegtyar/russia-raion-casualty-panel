"""
22_combined_pops.py — combine Wikidata SPARQL bulk pull (1,757 raions) with the
per-article Wikipedia fetch (122 raions) so we get the broadest possible
population coverage. The per-article fetch caught raions/urban okrugs that
Wikidata is missing P1082 claims for (notably the Sverdlovsk cluster Sukhoi
Log / Artyomovsky / Krasnoufimsk).

Output: data/processed/raion_above_fs.csv (final, combined-source ranking)
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent


def norm(s: str) -> str:
    s = re.sub(r"\s*\(.*\)\s*$", "", str(s))
    s = re.sub(r"\s+муниципальный\s+район$", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\s+(район|улус|кожуун|городской\s+округ|округ)$", "", s, flags=re.IGNORECASE)
    return s.lower().strip()


def main() -> None:
    wd = pd.read_csv(ROOT / "data" / "processed" / "wikidata_raion_populations.csv")
    wd = wd.rename(columns={"latest_pop": "pop", "latest_year": "year"})
    wd["source"] = "wikidata"

    spot = pd.read_csv(ROOT / "data" / "processed" / "raion_populations_wiki.csv")
    spot = spot.rename(columns={"raion_query": "raion_ru",
                                 "wiki_pop": "pop", "wiki_year": "year"})
    spot = spot.dropna(subset=["pop"])
    spot = spot[["raion_ru", "federal_subject_ru", "pop", "year"]].copy()
    spot["source"] = "wiki_per_article"

    bulk = pd.read_csv(ROOT / "data" / "processed" / "raion_populations_bulk.csv")
    bulk = bulk.rename(columns={"wiki_pop": "pop", "wiki_year": "year"})
    bulk = bulk.dropna(subset=["pop"])
    bulk = bulk[["raion_ru", "federal_subject_ru", "pop", "year"]].copy()
    bulk["source"] = "wiki_bulk_fetch"

    # Stack and de-duplicate
    pops = pd.concat([wd, spot, bulk], ignore_index=True)
    pops["key"] = pops["raion_ru"].map(norm)
    pops["pop"] = pd.to_numeric(pops["pop"], errors="coerce")
    pops = pops.dropna(subset=["pop"])
    pops = pops[pops["pop"] >= 1000]  # filter year-misparses

    # When the same key appears in multiple sources, prefer Wikidata (most reliable structurally)
    src_priority = {"wikidata": 0, "wiki_per_article": 1, "wiki_bulk_fetch": 2}
    pops["src_pri"] = pops["source"].map(src_priority)
    pops = pops.sort_values(["src_pri", "year"], ascending=[True, False])
    pops = pops.drop_duplicates(subset=["key", "federal_subject_ru"], keep="first")
    print(f"Combined unique raions with population: {len(pops):,}")

    # Build the corrected panel
    s = pd.read_csv(ROOT / "share" / "russia_mediazona_settlements_geocoded.csv")
    sp = s.dropna(subset=["raion_ru", "population"]).copy()
    sp = sp[sp.population > 0]
    geon = sp.groupby(["federal_subject_ru", "raion_ru"]).agg(
        geon_pop=("population", "sum"), cas=("casualties", "sum"),
    ).reset_index()
    geon["key"] = geon["raion_ru"].map(norm)
    print(f"Panel raions: {len(geon):,}")

    fs = pd.read_csv(ROOT / "share" / "russia_regional_casualties_may_2026.csv")
    fs = fs[["federal_subject_ru", "casualties_per_100k"]].rename(
        columns={"casualties_per_100k": "fs_rate"})

    m = geon.merge(pops[["key", "federal_subject_ru", "pop", "year", "source"]],
                   on=["key", "federal_subject_ru"], how="left")
    m = m.merge(fs, on="federal_subject_ru", how="left")
    matched = m["pop"].notna().sum()
    print(f"Matched to Wikidata/Wiki population: {matched:,} of {len(m):,} ({matched/len(m):.1%})")

    m["rate_wiki"] = m["cas"] / m["pop"] * 100_000
    m["rate_geon"] = m["cas"] / m["geon_pop"] * 100_000
    m["mult_fs"] = m["rate_wiki"] / m["fs_rate"]
    m.to_csv(ROOT / "data" / "processed" / "raion_rates_all_corrected.csv", index=False)

    # Apply sanity filter — exclude implausibly high rates (likely OSM polygon overlap
    # between urban okrugs and surrounding rural raions that share names).
    above = m[(m["rate_wiki"] > m["fs_rate"]) & (m["rate_wiki"] < 800) & m["pop"].notna()]
    above = above.sort_values("rate_wiki", ascending=False)
    print(f"\nAbove FS rate (sanity-filtered, rate < 800/100K): {len(above):,}")

    # FS coverage breakdown
    matched_by_fs = m.dropna(subset=["pop"]).groupby("federal_subject_ru").size()
    total_by_fs = m.groupby("federal_subject_ru").size()
    cov = pd.DataFrame({"matched": matched_by_fs, "total": total_by_fs}).fillna(0)
    cov["pct"] = cov.matched / cov.total
    print(f"\nFSs with <30% raion-population coverage (corrected ranking systematically blind to these):")
    low = cov[cov.pct < 0.3].sort_values("pct")
    print(low.to_string())

    above.to_csv(ROOT / "data" / "processed" / "raion_above_fs.csv", index=False)
    print(f"\nWrote raion_above_fs.csv")

    # Top 25 for sanity
    print(f"\nTop 25 above-FS-rate raions:")
    for _, r in above.head(25).iterrows():
        print(f"  {r.raion_ru[:30]:<32} {r.federal_subject_ru[:24]:<26} "
              f"{int(r.cas):>4} {int(r.pop):>8,} {r.rate_wiki:>5.0f} {r.mult_fs:>4.1f}xFS "
              f"({r.source})")


if __name__ == "__main__":
    main()
