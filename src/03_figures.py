"""
03_figures.py — produce the headline figures for the ISW enlistment-bonus memo.

Figure 1 (headline): scatter of bonus_in_wage_years vs annual_median_wage, log x-axis,
each point a federal subject. Shows the regressive structure of the bonus system —
low-wage regions pay multi-year-wage bonuses while high-wage regions pay sub-year bonuses.

Figure 2 (surge-retrenchment-reescalation arc): time-series for ~6 named federal subjects
that ISW has tracked across the cycle (Primorsky, Mari El, Samara, Belgorod, Chuvashia, St. Petersburg).

Outputs (in figures/):
  - fig01_bonus_vs_wages_scatter.png
  - fig02_surge_retrenchment_arc.png
"""
from __future__ import annotations
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from adjustText import adjust_text
from matplotlib.ticker import FuncFormatter

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
FIG = ROOT / "figures"
FIG.mkdir(parents=True, exist_ok=True)


def headline_scatter() -> None:
    df = pd.read_csv(PROC / "panel_cross_section.csv")
    d = df.dropna(subset=["annual_median_wage_rub", "bonus_in_wage_years"]).copy()
    # exclude occupied territories for the headline (they sit at the federal-floor only)
    d = d[~d["federal_subject"].str.contains("occupied", case=False, na=False)]

    annotate = {
        "Republic of Dagestan", "Kabardino-Balkaria", "Republic of Mari El",
        "Republic of Adygea", "Chechen Republic", "Republic of Tatarstan",
        "Samara Oblast", "Primorsky Krai", "Belgorod Oblast", "St. Petersburg (Federal City)",
        "Moscow (Federal City)", "Murmansk Oblast", "Khanty-Mansi Autonomous Okrug",
        "Yamalo-Nenets Autonomous Okrug", "Chukotka Autonomous Okrug",
        "Sverdlovsk Oblast", "Chelyabinsk Oblast", "Republic of Sakha (Yakutia)",
        "Tula Oblast",
    }

    fig, ax = plt.subplots(figsize=(11, 7.5))
    ax.scatter(d["annual_median_wage_rub"], d["bonus_in_wage_years"],
               s=42, alpha=0.55, color="#1f4e79", edgecolor="white", linewidth=0.6, zorder=3)

    # Build text labels for annotated subjects, then use adjustText to
    # automatically displace them so labels don't overlap each other or points.
    texts = []
    for _, row in d.iterrows():
        if row["federal_subject"] in annotate:
            label = (
                row["federal_subject"]
                .replace(" (Federal City)", "")
                .replace("Republic of ", "")
                .replace("Autonomous Okrug", "AO")
            )
            t = ax.text(
                row["annual_median_wage_rub"], row["bonus_in_wage_years"], label,
                fontsize=8.5, color="#222", zorder=4,
            )
            texts.append(t)

    ax.set_xscale("log")
    ax.set_xlabel("Annual median wage in region, rubles (log scale)", fontsize=10)
    ax.set_ylabel("Total bonus, expressed in years of regional median wage", fontsize=10)
    ax.set_title(
        "Russia's enlistment bonus, normalized to local wages, April 2026",
        fontsize=12, loc="center", pad=10,
    )
    # Resolve label overlaps. adjustText 1.3+ API.
    adjust_text(
        texts, ax=ax,
        force_text=(1.2, 1.5),
        force_static=(0.5, 0.7),
        force_pull=(0.005, 0.005),
        expand=(1.3, 1.5),
        iter_lim=500,
        min_arrow_len=8,
        arrowprops={"arrowstyle": "-", "color": "#888", "lw": 0.4, "alpha": 0.5},
    )
    ax.set_ylim(bottom=0)
    ax.grid(True, alpha=0.25, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    wage_fmt = FuncFormatter(lambda x, _: f"{x/1e6:.1f}M" if x >= 1e6 else f"{int(x/1e3)}K")
    ax.xaxis.set_major_formatter(wage_fmt)
    ax.xaxis.set_minor_formatter(wage_fmt)
    fig.text(
        0.5, 0.02,
        "Sources: gogov.ru contract-payroll cross-section (Wayback Apr 23 2026 snapshot, Janis Kluge / SWP); "
        "Rosstat regional median wages via Consultant.ru (2025 Jan–Nov YTD).",
        ha="center", fontsize=7.5, color="#555",
    )
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    out = FIG / "fig01_bonus_vs_wages_scatter.png"
    fig.savefig(out, dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {out}")


def surge_retrenchment_arc() -> None:
    ts = pd.read_csv(PROC / "panel_timeseries.csv")
    ts["announcement_date"] = pd.to_datetime(ts["announcement_date"], errors="coerce")
    ts["bonus_amount_rub"] = pd.to_numeric(ts["bonus_amount_rub"], errors="coerce")
    focus = [
        "Primorsky Krai", "Republic of Mari El", "Samara Oblast",
        "Belgorod Oblast", "Republic of Chuvashia", "St. Petersburg (Federal City)",
    ]
    d = ts[ts["federal_subject"].isin(focus)].dropna(subset=["bonus_amount_rub", "announcement_date"]).copy()
    d = d.sort_values(["federal_subject", "announcement_date"])

    # Enlistment bonuses are step functions: they hold at the announced value
    # until the next announcement. drawstyle="steps-post" renders that as
    # flat-then-jump, not diagonal interpolation. Extend each series flat to
    # PLOT_END so the eye sees current state for every region.
    PLOT_START = pd.Timestamp("2024-06-01")
    PLOT_END = pd.Timestamp("2026-04-30")
    FEDERAL_FLOOR = 0.4  # million rubles

    fig, ax = plt.subplots(figsize=(11, 6.5))
    palette = {
        "Primorsky Krai": "#1f4e79",
        "Republic of Mari El": "#c0504d",
        "Samara Oblast": "#9bbb59",
        "Belgorod Oblast": "#8064a2",
        "Republic of Chuvashia": "#4bacc6",
        "St. Petersburg (Federal City)": "#f79646",
    }

    for name, sub in d.groupby("federal_subject"):
        last_row = sub.iloc[-1]
        sub_ext = pd.concat(
            [
                sub,
                pd.DataFrame(
                    {
                        "federal_subject": [name],
                        "announcement_date": [PLOT_END],
                        "bonus_amount_rub": [last_row["bonus_amount_rub"]],
                    }
                ),
            ],
            ignore_index=True,
        )
        ax.plot(
            sub_ext["announcement_date"],
            sub_ext["bonus_amount_rub"] / 1e6,
            drawstyle="steps-post",
            marker="o", markersize=4, linewidth=1.7,
            color=palette.get(name, "#444"),
            label=name.replace(" (Federal City)", "").replace("Republic of ", ""),
        )

    ax.axhline(FEDERAL_FLOOR, linestyle="--", linewidth=1.0, color="#555", alpha=0.7, zorder=1)
    ax.text(
        PLOT_END, FEDERAL_FLOOR + 0.05, "  federal floor (0.4M rubles)",
        fontsize=8, color="#555", va="bottom", ha="right",
    )

    ax.axvspan(
        pd.Timestamp("2025-10-01"), pd.Timestamp("2025-11-30"),
        alpha=0.10, color="#c0504d", zorder=0,
    )

    # Single grouped callout for the three Oct 1 2025 cuts (which all happen at
    # the same x and would otherwise overlap visually). Leader line points to
    # the band; the callout box sits below the band in white space.
    callout_text = (
        "Oct 1, 2025 regional cuts:\n"
        "  Samara:    3.6M → 0.4M  (−89%)\n"
        "  Mari El:   3.0M → 0.8M  (−73%)\n"
        "  Chuvashia: 2.5M → 0.8M  (−68%)"
    )
    ax.annotate(
        callout_text,
        xy=(pd.Timestamp("2025-10-15"), 0.6),
        xytext=(pd.Timestamp("2024-09-01"), 0.0),
        fontsize=8.5, color="#222",
        family="monospace",
        bbox={"boxstyle": "round,pad=0.4", "fc": "white", "ec": "#7a2e2c", "lw": 0.7},
        arrowprops={"arrowstyle": "->", "color": "#7a2e2c", "lw": 0.7, "alpha": 0.7},
    )

    ax.set_xlim(PLOT_START, PLOT_END + pd.Timedelta(days=15))
    ax.set_ylim(bottom=0)
    ax.set_ylabel("Regional enlistment bonus, million rubles", fontsize=10)
    ax.set_xlabel(
        "Announcement date  (bonus holds at announced value until the next announcement; "
        "current value carried flat to right edge)",
        fontsize=9,
    )
    ax.set_title(
        "Surge, retrenchment, re-escalation: six federal subjects across the 2024–26 bonus cycle",
        fontsize=12, loc="center", pad=10,
    )
    ax.grid(True, alpha=0.25)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(fontsize=8.5, frameon=False, loc="upper left")
    ax.text(
        pd.Timestamp("2025-10-15"), ax.get_ylim()[1] * 0.95,
        "Oct 2025\nretrenchment",
        fontsize=8, color="#7a2e2c", ha="center",
    )

    fig.text(
        0.5, 0.02,
        "Sources: ISW Russian Force Generation and Technological Adaptations Updates (Apr 15 + May 7, 2025); "
        "ISW Russian Offensive Campaign Assessments (Jul 23 + Jul 30 + Oct 7 + Nov 25 + Nov 27, 2024; Oct 17 + Nov 25, 2025).",
        ha="center", fontsize=7.5, color="#555",
    )
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    out = FIG / "fig02_surge_retrenchment_arc.png"
    fig.savefig(out, dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {out}")


if __name__ == "__main__":
    headline_scatter()
    surge_retrenchment_arc()
