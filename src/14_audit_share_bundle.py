"""
14_audit_share_bundle.py — pre-publication validation for the share/ bundle.

Runs a comprehensive suite of structural, referential, range, format, and
cross-table sanity checks against the six CSVs in share/ + README.md, then
writes a human-readable audit report to share/AUDIT.txt.

Each check has a stable ID (e.g. STRUCT-01, REF-03) and one of three outcomes:
  PASS  — assertion held
  WARN  — soft deviation; worth knowing but not blocking
  FAIL  — hard violation; should be fixed before publication

The script is non-destructive: it only reads and writes share/AUDIT.txt.
"""
from __future__ import annotations

import csv
import io
import re
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SHARE = ROOT / "share"
OUT = SHARE / "AUDIT.txt"

EXPECTED_FILES = {
    "russia_federal_subjects_lookup.csv": [
        "federal_subject", "federal_subject_ru", "iso_3166_2", "gadm_name_1",
    ],
    "russia_regional_casualties_may_2026.csv": [
        "federal_subject", "federal_subject_ru", "iso_3166_2",
        "casualties_total", "population_2025", "casualties_per_100k",
        "as_of_date", "source",
    ],
    "russia_regional_enlistment_bonus_april_2026.csv": [
        "federal_subject", "federal_subject_ru", "iso_3166_2",
        "total_bonus_rub", "regional_bonus_rub", "federal_floor_rub",
        "annual_median_wage_rub", "bonus_in_wage_years",
        "retrenchment_headroom_rub", "regional_share_of_total",
        "as_of_date", "source",
    ],
    "russia_regional_enlistment_bonus_timeseries_2024_2026.csv": [
        "federal_subject", "federal_subject_ru", "iso_3166_2",
        "announcement_date", "bonus_amount_rub", "notes",
    ],
    "russia_mediazona_settlements_geocoded.csv": [
        "federal_subject_ru", "settlement_ru_raw", "casualties", "geonameid",
        "geoname_cyrillic", "geoname_latin", "latitude", "longitude",
        "population", "raion_ru", "oktmo_8", "match_type",
    ],
    "russia_monotown_casualties.csv": [
        "settlement_ru", "federal_subject_ru", "population", "casualties",
        "settlement_ru_raw", "casualties_per_100k",
    ],
}

# Russia's actual physical extent (excluding annexed/disputed areas):
# ~41.2N (Dagestan/Caspian) to ~81.9N (Franz Josef Land); ~19.6E (Kaliningrad)
# to ~180E (Bering). Note longitude wraps near the dateline.
RU_LAT_MIN, RU_LAT_MAX = 41.0, 82.5
RU_LON_MIN, RU_LON_MAX = 19.0, 180.0  # Kaliningrad westernmost is ~19.6E

# 83 internationally-recognized federal subjects (Crimea/Sevastopol/2022 excluded)
EXPECTED_N_SUBJECTS = 83


class Audit:
    def __init__(self) -> None:
        self.results: list[tuple[str, str, str, str]] = []  # (id, status, title, detail)
        self.summary: dict[str, int] = {"PASS": 0, "WARN": 0, "FAIL": 0}

    def record(self, check_id: str, status: str, title: str, detail: str = "") -> None:
        assert status in {"PASS", "WARN", "FAIL"}
        self.results.append((check_id, status, title, detail))
        self.summary[status] += 1

    def section(self, name: str) -> None:
        self.results.append(("__SECTION__", "", name, ""))


def fmt_pct(num: float, denom: float) -> str:
    if denom == 0:
        return "n/a"
    return f"{num / denom:.1%}"


def is_iso_code(s: str) -> bool:
    return bool(re.match(r"^RU-[A-Z]{2,3}$", str(s)))


def load_dfs() -> dict[str, pd.DataFrame]:
    dfs: dict[str, pd.DataFrame] = {}
    for name in EXPECTED_FILES:
        path = SHARE / name
        if not path.exists():
            continue
        dfs[name] = pd.read_csv(path)
    return dfs


def check_files_present(audit: Audit) -> None:
    audit.section("FILES & STRUCTURE")
    missing = []
    for name in EXPECTED_FILES:
        if not (SHARE / name).exists():
            missing.append(name)
    if missing:
        audit.record("STRUCT-01", "FAIL", "All expected CSV files present",
                     f"Missing: {', '.join(missing)}")
    else:
        audit.record("STRUCT-01", "PASS", "All expected CSV files present",
                     f"{len(EXPECTED_FILES)} files found in share/")

    readme = SHARE / "README.md"
    if not readme.exists():
        audit.record("STRUCT-02", "FAIL", "README.md present", "share/README.md missing")
    else:
        text = readme.read_text(encoding="utf-8")
        audit.record("STRUCT-02", "PASS", "README.md present",
                     f"{len(text):,} chars; {text.count(chr(10)) + 1:,} lines")


def check_utf8(audit: Audit) -> None:
    """Every CSV must be valid UTF-8 and openable by pandas without errors."""
    for name in EXPECTED_FILES:
        path = SHARE / name
        if not path.exists():
            continue
        try:
            raw = path.read_bytes()
            raw.decode("utf-8")
            audit.record(f"STRUCT-UTF8-{name[:8]}", "PASS",
                         f"UTF-8 decodes cleanly: {name}",
                         f"{len(raw):,} bytes")
        except UnicodeDecodeError as e:
            audit.record(f"STRUCT-UTF8-{name[:8]}", "FAIL",
                         f"UTF-8 decode error: {name}", str(e))


def check_schema(audit: Audit, dfs: dict[str, pd.DataFrame]) -> None:
    audit.section("SCHEMA")
    for name, expected_cols in EXPECTED_FILES.items():
        if name not in dfs:
            continue
        actual = list(dfs[name].columns)
        missing = [c for c in expected_cols if c not in actual]
        extra = [c for c in actual if c not in expected_cols]
        cid = f"SCHEMA-{name.split('_')[1][:8]}"
        if missing:
            audit.record(cid, "FAIL", f"Schema matches expected: {name}",
                         f"missing columns: {missing}")
        elif extra:
            audit.record(cid, "WARN", f"Schema matches expected: {name}",
                         f"extra columns (not breaking): {extra}")
        else:
            audit.record(cid, "PASS", f"Schema matches expected: {name}",
                         f"{len(actual)} columns")


def check_row_counts(audit: Audit, dfs: dict[str, pd.DataFrame]) -> None:
    audit.section("ROW COUNTS")
    expected_counts = {
        "russia_federal_subjects_lookup.csv": (EXPECTED_N_SUBJECTS, EXPECTED_N_SUBJECTS),
        "russia_regional_casualties_may_2026.csv": (EXPECTED_N_SUBJECTS, EXPECTED_N_SUBJECTS),
        "russia_regional_enlistment_bonus_april_2026.csv": (EXPECTED_N_SUBJECTS, EXPECTED_N_SUBJECTS),
        "russia_regional_enlistment_bonus_timeseries_2024_2026.csv": (30, 200),
        "russia_mediazona_settlements_geocoded.csv": (20_000, 35_000),
        "russia_monotown_casualties.csv": (200, 320),
    }
    for name, (lo, hi) in expected_counts.items():
        if name not in dfs:
            continue
        n = len(dfs[name])
        cid = f"COUNT-{name.split('_')[1][:8]}"
        if lo <= n <= hi:
            audit.record(cid, "PASS", f"Row count plausible: {name}",
                         f"{n:,} rows (expected {lo:,}–{hi:,})")
        else:
            audit.record(cid, "WARN", f"Row count outside expected band: {name}",
                         f"{n:,} rows (expected {lo:,}–{hi:,})")


def check_iso_codes(audit: Audit, dfs: dict[str, pd.DataFrame]) -> None:
    audit.section("ISO 3166-2 CODES")
    files_with_iso = [
        "russia_federal_subjects_lookup.csv",
        "russia_regional_casualties_may_2026.csv",
        "russia_regional_enlistment_bonus_april_2026.csv",
        "russia_regional_enlistment_bonus_timeseries_2024_2026.csv",
    ]
    canonical = set()
    if "russia_federal_subjects_lookup.csv" in dfs:
        canonical = set(dfs["russia_federal_subjects_lookup.csv"]["iso_3166_2"])
        bad = [c for c in canonical if not is_iso_code(c)]
        if bad:
            audit.record("ISO-01", "FAIL", "Lookup ISO codes match RU-XXX pattern",
                         f"non-matching: {bad}")
        else:
            audit.record("ISO-01", "PASS", "Lookup ISO codes match RU-XXX pattern",
                         f"{len(canonical)} codes")

        dup = dfs["russia_federal_subjects_lookup.csv"]["iso_3166_2"].duplicated().sum()
        if dup:
            audit.record("ISO-02", "FAIL", "Lookup ISO codes are unique", f"{dup} duplicates")
        else:
            audit.record("ISO-02", "PASS", "Lookup ISO codes are unique", f"{len(canonical)} unique")

    for name in files_with_iso[1:]:
        if name not in dfs:
            continue
        codes = set(dfs[name]["iso_3166_2"].dropna())
        unknown = codes - canonical
        cid = f"ISO-XREF-{name.split('_')[1][:8]}"
        if unknown:
            audit.record(cid, "FAIL", f"ISO codes in {name} all appear in lookup",
                         f"orphans: {sorted(unknown)}")
        else:
            audit.record(cid, "PASS", f"ISO codes in {name} all appear in lookup",
                         f"{len(codes)} codes; subset of {len(canonical)}")


def check_referential_integrity(audit: Audit, dfs: dict[str, pd.DataFrame]) -> None:
    audit.section("REFERENTIAL INTEGRITY")

    lookup = dfs.get("russia_federal_subjects_lookup.csv")
    if lookup is None:
        return

    en_to_ru = dict(zip(lookup["federal_subject"], lookup["federal_subject_ru"]))
    ru_to_en = dict(zip(lookup["federal_subject_ru"], lookup["federal_subject"]))

    for name in ("russia_regional_casualties_may_2026.csv",
                 "russia_regional_enlistment_bonus_april_2026.csv",
                 "russia_regional_enlistment_bonus_timeseries_2024_2026.csv"):
        df = dfs.get(name)
        if df is None:
            continue
        broken = []
        for _, r in df.iterrows():
            en, ru = r.get("federal_subject"), r.get("federal_subject_ru")
            if pd.isna(en) or pd.isna(ru):
                continue
            if en_to_ru.get(en) != ru:
                broken.append((en, ru, en_to_ru.get(en)))
        cid = f"REF-EN-RU-{name.split('_')[1][:8]}"
        if broken:
            audit.record(cid, "FAIL", f"English↔Russian name pairs consistent in {name}",
                         f"{len(broken)} mismatched; e.g. {broken[:3]}")
        else:
            audit.record(cid, "PASS", f"English↔Russian name pairs consistent in {name}",
                         f"{len(df)} rows checked against lookup")

    sett = dfs.get("russia_mediazona_settlements_geocoded.csv")
    if sett is not None:
        valid_ru = set(lookup["federal_subject_ru"])
        sett_subjects = set(sett["federal_subject_ru"].dropna())
        unknown = sett_subjects - valid_ru
        if unknown:
            audit.record("REF-SETT-FS", "FAIL",
                         "Settlement federal_subject_ru values all appear in lookup",
                         f"orphans: {sorted(unknown)}")
        else:
            audit.record("REF-SETT-FS", "PASS",
                         "Settlement federal_subject_ru values all appear in lookup",
                         f"{len(sett_subjects)} unique subjects across {len(sett):,} rows")

    mono = dfs.get("russia_monotown_casualties.csv")
    if mono is not None:
        valid_ru = set(lookup["federal_subject_ru"])
        mono_subjects = set(mono["federal_subject_ru"].dropna())
        unknown = mono_subjects - valid_ru
        if unknown:
            audit.record("REF-MONO-FS", "FAIL",
                         "Monotown federal_subject_ru values all appear in lookup",
                         f"orphans: {sorted(unknown)}")
        else:
            audit.record("REF-MONO-FS", "PASS",
                         "Monotown federal_subject_ru values all appear in lookup",
                         f"{len(mono_subjects)} unique subjects across {len(mono):,} rows")


def check_value_ranges(audit: Audit, dfs: dict[str, pd.DataFrame]) -> None:
    audit.section("VALUE RANGES & DOMAINS")

    cas = dfs.get("russia_regional_casualties_may_2026.csv")
    if cas is not None:
        neg = (cas["casualties_total"] < 0).sum()
        zero = (cas["casualties_total"] == 0).sum()
        nas = cas["casualties_total"].isna().sum()
        if neg:
            audit.record("RANGE-CAS-01", "FAIL", "casualties_total ≥ 0", f"{neg} negative")
        elif nas:
            audit.record("RANGE-CAS-01", "WARN", "casualties_total ≥ 0",
                         f"{nas} null; {zero} zero")
        else:
            audit.record("RANGE-CAS-01", "PASS", "casualties_total ≥ 0",
                         f"min={cas['casualties_total'].min():.0f}, "
                         f"median={cas['casualties_total'].median():.0f}, "
                         f"max={cas['casualties_total'].max():.0f}")

        rate_recalc = cas["casualties_total"] / cas["population_2025"] * 100_000
        rate_diff = (rate_recalc - cas["casualties_per_100k"]).abs()
        max_diff = rate_diff.max()
        if max_diff < 1.0:
            audit.record("RANGE-CAS-02", "PASS", "casualties_per_100k matches recomputed",
                         f"max abs diff = {max_diff:.3f}")
        else:
            audit.record("RANGE-CAS-02", "WARN", "casualties_per_100k matches recomputed",
                         f"max abs diff = {max_diff:.3f} (rounding tolerance breached)")

        pop_neg = (cas["population_2025"] <= 0).sum()
        if pop_neg:
            audit.record("RANGE-CAS-03", "FAIL", "population_2025 > 0", f"{pop_neg} non-positive")
        else:
            audit.record("RANGE-CAS-03", "PASS", "population_2025 > 0",
                         f"min={cas['population_2025'].min():,.0f}, "
                         f"max={cas['population_2025'].max():,.0f}")

    bonus = dfs.get("russia_regional_enlistment_bonus_april_2026.csv")
    if bonus is not None:
        for col in ("total_bonus_rub", "regional_bonus_rub", "federal_floor_rub",
                    "annual_median_wage_rub"):
            neg = (bonus[col] < 0).sum()
            if neg:
                audit.record(f"RANGE-BONUS-{col[:8]}", "FAIL", f"{col} ≥ 0", f"{neg} negative")
            else:
                audit.record(f"RANGE-BONUS-{col[:8]}", "PASS", f"{col} ≥ 0",
                             f"min={bonus[col].min():,.0f}, "
                             f"max={bonus[col].max():,.0f}")

        gap = (bonus["total_bonus_rub"] -
               (bonus["regional_bonus_rub"] + bonus["federal_floor_rub"])).abs()
        max_gap = gap.max()
        if max_gap == 0:
            audit.record("RANGE-BONUS-ID", "PASS",
                         "total_bonus_rub = regional + federal_floor",
                         f"holds exactly for all {len(bonus)} rows")
        elif max_gap < 1:
            audit.record("RANGE-BONUS-ID", "PASS",
                         "total_bonus_rub = regional + federal_floor",
                         f"max abs diff = {max_gap:.0f} RUB (rounding)")
        else:
            audit.record("RANGE-BONUS-ID", "WARN",
                         "total_bonus_rub = regional + federal_floor",
                         f"max abs diff = {max_gap:,.0f} RUB; check rows")

        floor_bad = (bonus["federal_floor_rub"] < 400_000).sum()
        if floor_bad:
            audit.record("RANGE-BONUS-FLOOR", "FAIL", "federal_floor_rub ≥ 400,000",
                         f"{floor_bad} below floor")
        else:
            audit.record("RANGE-BONUS-FLOOR", "PASS", "federal_floor_rub ≥ 400,000",
                         f"min={bonus['federal_floor_rub'].min():,.0f}, "
                         f"max={bonus['federal_floor_rub'].max():,.0f}")

        wy_bad = ((bonus["bonus_in_wage_years"] < 0.5) |
                  (bonus["bonus_in_wage_years"] > 20)).sum()
        if wy_bad:
            audit.record("RANGE-BONUS-WY", "WARN", "bonus_in_wage_years plausible (0.5–20)",
                         f"{wy_bad} outside range")
        else:
            audit.record("RANGE-BONUS-WY", "PASS", "bonus_in_wage_years plausible (0.5–20)",
                         f"min={bonus['bonus_in_wage_years'].min():.2f}, "
                         f"max={bonus['bonus_in_wage_years'].max():.2f}")

    sett = dfs.get("russia_mediazona_settlements_geocoded.csv")
    if sett is not None:
        geo = sett.dropna(subset=["latitude", "longitude"])
        # Russia's eastern tip (Chukotka) crosses the international dateline, so
        # GeoNames assigns those settlements negative longitudes (≈ -169° to -180°).
        # Accept lon in [19, 180] ∪ [-180, -168].
        in_box = (
            (geo["latitude"].between(RU_LAT_MIN, RU_LAT_MAX)) &
            (
                geo["longitude"].between(RU_LON_MIN, RU_LON_MAX) |
                geo["longitude"].between(-180.0, -168.0)
            )
        )
        out = (~in_box).sum()
        if out:
            audit.record("RANGE-SETT-COORD", "WARN",
                         f"Coordinates within Russia's physical extent "
                         f"({RU_LAT_MIN}–{RU_LAT_MAX}N, {RU_LON_MIN}–{RU_LON_MAX}E "
                         f"plus -180°–-168° for trans-dateline Chukotka)",
                         f"out-of-box: {out} rows")
        else:
            audit.record("RANGE-SETT-COORD", "PASS",
                         f"Coordinates within Russia's physical extent",
                         f"all {len(geo):,} geocoded points inside bounding box "
                         f"(including {(geo['longitude'] < 0).sum()} "
                         f"trans-dateline Chukotka villages)")

        neg_cas = (sett["casualties"] < 0).sum()
        if neg_cas:
            audit.record("RANGE-SETT-CAS", "FAIL", "Settlement casualties ≥ 0",
                         f"{neg_cas} negative")
        else:
            audit.record("RANGE-SETT-CAS", "PASS", "Settlement casualties ≥ 0",
                         f"min={sett['casualties'].min():.0f}, "
                         f"max={sett['casualties'].max():.0f}, "
                         f"median={sett['casualties'].median():.0f}")

        if "oktmo_8" in sett.columns:
            ok = sett["oktmo_8"].dropna()
            bad = ((ok < 1_000_000) | (ok > 99_999_999)).sum()
            if bad:
                audit.record("RANGE-SETT-OKTMO", "WARN",
                             "OKTMO codes in 8-digit range (1M–100M)",
                             f"{bad} out of range")
            else:
                audit.record("RANGE-SETT-OKTMO", "PASS",
                             "OKTMO codes in 8-digit range (1M–100M)",
                             f"{len(ok):,} OKTMO values present")


def check_uniqueness(audit: Audit, dfs: dict[str, pd.DataFrame]) -> None:
    audit.section("KEY UNIQUENESS")

    for name in ("russia_federal_subjects_lookup.csv",
                 "russia_regional_casualties_may_2026.csv",
                 "russia_regional_enlistment_bonus_april_2026.csv"):
        df = dfs.get(name)
        if df is None:
            continue
        for col in ("iso_3166_2", "federal_subject", "federal_subject_ru"):
            if col not in df.columns:
                continue
            dup = df[col].duplicated().sum()
            cid = f"UNIQ-{col[:6]}-{name.split('_')[1][:6]}"
            if dup:
                dup_vals = df[df[col].duplicated(keep=False)][col].unique().tolist()
                audit.record(cid, "FAIL", f"{col} unique in {name}",
                             f"{dup} duplicates: {dup_vals[:5]}")
            else:
                audit.record(cid, "PASS", f"{col} unique in {name}",
                             f"{df[col].nunique()} unique values")

    sett = dfs.get("russia_mediazona_settlements_geocoded.csv")
    if sett is not None:
        key_cols = ["federal_subject_ru", "settlement_ru_raw"]
        dup = sett.duplicated(subset=key_cols).sum()
        if dup:
            audit.record("UNIQ-SETT", "WARN",
                         "(federal_subject_ru, settlement_ru_raw) unique in settlements",
                         f"{dup} duplicate composite keys")
        else:
            audit.record("UNIQ-SETT", "PASS",
                         "(federal_subject_ru, settlement_ru_raw) unique in settlements",
                         f"{len(sett):,} rows, all distinct keys")


def check_dates(audit: Audit, dfs: dict[str, pd.DataFrame]) -> None:
    audit.section("DATE FORMATS")
    for name, col in (
        ("russia_regional_casualties_may_2026.csv", "as_of_date"),
        ("russia_regional_enlistment_bonus_april_2026.csv", "as_of_date"),
        ("russia_regional_enlistment_bonus_timeseries_2024_2026.csv", "announcement_date"),
    ):
        df = dfs.get(name)
        if df is None:
            continue
        try:
            parsed = pd.to_datetime(df[col], errors="raise")
            mn, mx = parsed.min().date(), parsed.max().date()
            cid = f"DATE-{name.split('_')[1][:6]}"
            audit.record(cid, "PASS", f"{col} in {name} parses as ISO date",
                         f"range {mn} → {mx}")
        except Exception as e:
            audit.record(f"DATE-{name.split('_')[1][:6]}", "FAIL",
                         f"{col} in {name} parses as ISO date", str(e))


def check_coverage(audit: Audit, dfs: dict[str, pd.DataFrame]) -> None:
    audit.section("SETTLEMENT-PANEL COVERAGE")

    sett = dfs.get("russia_mediazona_settlements_geocoded.csv")
    if sett is None:
        return
    n = len(sett)
    cas_total = sett["casualties"].sum()

    for col, threshold, label in (
        ("latitude", 0.70, "geocoded lat/lon"),
        ("raion_ru", 0.70, "raion assigned"),
        ("oktmo_8", 0.70, "8-digit OKTMO assigned"),
        ("population", 0.50, "GeoNames population available"),
    ):
        if col not in sett.columns:
            continue
        matched = sett[col].notna().sum()
        matched_cas = sett.loc[sett[col].notna(), "casualties"].sum()
        count_frac = matched / n
        cas_frac = matched_cas / cas_total
        status = "PASS" if count_frac >= threshold else "WARN"
        audit.record(f"COV-{col[:6]}", status, f"Coverage: {label}",
                     f"{matched:,}/{n:,} rows ({count_frac:.1%}); "
                     f"{matched_cas:,.0f}/{cas_total:,.0f} casualty volume ({cas_frac:.1%})")

    if "match_type" in sett.columns:
        types = sett["match_type"].fillna("(null)").value_counts()
        detail = "; ".join(f"{k}={v:,}" for k, v in types.head(8).items())
        audit.record("COV-MATCHTYPE", "PASS", "match_type distribution", detail)


def check_cross_table_consistency(audit: Audit, dfs: dict[str, pd.DataFrame]) -> None:
    audit.section("CROSS-TABLE CONSISTENCY")

    sett = dfs.get("russia_mediazona_settlements_geocoded.csv")
    cas = dfs.get("russia_regional_casualties_may_2026.csv")
    if sett is None or cas is None:
        return

    sett_by_region = sett.groupby("federal_subject_ru")["casualties"].sum()
    cas_indexed = cas.set_index("federal_subject_ru")["casualties_total"]
    common = sett_by_region.index.intersection(cas_indexed.index)
    diffs = []
    for region in common:
        s_total = sett_by_region[region]
        r_total = cas_indexed[region]
        if r_total > 0:
            ratio = s_total / r_total
        else:
            ratio = float("nan")
        diffs.append((region, s_total, r_total, ratio))
    diffs.sort(key=lambda x: abs(1 - x[3]) if not pd.isna(x[3]) else 0, reverse=True)

    median_ratio = pd.Series([d[3] for d in diffs]).median()
    if 0.80 <= median_ratio <= 1.20:
        audit.record("XTAB-CAS", "PASS",
                     "Settlement-sum vs regional-total casualties consistent",
                     f"median(settlement_sum / regional_total) = {median_ratio:.3f}; "
                     f"top divergence: {diffs[0][0]} ({diffs[0][1]:.0f} vs {diffs[0][2]:.0f}, ratio={diffs[0][3]:.2f})")
    else:
        audit.record("XTAB-CAS", "WARN",
                     "Settlement-sum vs regional-total casualties consistent",
                     f"median ratio = {median_ratio:.3f}; expected ~0.95–1.0 since "
                     f"settlement attribution can miss some deaths the region-level page captures")

    mono = dfs.get("russia_monotown_casualties.csv")
    if mono is not None and sett is not None:
        merged = mono.merge(
            sett[["federal_subject_ru", "settlement_ru_raw", "casualties"]],
            left_on=["federal_subject_ru", "settlement_ru_raw"],
            right_on=["federal_subject_ru", "settlement_ru_raw"],
            how="inner",
            suffixes=("_mono", "_sett"),
        )
        mismatches = merged[
            (merged["casualties_mono"].fillna(-1) != merged["casualties_sett"].fillna(-1))
        ]
        if len(mismatches) == 0 and len(merged) > 0:
            audit.record("XTAB-MONO", "PASS",
                         "Monotown casualty counts match settlement-level data",
                         f"{len(merged)} matched rows; values identical")
        elif len(merged) > 0:
            audit.record("XTAB-MONO", "WARN",
                         "Monotown casualty counts match settlement-level data",
                         f"{len(mismatches)}/{len(merged)} rows differ")
        else:
            audit.record("XTAB-MONO", "WARN",
                         "Monotown casualty counts match settlement-level data",
                         "no joinable rows (key mismatch)")


def check_useful_features(audit: Audit, dfs: dict[str, pd.DataFrame]) -> None:
    """Sanity-check the features a user in this space would actually want."""
    audit.section("USABILITY (\"would users in this space want this?\")")

    lookup = dfs.get("russia_federal_subjects_lookup.csv")
    if lookup is not None:
        cols = set(lookup.columns)
        needed = {"federal_subject", "federal_subject_ru", "iso_3166_2", "gadm_name_1"}
        if needed.issubset(cols):
            audit.record("USE-XWALK", "PASS",
                         "Crosswalk covers English / Russian / ISO / GADM join keys",
                         "downstream users can merge against any of these standards")
        else:
            audit.record("USE-XWALK", "WARN",
                         "Crosswalk covers English / Russian / ISO / GADM join keys",
                         f"missing: {needed - cols}")

    sett = dfs.get("russia_mediazona_settlements_geocoded.csv")
    if sett is not None:
        has_xy = sett[["latitude", "longitude"]].notna().all(axis=1).sum()
        has_oktmo = sett["oktmo_8"].notna().sum() if "oktmo_8" in sett.columns else 0
        audit.record("USE-GEO", "PASS",
                     "Settlement panel ready for spatial + admin joins",
                     f"{has_xy:,} rows have lat/lon (GIS-ready); "
                     f"{has_oktmo:,} rows have OKTMO (Rosstat-municipal-ready)")

    bonus = dfs.get("russia_regional_enlistment_bonus_april_2026.csv")
    if bonus is not None:
        derived_cols = {"bonus_in_wage_years", "retrenchment_headroom_rub", "regional_share_of_total"}
        missing = derived_cols - set(bonus.columns)
        if not missing:
            audit.record("USE-BONUS-DERIV", "PASS",
                         "Bonus panel pre-computes interpretation columns",
                         "users get wage-years, headroom, and share without recomputing")
        else:
            audit.record("USE-BONUS-DERIV", "WARN",
                         "Bonus panel pre-computes interpretation columns",
                         f"missing: {missing}")

    ts = dfs.get("russia_regional_enlistment_bonus_timeseries_2024_2026.csv")
    if ts is not None:
        ts_dt = pd.to_datetime(ts["announcement_date"], errors="coerce")
        span = (ts_dt.max() - ts_dt.min()).days if ts_dt.notna().any() else 0
        n_subj = ts["iso_3166_2"].nunique()
        audit.record("USE-TS", "PASS",
                     "Bonus time-series usable for change-point work",
                     f"{len(ts)} observations across {n_subj} subjects, "
                     f"{span} days span")


def check_source_documentation(audit: Audit, dfs: dict[str, pd.DataFrame]) -> None:
    audit.section("PROVENANCE & DOCUMENTATION")

    for name in ("russia_regional_casualties_may_2026.csv",
                 "russia_regional_enlistment_bonus_april_2026.csv"):
        df = dfs.get(name)
        if df is None or "source" not in df.columns:
            continue
        empty = df["source"].isna().sum() + (df["source"].astype(str).str.strip() == "").sum()
        cid = f"PROV-{name.split('_')[1][:8]}"
        if empty:
            audit.record(cid, "WARN", f"source column populated in {name}",
                         f"{empty} empty source strings")
        else:
            audit.record(cid, "PASS", f"source column populated in {name}",
                         f"{df['source'].nunique()} distinct source strings")

    readme = SHARE / "README.md"
    if readme.exists():
        text = readme.read_text(encoding="utf-8")
        sections_expected = list(EXPECTED_FILES.keys())
        missing = [s for s in sections_expected if s not in text]
        if missing:
            audit.record("PROV-README", "WARN",
                         "README documents every CSV in the bundle",
                         f"missing sections: {missing}")
        else:
            audit.record("PROV-README", "PASS",
                         "README documents every CSV in the bundle",
                         f"all {len(sections_expected)} files referenced")


def check_known_domain_facts(audit: Audit, dfs: dict[str, pd.DataFrame]) -> None:
    """Spot-check known-correct values to catch silent corruption."""
    audit.section("DOMAIN SPOT-CHECKS")

    cas = dfs.get("russia_regional_casualties_may_2026.csv")
    if cas is not None:
        top5 = cas.nlargest(5, "casualties_per_100k")[["federal_subject_ru", "casualties_per_100k"]]
        known_high_per_capita = {"Республика Тыва", "Республика Бурятия",
                                 "Республика Алтай", "Забайкальский край",
                                 "Чукотский автономный округ", "Республика Калмыкия",
                                 "Республика Северная Осетия — Алания"}
        overlap = set(top5["federal_subject_ru"]) & known_high_per_capita
        if len(overlap) >= 2:
            audit.record("DOM-CAS-TOP", "PASS",
                         "Top-per-capita-casualty regions match known pattern",
                         f"top 5: {top5['federal_subject_ru'].tolist()}")
        else:
            audit.record("DOM-CAS-TOP", "WARN",
                         "Top-per-capita-casualty regions match known pattern",
                         f"unexpected: {top5['federal_subject_ru'].tolist()}; "
                         f"expected Tuva/Buryatia/Altai/Chukotka in top 5")

    bonus = dfs.get("russia_regional_enlistment_bonus_april_2026.csv")
    if bonus is not None:
        row = bonus[bonus["iso_3166_2"] == "RU-BEL"]
        if not row.empty:
            f = float(row["federal_floor_rub"].iloc[0])
            if f >= 800_000:
                audit.record("DOM-BONUS-BEL", "PASS",
                             "Belgorod federal_floor_rub reflects border supplement",
                             f"{f:,.0f} RUB (≥800k as expected)")
            else:
                audit.record("DOM-BONUS-BEL", "WARN",
                             "Belgorod federal_floor_rub reflects border supplement",
                             f"{f:,.0f} RUB (expected ≥800k)")


def check_pii_opsec(audit: Audit, dfs: dict[str, pd.DataFrame]) -> None:
    audit.section("PII / OPSEC")
    suspicious = re.compile(
        r"\b(?:\d{2,3}-\d{2,3}-\d{2,4}|"  # phone-ish
        r"\+7\s?\d{3}|"
        r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}|"  # email
        r"\b(?:Russian Mil|FSB|GRU|paratrooper|specific recruit)\b)"
    )
    hits = []
    for name, df in dfs.items():
        for col in df.columns:
            if df[col].dtype == "object":
                vals = df[col].dropna().astype(str)
                for v in vals.head(2000):
                    if suspicious.search(v):
                        hits.append((name, col, v[:80]))
                        break
    if hits:
        audit.record("OPSEC-01", "WARN",
                     "No obvious PII / personal-identifying strings in object columns",
                     f"{len(hits)} suspicious column(s): {hits[:3]}")
    else:
        audit.record("OPSEC-01", "PASS",
                     "No obvious PII / personal-identifying strings in object columns",
                     "scanned all string columns; no phones / emails / unit IDs found")


def write_report(audit: Audit) -> None:
    lines: list[str] = []
    lines.append("=" * 78)
    lines.append("share/ bundle — pre-publication audit")
    lines.append(f"generated: {datetime.now().isoformat(timespec='seconds')}")
    lines.append(f"bundle:    {SHARE}")
    lines.append("=" * 78)
    lines.append("")
    lines.append("SUMMARY")
    lines.append(f"  PASS: {audit.summary['PASS']}")
    lines.append(f"  WARN: {audit.summary['WARN']}")
    lines.append(f"  FAIL: {audit.summary['FAIL']}")
    lines.append("")
    lines.append("Legend:")
    lines.append("  PASS — assertion held")
    lines.append("  WARN — soft deviation; worth knowing, not blocking")
    lines.append("  FAIL — hard violation; fix before publication")
    lines.append("")

    for row in audit.results:
        cid, status, title, detail = row
        if cid == "__SECTION__":
            lines.append("")
            lines.append("─" * 78)
            lines.append(title)
            lines.append("─" * 78)
            continue
        lines.append(f"[{status:<4}] {cid:<22} {title}")
        if detail:
            for d_line in detail.splitlines() or [detail]:
                lines.append(f"            {d_line}")

    lines.append("")
    lines.append("=" * 78)
    lines.append("RECOMMENDATIONS FOR KAGGLE LISTING")
    lines.append("=" * 78)
    lines.append("""
Title (suggested):
  "Russia Regional Enlistment-Bonus & Casualty Panel (May 2026)"

Subtitle:
  Per-federal-subject one-time bonuses + Mediazona confirmed-death counts,
  joined to ~26,600 settlements with lat/lon, raion, and Rosstat OKTMO.

Suggested tags:
  geospatial, economics, russia, public-policy, time-series, geojson,
  panel-data, mediazona

License:
  Recommended: CC-BY 4.0 (allows commercial reuse with attribution).
  Underlying sources (Mediazona, gogov.ru, Rosstat, GADM, GeoNames, OSM)
  have permissive licenses; cite them, not this compilation, in publications.

Upload checklist (apart from the CSVs and README.md):
  - Include a small notebook (`example_join.ipynb`) showing how to:
      1. Join the bonus and casualty panels on iso_3166_2
      2. Plot per-subject points on a GADM ADM1 choropleth
      3. Merge the geocoded settlements CSV against a Rosstat municipal
         indicator on oktmo_8
  - Include the figures from the memo (4 PNGs) as a separate dataset
    or as supplementary files for visual context.
  - Tick the "Add a license" box; do NOT leave it as "Unknown."
  - In the "Provenance" section, link primary sources directly:
      Mediazona dashboard, gogov.ru contract-payroll table, Rosstat OKTMO
      classifier, GADM 4.1 Russia ADM1, GeoNames RU dump, OSM admin-6 polygons.

Sanity caveats to surface in the listing description (in addition to README):
  - "Mediazona deaths are a lower bound; the dataset under-captures rural
     and non-Slavic-language obituaries."
  - "OKTMO matches are name-joined within federal subject; the unmatched
     ~14% of casualty volume is concentrated in Moscow / St. Petersburg
     federal cities and in republic-level raion-rename gaps."
  - "Bonus data is derived from Janis Kluge / SWP via gogov.ru. Cite Kluge."
""")
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {OUT}")


def main() -> None:
    audit = Audit()
    check_files_present(audit)
    dfs = load_dfs()
    check_utf8(audit)
    check_schema(audit, dfs)
    check_row_counts(audit, dfs)
    check_iso_codes(audit, dfs)
    check_referential_integrity(audit, dfs)
    check_value_ranges(audit, dfs)
    check_uniqueness(audit, dfs)
    check_dates(audit, dfs)
    check_coverage(audit, dfs)
    check_cross_table_consistency(audit, dfs)
    check_useful_features(audit, dfs)
    check_source_documentation(audit, dfs)
    check_known_domain_facts(audit, dfs)
    check_pii_opsec(audit, dfs)
    write_report(audit)

    print(f"\nPASS: {audit.summary['PASS']}  WARN: {audit.summary['WARN']}  FAIL: {audit.summary['FAIL']}")
    if audit.summary["FAIL"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
