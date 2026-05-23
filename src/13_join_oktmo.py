"""
13_join_oktmo.py — close the OKTMO loop. Take the raion-name column from
the spatially-joined Mediazona settlements and look up each (federal_subject,
raion_name) → 8-digit OKTMO code from the Rosstat OKTMO classifier.

The Rosstat OKTMO classifier is a CSV with one row per municipal entity.
Raion-level entries are Section 1 (col 6 = "1") with col 4 = "000".
The 8-digit raion-level OKTMO is the concatenation of cols 1+2+3+4 (each
2 or 3 digits, zero-padded). The 11-digit settlement-level OKTMO adds the
4-digit settlement code.

Inputs:
  data/raw/rosstat_oktmo_20260501.csv
  data/processed/mediazona_settlements_geocoded_raion.csv

Outputs:
  data/processed/mediazona_settlements_geocoded_oktmo.csv
"""
from __future__ import annotations
import csv
import re
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"


# Federal subject 2-digit Rosstat codes → Russian name. Derived from the
# Section-1 entries in the OKTMO classifier (we parse this on the fly).
def build_fed_subject_code_map(oktmo_path: Path) -> dict[str, str]:
    """Extract the Rosstat 2-digit code → federal subject name mapping
    from the OKTMO classifier itself.

    For each 2-digit subject code (01..99), find the section-1 entry where
    col2=col3=col4="000" — that's the "Муниципальные образования <X>" row,
    which has the federal-subject name embedded.
    """
    code_to_name = {}
    with open(oktmo_path, encoding="utf-8", errors="replace") as f:
        for line in f:
            row = list(csv.reader([line], delimiter=";", quotechar='"'))[0]
            if len(row) < 7:
                continue
            sub_code = row[0]
            r2, r3, r4 = row[1], row[2], row[3]
            section = row[5]
            name = row[6]
            if (sub_code != "00" and r2 == "000" and r3 == "000"
                    and r4 == "000" and section == "1"):
                # name like "Муниципальные образования Алтайского края"
                m = re.match(r"Муниципальные образования (.+)$", name)
                if m:
                    code_to_name[sub_code] = m.group(1).strip()
    return code_to_name


# Mediazona / OSM federal_subject_ru ↔ Rosstat federal subject genitive form
# Rosstat lists "Муниципальные образования Алтайского края" — the noun form
# is genitive ("Алтайского края"); Mediazona uses nominative ("Алтайский край").
# Build a normalization that strips case suffixes.
def normalize_subject_name(name: str) -> str:
    if not name:
        return ""
    s = name.lower().strip()
    # Strip common case-suffix patterns
    s = s.replace("ё", "е")
    # genitive endings: -ого/-ой/-ей on adj + noun
    # remove common type words first
    for word in (" области", " край", " края", " республика", " республики",
                 " автономный округ", " автономного округа", " автономная область",
                 " автономной области", " города федерального значения"):
        s = s.replace(word, "")
    # collapse adjective suffixes ("горского" → "горск", "ской" → "ск")
    # this is rough; we'll handle ambiguity by also keeping the raw form
    return s.strip()


def parse_oktmo(oktmo_path: Path) -> pd.DataFrame:
    """Parse the Rosstat OKTMO classifier, return one row per raion-level entry."""
    rows = []
    with open(oktmo_path, encoding="utf-8", errors="replace") as f:
        for line in f:
            r = list(csv.reader([line], delimiter=";", quotechar='"'))[0]
            if len(r) < 7:
                continue
            sub, r2, r3, r4 = r[0], r[1], r[2], r[3]
            section = r[5]
            name = r[6].strip()
            # Raion-level: section=1, col4="000", col2 != "000"
            if section != "1":
                continue
            if r2 == "000" or r4 != "000":
                continue
            # OKTMO 8-digit code = sub(2) + r2(3) + r3(3) -- this gives the
            # municipal-formation code; for a true raion the last 3 are 000.
            oktmo_8 = f"{sub}{r2}{r3}"
            rows.append({
                "fed_subject_code": sub,
                "oktmo_8": oktmo_8,
                "raion_name_full": name,
            })
    df = pd.DataFrame(rows).drop_duplicates(subset=["fed_subject_code", "oktmo_8"])
    return df


def extract_raion_core(full_name: str) -> str:
    """Strip type prefixes/suffixes from a raion's official name.

    Examples:
      'Залесовский муниципальный округ' → 'Залесовский'
      'Муниципальный округ Змеиногорский район' → 'Змеиногорский'
      'городской округ город Барнаул' → 'Барнаул'
      'Тальменский район' → 'Тальменский'
      'муниципальное образование город Бийск' → 'Бийск'
    """
    s = full_name.strip()
    # Lowercase for matching but preserve original case for return
    sl = s.lower()
    # Drop common type prefixes
    for prefix in ("муниципальный округ ", "муниципальное образование ",
                   "городской округ ", "сельское поселение ",
                   "городское поселение ", "муниципальный район "):
        if sl.startswith(prefix):
            s = s[len(prefix):]
            sl = s.lower()
    # Drop common type suffixes
    for suffix in (" муниципальный округ", " муниципальный район",
                   " городской округ", " район", " округ", " область",
                   " закрытое административно-территориальное образование",
                   " зато"):
        if sl.endswith(suffix):
            s = s[:-len(suffix)]
            sl = s.lower()
    # "город X" → "X"
    if sl.startswith("город "):
        s = s[len("город "):]
    return s.strip()


def main() -> None:
    oktmo_path = RAW / "rosstat_oktmo_20260501.csv"
    print("Building federal-subject code map from OKTMO classifier...")
    fed_code_to_name = build_fed_subject_code_map(oktmo_path)
    print(f"  {len(fed_code_to_name)} federal subjects in Rosstat classifier")

    # Build reverse map: federal subject name (any form) → 2-digit code
    # The Rosstat names are in genitive case ("Алтайского края"); Mediazona uses
    # nominative ("Алтайский край"). Match by a simple lowercase containment heuristic.
    name_to_code = {}
    for code, name in fed_code_to_name.items():
        norm = normalize_subject_name(name)
        # take the first noun-like word stem
        name_to_code[norm.split()[0] if norm else name.lower()] = code

    print("\nParsing OKTMO raion-level entries...")
    oktmo = parse_oktmo(oktmo_path)
    print(f"  {len(oktmo):,} raion-level OKTMO codes")
    oktmo["raion_core"] = oktmo["raion_name_full"].apply(extract_raion_core)
    oktmo["raion_core_norm"] = oktmo["raion_core"].str.lower().str.replace("ё", "е")

    print("\nLoading geocoded settlements with raion names...")
    settlements = pd.read_csv(PROC / "mediazona_settlements_geocoded_raion.csv")

    # Map federal_subject_ru → Rosstat 2-digit subject code
    # We need a hand-crafted crosswalk because the Rosstat names are in
    # genitive case ("Алтайского края") and the Mediazona names are in
    # nominative ("Алтайский край"). Build by iterating.
    def med_subject_to_rosstat_code(med_name: str) -> str | None:
        med_norm = normalize_subject_name(med_name)
        med_words = med_norm.split()
        # Special-cases: federal cities + a few naming quirks
        manual = {
            "Москва": "45",
            "Санкт-Петербург": "40",
            "Ненецкий автономный округ": "11",
            "Омская область": "52",
            "Курская область": "38",
            "Чеченская Республика": "96",
            "Чувашская Республика": "97",
            "Кабардино-Балкарская Республика": "83",
            "Республика Адыгея": "79",
            "Республика Алтай": "84",
            "Республика Башкортостан": "80",
            "Республика Бурятия": "81",
            "Республика Дагестан": "82",
            "Республика Ингушетия": "26",
            "Республика Калмыкия": "85",
            "Карачаево-Черкесская Республика": "91",
            "Республика Карачаево-Черкесия": "91",
            "Республика Карелия": "86",
            "Республика Коми": "87",
            "Республика Марий Эл": "88",
            "Республика Мордовия": "89",
            "Республика Саха (Якутия)": "98",
            "Республика Северная Осетия-Алания": "90",
            "Республика Татарстан": "92",
            "Республика Тыва": "93",
            "Республика Хакасия": "95",
            "Удмуртская Республика": "94",
            "Ханты-Мансийский автономный округ - Югра": "71",
            "Ямало-Ненецкий автономный округ": "71",  # actually nested w/in Tyumen; raions live under 71
        }
        if med_name in manual:
            return manual[med_name]
        # For oblasts/krais, compare the second-to-last word (which carries
        # the name distinguishing them, e.g. "тамбовская область" → "тамбовская")
        if not med_words:
            return None
        med_key = med_words[0]
        for code, rosstat_name in fed_code_to_name.items():
            ross_norm = normalize_subject_name(rosstat_name)
            ross_words = ross_norm.split()
            if not ross_words:
                continue
            ross_key = ross_words[0]
            if med_key[:5] == ross_key[:5]:
                return code
        return None

    # Build map once
    unique_subjects = settlements["federal_subject_ru"].dropna().unique()
    subject_to_code = {s: med_subject_to_rosstat_code(s) for s in unique_subjects}
    matched = sum(1 for v in subject_to_code.values() if v)
    print(f"  Federal subject → Rosstat code map: {matched}/{len(unique_subjects)} matched")
    unmatched = [s for s, c in subject_to_code.items() if not c]
    if unmatched:
        print(f"  Unmatched: {unmatched[:5]}")

    settlements["fed_subject_code"] = settlements["federal_subject_ru"].map(subject_to_code)

    # Now match each settlement's raion_ru to OKTMO's raion list within the
    # same federal subject code
    print("\nMatching raion names → OKTMO codes...")
    by_subject = defaultdict(list)
    for _, r in oktmo.iterrows():
        by_subject[r["fed_subject_code"]].append(r.to_dict())

    matched_oktmo_count = 0
    fuzzy_oktmo_count = 0
    oktmo_codes = []
    for idx, r in settlements.iterrows():
        raion_ru = r.get("raion_ru")
        fed_code = r.get("fed_subject_code")
        if not isinstance(raion_ru, str) or not raion_ru or not fed_code:
            oktmo_codes.append(None)
            continue
        # Apply the same core-extraction to the OSM raion name as we did to
        # the Rosstat raion name, so "Тальменский район" → "Тальменский" on
        # both sides.
        raion_core = extract_raion_core(raion_ru)
        raion_norm = raion_core.lower().replace("ё", "е").strip()
        candidates = by_subject.get(fed_code, [])
        # Try exact match on raion_core_norm
        best = None
        for c in candidates:
            if c["raion_core_norm"] == raion_norm:
                best = c
                matched_oktmo_count += 1
                break
        if best is None:
            # Fuzzy
            best_score = 0
            for c in candidates:
                s = SequenceMatcher(None, raion_norm, c["raion_core_norm"]).ratio()
                if s > best_score:
                    best_score = s
                    best_candidate = c
            if best_score >= 0.85:
                best = best_candidate
                fuzzy_oktmo_count += 1
        oktmo_codes.append(best["oktmo_8"] if best else None)

    settlements["oktmo_8"] = oktmo_codes
    n_with_oktmo = settlements["oktmo_8"].notna().sum()
    cas_with_oktmo = settlements[settlements["oktmo_8"].notna()]["casualties"].sum()
    total_cas = settlements["casualties"].sum()
    print(f"\nOKTMO match: {n_with_oktmo:,}/{len(settlements):,} settlements "
          f"({n_with_oktmo/len(settlements):.1%})")
    print(f"  exact raion-name match: {matched_oktmo_count:,}")
    print(f"  fuzzy raion-name match: {fuzzy_oktmo_count:,}")
    print(f"  by casualty volume: {cas_with_oktmo:,}/{total_cas:,} ({cas_with_oktmo/total_cas:.1%})")

    # Drop the helper column and write
    out_cols = ["federal_subject_ru", "settlement_ru_raw", "casualties",
                "geonameid", "geoname_cyrillic", "geoname_latin",
                "latitude", "longitude", "population", "raion_ru",
                "oktmo_8", "match_type"]
    settlements = settlements[out_cols]
    out = PROC / "mediazona_settlements_geocoded_oktmo.csv"
    settlements.to_csv(out, index=False)
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
