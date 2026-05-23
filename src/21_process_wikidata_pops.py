"""
21_process_wikidata_pops.py — process the bulk Wikidata SPARQL pull into a
clean per-raion latest-population table.

Input: /tmp/wd_raions.json (47K rows of (district, FS, year, pop) tuples
                            from one SPARQL query against query.wikidata.org)
Outputs:
  data/processed/wikidata_raion_populations.csv — one row per raion, latest year
  data/processed/raion_rates_all_corrected.csv  — full panel with corrected
                                                  rates wherever we have Wikidata pop
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent

# Normalize FS names from Wikidata to match GADM/Mediazona panel names.
FS_NORM = {
    "Якутия": "Республика Саха (Якутия)",
    "Бурятия": "Республика Бурятия",
    "Адыгея": "Республика Адыгея",
    "Башкортостан": "Республика Башкортостан",
    "Дагестан": "Республика Дагестан",
    "Ингушетия": "Республика Ингушетия",
    "Кабардино-Балкария": "Кабардино-Балкарская Республика",
    "Калмыкия": "Республика Калмыкия",
    "Карачаево-Черкесия": "Карачаево-Черкесская Республика",
    "Карелия": "Республика Карелия",
    "Коми": "Республика Коми",
    "Марий Эл": "Республика Марий Эл",
    "Мордовия": "Республика Мордовия",
    "Северная Осетия — Алания": "Республика Северная Осетия — Алания",
    "Тыва": "Республика Тыва",
    "Хакасия": "Республика Хакасия",
    "Татарстан": "Республика Татарстан",
    "Удмуртия": "Удмуртская Республика",
    "Чувашия": "Чувашская Республика",
    "Чеченская Республика": "Чеченская Республика",
    "Алтай (республика)": "Республика Алтай",
}


def norm_raion(s: str) -> str:
    s = re.sub(r"\s*\(.*\)\s*$", "", str(s))
    s = re.sub(r"\s+муниципальный\s+район$", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\s+(район|улус|кожуун|городской\s+округ|округ)$", "", s, flags=re.IGNORECASE)
    return s.lower().strip()


def main() -> None:
    raw = json.loads(Path("/tmp/wd_raions.json").read_text())
    bindings = raw["results"]["bindings"]
    print(f"Loaded {len(bindings):,} raw observations from SPARQL output")

    rows = []
    for b in bindings:
        try:
            pop = int(b["population"]["value"])
        except (KeyError, ValueError):
            continue
        year = ""
        if "date" in b:
            year = b["date"]["value"][:4]
            try:
                year = int(year)
            except ValueError:
                year = None
        d_label = b.get("dLabel", {}).get("value", "")
        fs_label = b.get("fsLabel", {}).get("value", "")
        if not d_label or not fs_label:
            continue
        rows.append({
            "raion_ru": d_label,
            "fs_wiki": fs_label,
            "fs_normalized": FS_NORM.get(fs_label, fs_label),
            "year": year,
            "population": pop,
        })

    df = pd.DataFrame(rows)
    # Drop historical-FS rows (Soviet-era oblast names etc.) by keeping rows
    # where the normalized FS matches a known current federal subject.
    panel = pd.read_csv(ROOT / "share" / "russia_regional_casualties_may_2026.csv")
    current_fs = set(panel["federal_subject_ru"])
    df = df[df["fs_normalized"].isin(current_fs)]
    print(f"After dropping historical FS labels: {len(df):,} rows")

    # Keep the most recent year per (raion, fs) — and prefer rows where year is valid
    df = df.dropna(subset=["year"])
    df["year"] = df["year"].astype(int)
    df = df.sort_values("year", ascending=False)
    latest = df.drop_duplicates(subset=["raion_ru", "fs_normalized"], keep="first")
    latest = latest[["raion_ru", "fs_normalized", "year", "population"]].rename(
        columns={"fs_normalized": "federal_subject_ru", "year": "latest_year", "population": "latest_pop"}
    )
    print(f"Distinct raions with latest-year populations: {len(latest):,}")

    out1 = ROOT / "data" / "processed" / "wikidata_raion_populations.csv"
    latest.to_csv(out1, index=False)
    print(f"Wrote {out1}")

    # Join to panel + casualties
    s = pd.read_csv(ROOT / "share" / "russia_mediazona_settlements_geocoded.csv")
    sp = s.dropna(subset=["raion_ru", "population"]).copy()
    sp = sp[sp.population > 0]
    geon = sp.groupby(["federal_subject_ru", "raion_ru"]).agg(
        geon_pop=("population", "sum"),
        cas=("casualties", "sum"),
    ).reset_index()
    print(f"\nPanel raions (pop >= 0): {len(geon):,}")

    geon["key"] = geon["raion_ru"].map(norm_raion)
    latest["key"] = latest["raion_ru"].map(norm_raion)
    fs = panel[["federal_subject_ru", "casualties_per_100k"]].rename(
        columns={"casualties_per_100k": "fs_rate"})

    m = geon.merge(latest[["key", "federal_subject_ru", "latest_pop", "latest_year"]],
                   on=["key", "federal_subject_ru"], how="left")
    m = m.merge(fs, on="federal_subject_ru", how="left")
    matched = m["latest_pop"].notna().sum()
    print(f"Raion panel matched to Wikidata population: {matched:,} of {len(m):,} ({matched/len(m):.1%})")

    m["rate_wiki"] = m["cas"] / m["latest_pop"] * 100_000
    m["rate_geon"] = m["cas"] / m["geon_pop"] * 100_000
    m["mult_fs"] = m["rate_wiki"] / m["fs_rate"]

    out2 = ROOT / "data" / "processed" / "raion_rates_all_corrected.csv"
    m.to_csv(out2, index=False)
    print(f"Wrote {out2}: {len(m):,} rows")

    # Above-FS-rate set
    above = m[(m["rate_wiki"] > m["fs_rate"]) & m["latest_pop"].notna()]
    above = above.sort_values("rate_wiki", ascending=False)
    print(f"\nRaions above FS rate (corrected denominator): {len(above):,}")
    print(f"\nTop 30:")
    print(f"{'raion':<30} {'FS':<25} {'cas':>4} {'pop':>8} {'rate':>5} {'xFS':>4}")
    for _, r in above.head(30).iterrows():
        print(f"{r.raion_ru[:28]:<30} {r.federal_subject_ru[:23]:<25} "
              f"{int(r.cas):>4} {int(r.latest_pop):>8,} {r.rate_wiki:>5.0f} {r.mult_fs:>4.1f}")

    out3 = ROOT / "data" / "processed" / "raion_above_fs.csv"
    above.to_csv(out3, index=False)
    print(f"\nWrote {out3}")


if __name__ == "__main__":
    main()
