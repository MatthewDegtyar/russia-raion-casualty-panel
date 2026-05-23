"""
02_analyze.py — build the analytical panel for the ISW enlistment-bonus memo.

Inputs (in data/raw/):
  - bonus_panel_gogov_v1.csv               (cross-section, all 89 federal subjects + 4 occupied, April 18 2026)
  - bonus_panel_v2.csv                     (time-series, ISW-documented changes 2024-2026)
  - regional_fiscal_denominators_v1.csv    (population, median wage, own-source revenue)

Outputs (in data/processed/):
  - panel_cross_section.csv
  - panel_cross_section.parquet
  - panel_timeseries.csv
  - top_bottom_summary.txt

Headline ratio: `bonus_in_wage_years = total_bonus_rub / (median_monthly_wage_rub * 12)`.
Case-study ratio: `bonus_to_per_capita_revenue = total_bonus_rub / (own_source_revenue_rub_year / population)`.
"""
from __future__ import annotations
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
PROC.mkdir(parents=True, exist_ok=True)


def load_gogov() -> pd.DataFrame:
    df = pd.read_csv(RAW / "bonus_panel_gogov_v1.csv", na_values=["", "NA", "-"])
    return df


def load_fisc() -> pd.DataFrame:
    df = pd.read_csv(
        RAW / "regional_fiscal_denominators_v1.csv",
        na_values=["", "NA"],
    )
    df["median_monthly_wage_rub"] = pd.to_numeric(df["median_monthly_wage_rub"], errors="coerce")
    df["population"] = pd.to_numeric(df["population"], errors="coerce")
    df["own_source_revenue_rub_year"] = pd.to_numeric(df["own_source_revenue_rub_year"], errors="coerce")
    df["annual_median_wage_rub"] = df["median_monthly_wage_rub"] * 12
    return df


def build_cross_section(gogov: pd.DataFrame, fisc: pd.DataFrame) -> pd.DataFrame:
    keep_fisc = [
        "federal_subject",
        "median_monthly_wage_rub",
        "annual_median_wage_rub",
        "population",
        "own_source_revenue_rub_year",
        "own_source_revenue_year",
    ]
    panel = gogov.merge(fisc[keep_fisc], on="federal_subject", how="left")
    panel["bonus_in_wage_years"] = panel["total_bonus_rub"] / panel["annual_median_wage_rub"]
    panel["own_source_revenue_per_capita_rub"] = panel["own_source_revenue_rub_year"] / panel["population"]
    panel["bonus_to_per_capita_revenue"] = panel["total_bonus_rub"] / panel["own_source_revenue_per_capita_rub"]
    return panel.sort_values("bonus_in_wage_years", ascending=False, na_position="last")


def write_summary(panel: pd.DataFrame, path: Path) -> None:
    cols_compact = [
        "federal_subject",
        "total_bonus_rub",
        "regional_bonus_rub",
        "federal_floor_rub",
        "annual_median_wage_rub",
        "bonus_in_wage_years",
        "own_source_revenue_rub_year",
        "bonus_to_per_capita_revenue",
    ]
    keep = [c for c in cols_compact if c in panel.columns]
    top = panel[keep].head(20)
    bot = panel[panel["bonus_in_wage_years"].notna()].sort_values("bonus_in_wage_years").head(20)[keep]
    case = panel[panel["bonus_to_per_capita_revenue"].notna()].sort_values("bonus_to_per_capita_revenue", ascending=False)[keep]

    with path.open("w") as f:
        with pd.option_context("display.max_columns", None, "display.width", 220, "display.float_format", "{:,.2f}".format):
            f.write("# Top 20 federal subjects by bonus-in-wage-years (current cross-section, April 2026)\n\n")
            f.write(top.to_string(index=False))
            f.write("\n\n# Bottom 20 federal subjects by bonus-in-wage-years\n\n")
            f.write(bot.to_string(index=False))
            f.write("\n\n# Case-study set: federal subjects with own-source revenue, by bonus-to-per-capita-revenue\n\n")
            f.write(case.to_string(index=False))


def main() -> None:
    gogov = load_gogov()
    fisc = load_fisc()
    panel = build_cross_section(gogov, fisc)
    panel.to_parquet(PROC / "panel_cross_section.parquet", index=False)
    panel.to_csv(PROC / "panel_cross_section.csv", index=False)
    write_summary(panel, PROC / "top_bottom_summary.txt")

    ts = pd.read_csv(RAW / "bonus_panel_v2.csv", na_values=["", "NA"])
    ts.to_parquet(PROC / "panel_timeseries.parquet", index=False)
    ts.to_csv(PROC / "panel_timeseries.csv", index=False)

    print(f"wrote panel_cross_section.csv ({len(panel)} rows)")
    print(f"  bonus_in_wage_years populated: {panel['bonus_in_wage_years'].notna().sum()}")
    print(f"  bonus_to_per_capita_revenue populated: {panel['bonus_to_per_capita_revenue'].notna().sum()}")
    print(f"wrote panel_timeseries.csv ({len(ts)} rows)")
    print(f"wrote top_bottom_summary.txt")


if __name__ == "__main__":
    main()
