"""
07_export_share_csvs.py — produce clean shareable CSVs for outreach.

These are the dataset gifts to ISW Russia team contacts. Each CSV is
self-contained, well-documented in the README, and joinable by ISO 3166-2
code or by federal_subject (English) / federal_subject_ru (Cyrillic).

Outputs (in share/):
  russia_federal_subjects_lookup.csv
    federal_subject (EN), federal_subject_ru (RU), iso_3166_2, gadm_name_1

  russia_regional_casualties_may_2026.csv
    federal_subject, federal_subject_ru, iso_3166_2,
    casualties_total, population_2025, casualties_per_100k, as_of_date,
    source

  russia_regional_enlistment_bonus_april_2026.csv
    federal_subject, federal_subject_ru, iso_3166_2,
    total_bonus_rub, regional_bonus_rub, federal_floor_rub,
    annual_median_wage_rub, bonus_in_wage_years,
    retrenchment_headroom_rub, regional_share_of_total,
    source, as_of_date

  russia_regional_enlistment_bonus_timeseries_2024_2026.csv
    federal_subject, federal_subject_ru, iso_3166_2,
    announcement_date, bonus_amount_rub,
    source_outlet, source_url, notes

The CSVs are raw data + standardized identifiers. They intentionally do
NOT include LISA labels, Moran's I outputs, or any analytical computation
beyond the bonus_in_wage_years and retrenchment_headroom_rub ratios that
are obvious arithmetic on the underlying values. The analytical work is
the memo's contribution; the data is the gift.
"""
from __future__ import annotations
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
SHARE = ROOT / "share"
SHARE.mkdir(parents=True, exist_ok=True)


# ISO 3166-2:RU codes for the 83 internationally-recognized federal subjects.
# Russia officially treats Crimea, Sevastopol, and the 4 2022-annexed
# territories as federal subjects; ISO does not. Not included here.
ISO_CODES = {
    "Republic of Adygea": "RU-AD",
    "Altai Republic": "RU-AL",
    "Altai Krai": "RU-ALT",
    "Amur Oblast": "RU-AMU",
    "Arkhangelsk Oblast": "RU-ARK",
    "Astrakhan Oblast": "RU-AST",
    "Republic of Bashkortostan": "RU-BA",
    "Belgorod Oblast": "RU-BEL",
    "Bryansk Oblast": "RU-BRY",
    "Republic of Buryatia": "RU-BU",
    "Chechen Republic": "RU-CE",
    "Chelyabinsk Oblast": "RU-CHE",
    "Chukotka Autonomous Okrug": "RU-CHU",
    "Chuvash Republic": "RU-CU",
    "Republic of Dagestan": "RU-DA",
    "Republic of Ingushetia": "RU-IN",
    "Irkutsk Oblast": "RU-IRK",
    "Ivanovo Oblast": "RU-IVA",
    "Kamchatka Krai": "RU-KAM",
    "Kabardino-Balkaria": "RU-KB",
    "Karachay-Cherkessia": "RU-KC",
    "Krasnodar Krai": "RU-KDA",
    "Kemerovo Oblast": "RU-KEM",
    "Kaliningrad Oblast": "RU-KGD",
    "Kurgan Oblast": "RU-KGN",
    "Khabarovsk Krai": "RU-KHA",
    "Khanty-Mansi Autonomous Okrug": "RU-KHM",
    "Kirov Oblast": "RU-KIR",
    "Republic of Khakassia": "RU-KK",
    "Republic of Kalmykia": "RU-KL",
    "Kaluga Oblast": "RU-KLU",
    "Komi Republic": "RU-KO",
    "Kostroma Oblast": "RU-KOS",
    "Republic of Karelia": "RU-KR",
    "Kursk Oblast": "RU-KRS",
    "Krasnoyarsk Krai": "RU-KYA",
    "Leningrad Oblast": "RU-LEN",
    "Lipetsk Oblast": "RU-LIP",
    "Magadan Oblast": "RU-MAG",
    "Republic of Mari El": "RU-ME",
    "Republic of Mordovia": "RU-MO",
    "Moscow Oblast": "RU-MOS",
    "Moscow (Federal City)": "RU-MOW",
    "Murmansk Oblast": "RU-MUR",
    "Nenets Autonomous Okrug": "RU-NEN",
    "Novgorod Oblast": "RU-NGR",
    "Nizhny Novgorod Oblast": "RU-NIZ",
    "Novosibirsk Oblast": "RU-NVS",
    "Omsk Oblast": "RU-OMS",
    "Orenburg Oblast": "RU-ORE",
    "Oryol Oblast": "RU-ORL",
    "Perm Krai": "RU-PER",
    "Penza Oblast": "RU-PNZ",
    "Primorsky Krai": "RU-PRI",
    "Pskov Oblast": "RU-PSK",
    "Rostov Oblast": "RU-ROS",
    "Ryazan Oblast": "RU-RYA",
    "Republic of Sakha (Yakutia)": "RU-SA",
    "Sakhalin Oblast": "RU-SAK",
    "Samara Oblast": "RU-SAM",
    "Saratov Oblast": "RU-SAR",
    "Republic of North Ossetia-Alania": "RU-SE",
    "Smolensk Oblast": "RU-SMO",
    "St. Petersburg (Federal City)": "RU-SPE",
    "Stavropol Krai": "RU-STA",
    "Sverdlovsk Oblast": "RU-SVE",
    "Republic of Tatarstan": "RU-TA",
    "Tambov Oblast": "RU-TAM",
    "Tomsk Oblast": "RU-TOM",
    "Tula Oblast": "RU-TUL",
    "Tver Oblast": "RU-TVE",
    "Tuva Republic": "RU-TY",
    "Tyumen Oblast": "RU-TYU",
    "Udmurt Republic": "RU-UD",
    "Ulyanovsk Oblast": "RU-ULY",
    "Volgograd Oblast": "RU-VGG",
    "Vladimir Oblast": "RU-VLA",
    "Vologda Oblast": "RU-VLG",
    "Voronezh Oblast": "RU-VOR",
    "Yamalo-Nenets Autonomous Okrug": "RU-YAN",
    "Yaroslavl Oblast": "RU-YAR",
    "Jewish Autonomous Oblast": "RU-YEV",
    "Zabaykalsky Krai": "RU-ZAB",
}

# GADM 4.1 NAME_1 for each federal subject (from src/04_spatial.py crosswalk).
GADM_NAME = {
    "Altai Krai": "Altay",
    "Altai Republic": "Gorno-Altay",
    "Amur Oblast": "Amur",
    "Arkhangelsk Oblast": "Arkhangel'sk",
    "Astrakhan Oblast": "Astrakhan'",
    "Belgorod Oblast": "Belgorod",
    "Bryansk Oblast": "Bryansk",
    "Chechen Republic": "Chechnya",
    "Chelyabinsk Oblast": "Chelyabinsk",
    "Chukotka Autonomous Okrug": "Chukot",
    "Chuvash Republic": "Chuvash",
    "Irkutsk Oblast": "Irkutsk",
    "Ivanovo Oblast": "Ivanovo",
    "Jewish Autonomous Oblast": "Yevrey",
    "Kabardino-Balkaria": "Kabardin-Balkar",
    "Kaliningrad Oblast": "Kaliningrad",
    "Kaluga Oblast": "Kaluga",
    "Kamchatka Krai": "Kamchatka",
    "Karachay-Cherkessia": "Karachay-Cherkess",
    "Kemerovo Oblast": "Kemerovo",
    "Khabarovsk Krai": "Khabarovsk",
    "Khanty-Mansi Autonomous Okrug": "Khanty-Mansiy",
    "Kirov Oblast": "Kirov",
    "Komi Republic": "Komi",
    "Kostroma Oblast": "Kostroma",
    "Krasnodar Krai": "Krasnodar",
    "Krasnoyarsk Krai": "Krasnoyarsk",
    "Kurgan Oblast": "Kurgan",
    "Kursk Oblast": "Kursk",
    "Leningrad Oblast": "Leningrad",
    "Lipetsk Oblast": "Lipetsk",
    "Magadan Oblast": "Magadan",
    "Moscow (Federal City)": "MoscowCity",
    "Moscow Oblast": "Moskva",
    "Murmansk Oblast": "Murmansk",
    "Nenets Autonomous Okrug": "Nenets",
    "Nizhny Novgorod Oblast": "Nizhegorod",
    "Novgorod Oblast": "Novgorod",
    "Novosibirsk Oblast": "Novosibirsk",
    "Omsk Oblast": "Omsk",
    "Orenburg Oblast": "Orenburg",
    "Oryol Oblast": "Orel",
    "Penza Oblast": "Penza",
    "Perm Krai": "Perm'",
    "Primorsky Krai": "Primor'ye",
    "Pskov Oblast": "Pskov",
    "Republic of Adygea": "Adygey",
    "Republic of Bashkortostan": "Bashkortostan",
    "Republic of Buryatia": "Buryat",
    "Republic of Dagestan": "Dagestan",
    "Republic of Ingushetia": "Ingush",
    "Republic of Kalmykia": "Kalmyk",
    "Republic of Karelia": "Karelia",
    "Republic of Khakassia": "Khakass",
    "Republic of Mari El": "Mariy-El",
    "Republic of Mordovia": "Mordovia",
    "Republic of North Ossetia-Alania": "NorthOssetia",
    "Republic of Sakha (Yakutia)": "Sakha",
    "Republic of Tatarstan": "Tatarstan",
    "Rostov Oblast": "Rostov",
    "Ryazan Oblast": "Ryazan'",
    "Sakhalin Oblast": "Sakhalin",
    "Samara Oblast": "Samara",
    "Saratov Oblast": "Saratov",
    "Smolensk Oblast": "Smolensk",
    "St. Petersburg (Federal City)": "CityofSt.Petersburg",
    "Stavropol Krai": "Stavropol'",
    "Sverdlovsk Oblast": "Sverdlovsk",
    "Tambov Oblast": "Tambov",
    "Tomsk Oblast": "Tomsk",
    "Tula Oblast": "Tula",
    "Tuva Republic": "Tuva",
    "Tver Oblast": "Tver'",
    "Tyumen Oblast": "Tyumen'",
    "Udmurt Republic": "Udmurt",
    "Ulyanovsk Oblast": "Ul'yanovsk",
    "Vladimir Oblast": "Vladimir",
    "Volgograd Oblast": "Volgograd",
    "Vologda Oblast": "Vologda",
    "Voronezh Oblast": "Voronezh",
    "Yamalo-Nenets Autonomous Okrug": "Yamal-Nenets",
    "Yaroslavl Oblast": "Yaroslavl'",
    "Zabaykalsky Krai": "Zabaykal'ye",
}


def build_lookup() -> pd.DataFrame:
    cas_ru = pd.read_csv(RAW / "mediazona_casualties.csv")
    ru_to_en = dict(zip(cas_ru["federal_subject_ru"], cas_ru["federal_subject_ru"]))  # placeholder
    # Better: invert the EN->RU map embedded in 06_casualty_panel.py. Read from
    # the saved crosswalk instead.
    cw = pd.read_csv(RAW / "geo" / "casualty_crosswalk.csv")
    rows = []
    for fs_en, iso in ISO_CODES.items():
        ru_match = cw[cw["federal_subject"] == fs_en]
        fs_ru = ru_match["federal_subject_ru"].iloc[0] if len(ru_match) else None
        gadm = GADM_NAME.get(fs_en)
        rows.append({
            "federal_subject": fs_en,
            "federal_subject_ru": fs_ru,
            "iso_3166_2": iso,
            "gadm_name_1": gadm,
        })
    df = pd.DataFrame(rows).sort_values("federal_subject")
    out = SHARE / "russia_federal_subjects_lookup.csv"
    df.to_csv(out, index=False)
    print(f"wrote {out} ({len(df)} rows)")
    return df


def build_casualties(lookup: pd.DataFrame) -> None:
    cas = pd.read_csv(PROC / "panel_casualties.csv")
    # Exclude Crimea + Sevastopol — they're scraped but not internationally
    # recognized (no ISO code, not in GADM).
    cas = cas[cas["federal_subject"].isin(ISO_CODES)].copy()
    cas = cas.drop(columns=["federal_subject_ru"], errors="ignore")
    cas = cas.merge(
        lookup[["federal_subject", "federal_subject_ru", "iso_3166_2"]],
        on="federal_subject",
        how="left",
    )
    out_df = cas[[
        "federal_subject", "federal_subject_ru", "iso_3166_2",
        "casualties_total", "population", "casualties_per_100k",
    ]].copy()
    out_df = out_df.rename(columns={"population": "population_2025"})
    out_df["casualties_per_100k"] = out_df["casualties_per_100k"].round(2)
    out_df["as_of_date"] = "2026-05-15"
    out_df["source"] = "Mediazona x BBC Russian Service confirmed-death tracker (200.zona.media); population via Rosstat 2025 estimates"
    out_df = out_df.sort_values("casualties_per_100k", ascending=False)
    out = SHARE / "russia_regional_casualties_may_2026.csv"
    out_df.to_csv(out, index=False)
    print(f"wrote {out} ({len(out_df)} rows)")


def build_bonus_cross_section(lookup: pd.DataFrame) -> None:
    panel = pd.read_csv(PROC / "panel_cross_section.csv")
    panel = panel[panel["federal_subject"].isin(ISO_CODES)].copy()
    panel = panel.merge(
        lookup[["federal_subject", "federal_subject_ru", "iso_3166_2"]],
        on="federal_subject",
        how="left",
    )
    # retrenchment_headroom_rub = total_bonus - federal_floor (capped at 0)
    panel["retrenchment_headroom_rub"] = (
        panel["total_bonus_rub"].fillna(0) - panel["federal_floor_rub"].fillna(0)
    ).clip(lower=0).astype(int)
    panel["regional_share_of_total"] = (
        panel["retrenchment_headroom_rub"] / panel["total_bonus_rub"].replace(0, pd.NA)
    ).round(3)
    cols = [
        "federal_subject", "federal_subject_ru", "iso_3166_2",
        "total_bonus_rub", "regional_bonus_rub", "federal_floor_rub",
        "annual_median_wage_rub", "bonus_in_wage_years",
        "retrenchment_headroom_rub", "regional_share_of_total",
    ]
    out_df = panel[cols].copy()
    out_df["bonus_in_wage_years"] = out_df["bonus_in_wage_years"].round(2)
    out_df["as_of_date"] = "2026-04-23"
    out_df["source"] = "gogov.ru/articles/contract-payroll comparative table (Janis Kluge / SWP) via Wayback Machine snapshot 2026-04-23; Rosstat regional median wages 2025 Jan-Nov YTD"
    out_df = out_df.sort_values("bonus_in_wage_years", ascending=False)
    out = SHARE / "russia_regional_enlistment_bonus_april_2026.csv"
    out_df.to_csv(out, index=False)
    print(f"wrote {out} ({len(out_df)} rows)")


def build_bonus_timeseries(lookup: pd.DataFrame) -> None:
    ts = pd.read_csv(PROC / "panel_timeseries.csv")
    ts["announcement_date"] = pd.to_datetime(ts["announcement_date"], errors="coerce")
    ts["bonus_amount_rub"] = pd.to_numeric(ts["bonus_amount_rub"], errors="coerce")
    ts = ts.dropna(subset=["announcement_date", "bonus_amount_rub"])
    ts = ts[ts["federal_subject"].isin(ISO_CODES)]
    ts = ts.merge(
        lookup[["federal_subject", "federal_subject_ru", "iso_3166_2"]],
        on="federal_subject",
        how="left",
    )
    # Normalize the source columns: panel_timeseries may have varying schema.
    keep = ["federal_subject", "federal_subject_ru", "iso_3166_2",
            "announcement_date", "bonus_amount_rub"]
    if "source" in ts.columns:
        ts = ts.rename(columns={"source": "source_outlet"})
        keep.append("source_outlet")
    if "source_url" in ts.columns:
        keep.append("source_url")
    if "notes" in ts.columns:
        keep.append("notes")
    out_df = ts[keep].sort_values(["federal_subject", "announcement_date"]).copy()
    out_df["bonus_amount_rub"] = out_df["bonus_amount_rub"].astype(int)
    out = SHARE / "russia_regional_enlistment_bonus_timeseries_2024_2026.csv"
    out_df.to_csv(out, index=False)
    print(f"wrote {out} ({len(out_df)} rows)")


def build_readme() -> None:
    md = """# Russia regional enlistment-bonus & casualty data (joined panel)

Six CSVs joining federal-subject-level and settlement-level data from
publicly-available sources — gogov.ru (Janis Kluge / SWP) for enlistment-bonus
levels, Mediazona / BBC Russian Service for confirmed casualty counts at the
federal-subject and settlement level, Rosstat for population and median wages,
GeoNames for settlement coordinates, and the Russian government monotown
registry. Everything is keyed for joins by ISO 3166-2 code, English
federal-subject name, GADM 4.1 NAME_1, or (for settlement-level data) GeoNames
ID. The underlying data is not novel; this is a join shortcut for anyone doing
supply-and-demand-side cross-analysis or settlement-level work.

Compiled by Matthew Degtyar, May 2026. Free to use; please cite original
sources (Mediazona, gogov.ru, Rosstat, GADM) rather than this compilation if
you publish from it.

---

## russia_federal_subjects_lookup.csv

Standard crosswalk between English federal-subject names, Russian-language
names, ISO 3166-2:RU codes, and GADM 4.1 ADM1 polygon names. 83 rows; covers
the internationally-recognized federal subjects only. Crimea, Sevastopol, and
the four 2022-claimed territories are excluded by design.

| column | description |
|---|---|
| `federal_subject` | English name, full formal form ("the Republic of X", "X Oblast", etc.) |
| `federal_subject_ru` | Russian-language name as published by Mediazona |
| `iso_3166_2` | ISO 3166-2:RU code |
| `gadm_name_1` | NAME_1 field in GADM 4.1 Russia ADM1 boundaries (https://gadm.org) |

---

## russia_regional_casualties_may_2026.csv

Per-federal-subject confirmed Russian military death counts from the Mediazona
x BBC Russian Service confirmed-death tracker, scraped from 200.zona.media on
2026-05-15. Cumulative count since February 2022. Sorted by casualties per
100,000 residents (descending).

| column | description |
|---|---|
| `federal_subject` | English name |
| `federal_subject_ru` | Russian name |
| `iso_3166_2` | ISO code |
| `casualties_total` | confirmed deaths attributed to this federal subject by Mediazona |
| `population_2025` | Rosstat 2025 population estimate |
| `casualties_per_100k` | `casualties_total` divided by `population_2025`, times 100,000 |
| `as_of_date` | 2026-05-15 (scrape date) |
| `source` | description string |

**Important caveats:**
- This is a lower bound on actual deaths. Mediazona's count captures only
  losses for which an obituary, social-media notice, or regional-government
  announcement has reached the project's volunteer compilers.
- Mediazona's published estimate places rural losses at ~57,000 and urban
  losses at ~123,000 of the ~180,000 deaths the project has been able to
  trace to specific settlements. Rural casualties are believed to be
  underrepresented.
- Population denominators are 2025 estimates and do not adjust for in-flight
  demographic change since 2022 (wartime migration, demographic shifts).

---

## russia_regional_enlistment_bonus_april_2026.csv

Cross-section of regional one-time enlistment-bonus levels as of April 2026,
plus the wage-years and headroom ratios computed from the underlying data.

| column | description |
|---|---|
| `federal_subject` / `federal_subject_ru` / `iso_3166_2` | as above |
| `total_bonus_rub` | sum of all components paid to a recruit on signing |
| `regional_bonus_rub` | the regional-government-controlled component |
| `federal_floor_rub` | the federally-mandated minimum (400,000 RUB standard; higher in border-zone subjects) |
| `annual_median_wage_rub` | Rosstat 2025 Jan-Nov median monthly wage x 12 |
| `bonus_in_wage_years` | `total_bonus_rub` / `annual_median_wage_rub` |
| `retrenchment_headroom_rub` | `total_bonus_rub` - `federal_floor_rub`; the regional supplement above the federal floor (i.e. the maximum amount the regional government could cut without dropping below the federal mandate) |
| `regional_share_of_total` | `retrenchment_headroom_rub` / `total_bonus_rub` |
| `as_of_date` | 2026-04-23 (Wayback snapshot date for the gogov.ru cross-section) |
| `source` | description string |

**Note:** This panel is built from the Janis Kluge / SWP comparative table
hosted at gogov.ru/articles/contract-payroll. Kluge's compilation is the
single best public source for cross-federal-subject bonus data; ISW's
post-mid-2025 national-average citations are downstream of this dataset.

---

## russia_regional_enlistment_bonus_timeseries_2024_2026.csv

Time-series of named bonus-level announcements from ISW Force Generation
Updates, ISW ROCA assessments, and Wayback-derived gogov.ru snapshots,
covering July 2024 through April 2026. ~50 observations.

| column | description |
|---|---|
| `federal_subject` / `federal_subject_ru` / `iso_3166_2` | as above |
| `announcement_date` | date of the regional governor announcement or the snapshot containing the change |
| `bonus_amount_rub` | the total advertised bonus on that date |
| `source_outlet` / `source_url` / `notes` | provenance (where available) |

**Note on dating:** Where the announcement date is derived from a Wayback
snapshot boundary rather than an explicit governor announcement, the date
is approximate at the day-of-month resolution. Ruble amounts are reliable
even when dates are approximate.

---

## russia_mediazona_settlements_geocoded.csv

Per-settlement Mediazona casualty counts joined to GeoNames Russia
populated-place entries. ~26,600 settlement-level rows; 77.5% matched by
count and 94.1% matched by casualty volume to a GeoNames entry with
coordinates and population. Built by scraping Mediazona's per-region
"/<REGION>/населенные_пункты.html" pages on 2026-05-15.

| column | description |
|---|---|
| `federal_subject_ru` | Russian federal-subject name |
| `settlement_ru_raw` | settlement name as Mediazona spells it |
| `casualties` | confirmed deaths attributed to this settlement by Mediazona |
| `geonameid` | GeoNames ID (null if unmatched) |
| `geoname_cyrillic` | canonical Russian-language form per GeoNames |
| `geoname_latin` | Latin-transliteration form per GeoNames (their primary name field) |
| `latitude` / `longitude` | WGS84 decimal degrees |
| `population` | GeoNames-reported settlement population (often older than 2020; treat as order-of-magnitude) |
| `raion_ru` | Russian municipal-district (raion) name from OSM admin_level=6 polygons, assigned via point-in-polygon spatial join on the lat/lon. Empty for federal cities (Moscow / St. Petersburg) which don't have raion-level subdivisions in this dataset. |
| `oktmo_8` | 8-digit raion-level OKTMO code from the Rosstat Общероссийский классификатор территорий муниципальных образований (2026-05-01 vintage). Joined by name-matching `raion_ru` to the classifier within the federal subject. |
| `match_type` | `exact_unique`, `exact_multi_N_picked_largest`, `fuzzy_0.XX`, or `no_match` |

**Matching methodology:** within-federal-subject lookup keyed by normalized
Cyrillic name. GeoNames indexes each settlement under all of its Cyrillic
alternate names (Moscow appears under Москва, Маскав, Мæскуы, etc.), so the
match catches Russian-language and non-Russian-Cyrillic spellings alike.
When multiple GeoNames entries match the same (admin1, normalized-name) key,
the highest-population candidate is picked. The residual is fuzzy-matched
at ≥0.90 similarity within-federal-subject.

The 22.5% of settlement-level rows still unmatched at the lat/lon step are
overwhelmingly small settlements with 1–5 confirmed deaths each, accounting
for ~5.9% of total casualty volume.

**Coverage summary:**
- **94.1%** of total casualty volume matched with lat/lon + GeoNames ID
- **91.2%** of total casualty volume also has a raion-level admin name
- **85.8%** of total casualty volume also has an 8-digit Rosstat OKTMO code

OKTMO was added by name-joining `raion_ru` to the Rosstat Общероссийский
классификатор территорий муниципальных образований (May 2026 vintage from
rosstat.gov.ru/opendata/7708234640-oktmo). Each Russian raion has a unique
OKTMO code; the 8-digit form here is the raion-level entry. Joining
`russia_mediazona_settlements_geocoded.csv` to Rosstat's municipal-level
economic data is now a straightforward pandas merge on `oktmo_8`.

---

## russia_monotown_casualties.csv

Russian government-designated monotowns (моногорода) joined to Mediazona
casualty counts. Built from the 2014 Decree #1398-r monotown registry as
maintained on Russian Wikipedia (318 settlements). 246 matched to Mediazona
data (77.4%); the unmatched 72 are mostly small (1K–10K population) and
likely have zero confirmed deaths.

| column | description |
|---|---|
| `settlement_ru` | canonical monotown name per registry |
| `federal_subject_ru` | federal subject containing it |
| `population` | Wikipedia/Rosstat population estimate |
| `casualties` | Mediazona confirmed deaths in this settlement |
| `settlement_ru_raw` | the spelling Mediazona uses (may differ slightly from registry) |
| `casualties_per_100k` | casualties / population × 100,000 |

**Headline finding from this dataset:** the 246 matched monotowns have a
pooled casualty rate of 180.2 per 100,000 residents, vs 143.5 per 100,000
for non-monotown federal-subject populations — a rate ratio of 1.26
(95% CI [1.24, 1.27], p ≈ 0). This is descriptive, not causal — monotowns
skew larger than the average Russian settlement and Mediazona's casualty
data also skews urban, so some of the lift is plausibly mechanical
(urban over-reporting) rather than monotown-specific. A within-population-
bin comparison would sharpen the claim.

---

## Methodology notes worth knowing

- **Federal-floor variation.** The standard federal floor is 400,000 RUB per
  signature. Some federal subjects show a higher federal-floor component in
  the gogov.ru data (Belgorod at 900,000 RUB is the most prominent example).
  This plausibly reflects border-zone supplements. The `retrenchment_headroom_rub`
  calculation conservatively uses the higher floor where it exists.
- **The 2022-claimed territories** (DPR, LPR, Zaporizhzhia, Kherson) are
  included in the underlying gogov.ru data but excluded from these CSVs to
  align with internationally-recognized boundaries (and with ISO 3166-2 /
  GADM 4.1, which do not assign codes/geometries to them). Same applies to
  Crimea and Sevastopol.
- **Casualty data is a lower bound on actual deaths**, not a quota measure.
  Mediazona's tracker is a proxy for regional recruitment volume, but
  imperfect.

If you spot a data issue or want a different cut of the data, ping me.

Matthew Degtyar
matthew.degtyar [at] gmail.com
"""
    out = SHARE / "README.md"
    out.write_text(md)
    print(f"wrote {out}")


def build_geocoded_settlements() -> None:
    """Copy the per-settlement geocoded + raion + OKTMO CSV into share/."""
    src = PROC / "mediazona_settlements_geocoded_oktmo.csv"
    dst = SHARE / "russia_mediazona_settlements_geocoded.csv"
    df = pd.read_csv(src)
    cols = ["federal_subject_ru", "settlement_ru_raw", "casualties",
            "geonameid", "geoname_cyrillic", "geoname_latin",
            "latitude", "longitude", "population", "raion_ru",
            "oktmo_8", "match_type"]
    df[cols].to_csv(dst, index=False)
    print(f"wrote {dst} ({len(df):,} rows)")


def build_monotown_results() -> None:
    """Copy the monotown-analysis matched table into share/."""
    src = PROC / "monotown_matched.csv"
    dst = SHARE / "russia_monotown_casualties.csv"
    df = pd.read_csv(src)
    # Drop Crimea/Sevastopol/2022-annexed to match the rest of the bundle's
    # internationally-recognized scope.
    excluded = {"Республика Крым", "Севастополь", "Донецкая Народная Республика",
                "Луганская Народная Республика", "Запорожская область",
                "Херсонская область"}
    before = len(df)
    df = df[~df["federal_subject_ru"].isin(excluded)]
    if before - len(df):
        print(f"  excluded {before - len(df)} rows in disputed-territory federal subjects")
    df["casualties_per_100k"] = (df["casualties"] / df["population"] * 100_000).round(2)
    df = df.sort_values("casualties_per_100k", ascending=False)
    df.to_csv(dst, index=False)
    print(f"wrote {dst} ({len(df):,} rows)")


def main() -> None:
    lookup = build_lookup()
    build_casualties(lookup)
    build_bonus_cross_section(lookup)
    build_bonus_timeseries(lookup)
    build_geocoded_settlements()
    build_monotown_results()
    build_readme()


if __name__ == "__main__":
    main()
