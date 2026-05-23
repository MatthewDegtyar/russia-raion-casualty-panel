"""
11_geocode_settlements.py — Option C: geocode every Mediazona settlement to a
GeoNames entry (with lat/lon, GeoNames ID, and population).

Approach:
  1. Load GeoNames Russia populated places (~203K).
  2. Extract Cyrillic names from `alternatenames` field for each entry.
  3. Build an index keyed by (federal_subject_admin1, normalized_cyrillic_name).
  4. For each Mediazona settlement, look up by (admin1, name).
  5. Handle duplicates (multiple GeoNames entries match) by picking the
     highest-population candidate.
  6. Document match rate; fuzzy-match the residual.

Outputs:
  data/processed/mediazona_settlements_geocoded.csv
    federal_subject_ru, settlement_ru_raw, casualties, geonameid,
    geoname_cyrillic, geoname_latin, latitude, longitude, population,
    match_type
"""
from __future__ import annotations
import re
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"

# Mediazona federal_subject_ru → GeoNames admin1 code
FED_TO_ADMIN1 = {
    "Алтайский край": "RU.04",
    "Амурская область": "RU.05",
    "Архангельская область": "RU.06",
    "Астраханская область": "RU.07",
    "Белгородская область": "RU.09",
    "Брянская область": "RU.10",
    "Владимирская область": "RU.83",
    "Волгоградская область": "RU.84",
    "Вологодская область": "RU.85",
    "Воронежская область": "RU.86",
    "Еврейская автономная область": "RU.89",
    "Забайкальский край": "RU.93",
    "Ивановская область": "RU.21",
    "Иркутская область": "RU.20",
    "Кабардино-Балкарская Республика": "RU.22",
    "Калининградская область": "RU.23",
    "Калужская область": "RU.25",
    "Камчатский край": "RU.92",
    "Кемеровская область": "RU.29",
    "Кировская область": "RU.33",
    "Костромская область": "RU.37",
    "Краснодарский край": "RU.38",
    "Красноярский край": "RU.91",
    "Курганская область": "RU.40",
    "Курская область": "RU.41",
    "Ленинградская область": "RU.42",
    "Липецкая область": "RU.43",
    "Магаданская область": "RU.44",
    "Москва": "RU.48",
    "Московская область": "RU.47",
    "Мурманская область": "RU.49",
    "Ненецкий автономный округ": "RU.50",
    "Нижегородская область": "RU.51",
    "Новгородская область": "RU.52",
    "Новосибирская область": "RU.53",
    "Омская область": "RU.54",
    "Оренбургская область": "RU.55",
    "Орловская область": "RU.56",
    "Пензенская область": "RU.57",
    "Пермский край": "RU.90",
    "Приморский край": "RU.59",
    "Псковская область": "RU.60",
    "Республика Адыгея": "RU.01",
    "Республика Алтай": "RU.03",
    "Республика Башкортостан": "RU.08",
    "Республика Бурятия": "RU.11",
    "Республика Дагестан": "RU.17",
    "Республика Ингушетия": "RU.19",
    "Республика Калмыкия": "RU.24",
    "Республика Карачаево-Черкесия": "RU.27",
    "Республика Карелия": "RU.28",
    "Республика Коми": "RU.34",
    "Республика Марий Эл": "RU.45",
    "Республика Мордовия": "RU.46",
    "Республика Саха (Якутия)": "RU.63",
    "Республика Северная Осетия-Алания": "RU.68",
    "Республика Татарстан": "RU.73",
    "Республика Тыва": "RU.79",
    "Республика Хакасия": "RU.31",
    "Ростовская область": "RU.61",
    "Рязанская область": "RU.62",
    "Самарская область": "RU.65",
    "Санкт-Петербург": "RU.66",
    "Саратовская область": "RU.67",
    "Сахалинская область": "RU.64",
    "Свердловская область": "RU.71",
    "Смоленская область": "RU.69",
    "Ставропольский край": "RU.70",
    "Тамбовская область": "RU.72",
    "Тверская область": "RU.77",
    "Томская область": "RU.75",
    "Тульская область": "RU.76",
    "Тюменская область": "RU.78",
    "Удмуртская Республика": "RU.80",
    "Ульяновская область": "RU.81",
    "Хабаровский край": "RU.30",
    "Ханты-Мансийский автономный округ - Югра": "RU.32",
    "Челябинская область": "RU.13",
    "Чеченская Республика": "RU.12",
    "Чувашская Республика": "RU.16",
    "Чукотский автономный округ": "RU.15",
    "Ямало-Ненецкий автономный округ": "RU.87",
    "Ярославская область": "RU.88",
    # Republic of Crimea and Sevastopol intentionally excluded
    # (Mediazona records exist but GeoNames assigns RU codes that are
    # contested; we exclude them from the geocoding output, consistent
    # with the rest of this project's spatial frame.)
}


def normalize_settlement(name: str) -> str:
    """Strip type prefixes and standardize for matching."""
    if not isinstance(name, str):
        return ""
    s = name.lower().strip()
    # ё ↔ е normalization FIRST so prefix list only needs the е-form
    s = s.replace("ё", "е")
    for prefix in ("город ", "поселок городского типа ", "поселок ", "пгт ",
                   "село ", "деревня ", "хутор ", "станица ", "станция ",
                   "рп ", "д. ", "с. ", "г. ", "пгт. ", "пос. ",
                   "рабочий поселок ", "сельский поселок ", "аул "):
        if s.startswith(prefix):
            s = s[len(prefix):]
    return s.strip()


def is_cyrillic_token(tok: str) -> bool:
    return bool(tok) and any("Ѐ" <= c <= "ӿ" for c in tok)


def load_geonames() -> pd.DataFrame:
    """Load GeoNames Russia, filter to populated places, extract Cyrillic names."""
    print("Loading GeoNames Russia...")
    cols = ["geonameid", "name", "asciiname", "alternatenames",
            "latitude", "longitude", "feature_class", "feature_code",
            "country", "cc2", "admin1", "admin2", "admin3", "admin4",
            "population", "elevation", "dem", "timezone", "modification_date"]
    df = pd.read_csv(
        RAW / "geonames_RU.txt",
        sep="\t", header=None, names=cols,
        dtype={"admin1": str, "alternatenames": str, "name": str},
        keep_default_na=False, low_memory=False,
    )
    # Filter to populated places only
    df = df[df["feature_class"] == "P"].copy()
    print(f"  {len(df):,} populated places")

    # Extract ALL Cyrillic alternates per row (a single entry may have multiple
    # Cyrillic spellings — e.g. Moscow has Мæскуы (Ossetian), Маскав (Tatar),
    # Москва (Russian), etc. We want to match against any of them).
    def all_cyrillic_forms(row) -> list[str]:
        forms = set()
        if is_cyrillic_token(row["name"]):
            forms.add(row["name"])
        if row["alternatenames"]:
            for a in row["alternatenames"].split(","):
                a = a.strip()
                if is_cyrillic_token(a):
                    forms.add(a)
        return list(forms)

    df["cyrillic_forms"] = df.apply(all_cyrillic_forms, axis=1)
    df = df[df["cyrillic_forms"].apply(len) > 0].copy()
    print(f"  {len(df):,} entries with at least one Cyrillic name")
    # Pick a "canonical" Cyrillic form for display — prefer one that uses
    # only ASCII-Cyrillic letters (filter out Ossetian/Tatar variants with
    # Latin-range chars like æ).
    def canonical_form(forms: list[str]) -> str:
        pure = [f for f in forms if all(("А" <= c <= "я") or c in "Ёё-' " for c in f)]
        return pure[0] if pure else forms[0]
    df["cyrillic_name"] = df["cyrillic_forms"].apply(canonical_form)
    return df


def main() -> None:
    medz = pd.read_csv(RAW / "mediazona_settlements.csv")
    # Exclude "city unknown" sentinel rows
    medz = medz[~medz["settlement_ru_raw"].str.contains("неизвест", na=False)].copy()
    # Exclude Crimea/Sevastopol entries (no admin1 mapping)
    # GeoNames stores admin1 as the numeric suffix only ("77") not "RU.77"
    fed_to_admin1_short = {k: v.replace("RU.", "") for k, v in FED_TO_ADMIN1.items()}
    medz["admin1"] = medz["federal_subject_ru"].map(fed_to_admin1_short)
    medz_in_frame = medz[medz["admin1"].notna()].copy()
    medz_excluded = medz[medz["admin1"].isna()]
    print(f"Mediazona named settlements: {len(medz):,}")
    print(f"  in-frame (admin1 mapped): {len(medz_in_frame):,}")
    print(f"  excluded (Crimea/Sevastopol): {len(medz_excluded):,}")
    medz_in_frame["norm_name"] = medz_in_frame["settlement_ru_raw"].apply(normalize_settlement)
    print()

    gn = load_geonames()
    # Build index keyed by (admin1, normalized cyrillic form). Each GeoNames
    # entry contributes one key per Cyrillic alternate it has — so Moscow
    # appears under keys for Москва AND Маскав AND Мæскуы etc., letting us
    # match against any of them.
    print("\nBuilding (admin1, name) index...")
    index = defaultdict(list)
    for _, r in gn.iterrows():
        for form in r["cyrillic_forms"]:
            norm = normalize_settlement(form)
            if not norm:
                continue
            key = (r["admin1"], norm)
            index[key].append({
                "geonameid": int(r["geonameid"]),
                "lat": float(r["latitude"]),
                "lon": float(r["longitude"]),
                "population": int(r["population"]),
                "cyrillic": r["cyrillic_name"],
                "latin": r["name"],
            })
    print(f"  {len(index):,} unique (admin1, name) keys")

    # Match. For each Mediazona settlement, look up in the index. If
    # multiple GeoNames candidates exist for the same (admin1, name),
    # pick the highest-population one (best heuristic without raion info).
    matches = []
    exact_count = 0
    multi_count = 0
    for _, r in medz_in_frame.iterrows():
        key = (r["admin1"], r["norm_name"])
        candidates = index.get(key, [])
        if len(candidates) == 1:
            best = candidates[0]
            match_type = "exact_unique"
            exact_count += 1
        elif len(candidates) > 1:
            best = max(candidates, key=lambda c: c["population"])
            match_type = f"exact_multi_{len(candidates)}_picked_largest"
            multi_count += 1
            exact_count += 1
        else:
            best = None
            match_type = "no_match"
        matches.append({
            "federal_subject_ru": r["federal_subject_ru"],
            "settlement_ru_raw": r["settlement_ru_raw"],
            "casualties": int(r["casualties"]),
            "geonameid": best["geonameid"] if best else None,
            "geoname_cyrillic": best["cyrillic"] if best else None,
            "geoname_latin": best["latin"] if best else None,
            "latitude": best["lat"] if best else None,
            "longitude": best["lon"] if best else None,
            "population": best["population"] if best else None,
            "match_type": match_type,
        })

    df = pd.DataFrame(matches)
    matched = df[df["geonameid"].notna()]
    unmatched = df[df["geonameid"].isna()]
    print(f"\nExact-name match: {len(matched):,}/{len(medz_in_frame):,} ({len(matched)/len(medz_in_frame):.1%})")
    print(f"  unique (admin1, name) hits: {exact_count - multi_count:,}")
    print(f"  ambiguous (multiple geonames, picked largest pop): {multi_count:,}")
    print(f"  no exact match: {len(unmatched):,}")

    # Fuzzy match the residual within-admin1
    print("\nFuzzy matching residual...")
    # Build per-admin1 candidate lists for fuzzy lookup
    by_admin1 = defaultdict(list)
    for (admin1, norm_name), candidates in index.items():
        for c in candidates:
            by_admin1[admin1].append({**c, "norm_name": norm_name})

    fuzzy_added = 0
    for idx, r in unmatched.iterrows():
        admin1_full = FED_TO_ADMIN1.get(r["federal_subject_ru"], "")
        admin1 = admin1_full.replace("RU.", "")
        if not admin1:
            continue
        target = normalize_settlement(r["settlement_ru_raw"])
        candidates = by_admin1.get(admin1, [])
        if not candidates:
            continue
        # Score every candidate; only accept if both score is high and
        # candidate population is non-trivial (≥500) to avoid matching to
        # microsettlements
        best, best_score = None, 0.0
        for c in candidates:
            s = SequenceMatcher(None, target, c["norm_name"]).ratio()
            if s > best_score and c["population"] >= 100:
                best_score = s
                best = c
        if best and best_score >= 0.90:
            df.loc[idx, "geonameid"] = best["geonameid"]
            df.loc[idx, "geoname_cyrillic"] = best["cyrillic"]
            df.loc[idx, "geoname_latin"] = best["latin"]
            df.loc[idx, "latitude"] = best["lat"]
            df.loc[idx, "longitude"] = best["lon"]
            df.loc[idx, "population"] = best["population"]
            df.loc[idx, "match_type"] = f"fuzzy_{best_score:.2f}"
            fuzzy_added += 1

    print(f"  fuzzy match (≥0.90): {fuzzy_added:,} additional")
    final_matched = df[df["geonameid"].notna()]
    final_unmatched = df[df["geonameid"].isna()]
    print(f"\nFINAL match rate: {len(final_matched):,}/{len(medz_in_frame):,} "
          f"({len(final_matched)/len(medz_in_frame):.1%})")
    print(f"  by casualty volume: "
          f"{final_matched['casualties'].sum():,}/{medz_in_frame['casualties'].sum():,} "
          f"({final_matched['casualties'].sum()/medz_in_frame['casualties'].sum():.1%})")

    df = df.sort_values(["federal_subject_ru", "casualties"], ascending=[True, False])
    out = PROC / "mediazona_settlements_geocoded.csv"
    df.to_csv(out, index=False)
    print(f"\nWrote {out}")

    # Brief stats on match types
    print("\nMatch type breakdown:")
    print(df["match_type"].value_counts().head(15).to_string())


if __name__ == "__main__":
    main()
