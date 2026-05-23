"""
16_bonus_yield_figure.py — federal-subject scatter of current bonus level
against cumulative casualty rate, with the raion-burden quartet highlighted.

Keeps the two time scales separate: x-axis is cumulative-since-Feb-2022 casualty
rate per 100K residents; y-axis is the April 2026 total bonus level (RUB).
No composite ratio is computed for the figure itself — the visual is a joint
distribution, and quadrants are labeled conceptually rather than numerically.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from adjustText import adjust_text

ROOT = Path(__file__).resolve().parent.parent
SHARE = ROOT / "share"
FIGS = ROOT / "figures"

mpl.rcParams.update({
    "font.family": "Times New Roman",
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.labelsize": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
})


def main() -> None:
    c = pd.read_csv(SHARE / "russia_regional_casualties_may_2026.csv")
    b = pd.read_csv(SHARE / "russia_regional_enlistment_bonus_april_2026.csv")
    df = c.merge(b[["iso_3166_2", "total_bonus_rub"]], on="iso_3166_2")
    df = df.dropna(subset=["casualties_per_100k", "total_bonus_rub"])

    # Raion-burden quartet (the federal subjects that lead the raion memo)
    HIGHLIGHT = {"Республика Бурятия", "Забайкальский край",
                 "Республика Тыва", "Республика Саха (Якутия)"}
    df["highlight"] = df["federal_subject_ru"].isin(HIGHLIGHT)

    fig, ax = plt.subplots(figsize=(10, 7))

    # Background dots — all federal subjects
    other = df[~df["highlight"]]
    ax.scatter(
        other["casualties_per_100k"], other["total_bonus_rub"] / 1e6,
        s=24, color="#7a8a99", alpha=0.55, edgecolor="white", linewidth=0.4,
        zorder=2,
    )

    # Highlighted raion-burden quartet (no legend — labels speak for themselves)
    hl = df[df["highlight"]]
    ax.scatter(
        hl["casualties_per_100k"], hl["total_bonus_rub"] / 1e6,
        s=120, color="#a8201a", edgecolor="white", linewidth=0.8, zorder=4,
    )

    # Median reference lines
    med_cas = df["casualties_per_100k"].median()
    med_bonus = df["total_bonus_rub"].median() / 1e6
    ax.axvline(med_cas, color="#cccccc", linestyle=":", linewidth=0.9, zorder=1)
    ax.axhline(med_bonus, color="#cccccc", linestyle=":", linewidth=0.9, zorder=1)

    # Label key federal subjects (mix of cheap-corner + expensive-corner + quartet)
    LABEL = {
        # raion-burden quartet (always labeled)
        "Республика Бурятия": "Buryatia",
        "Забайкальский край": "Zabaykalsky Krai",
        "Республика Тыва": "Tuva",
        "Республика Саха (Якутия)": "Sakha (Yakutia)",
        # cheap quadrant peers
        "Чукотский автономный округ": "Chukotka AO",
        "Республика Алтай": "Altai Republic",
        "Республика Башкортостан": "Bashkortostan",
        "Удмуртская Республика": "Udmurtia",
        "Кировская область": "Kirov Oblast",
        # expensive corner
        "Республика Дагестан": "Dagestan",
        "Кабардино-Балкарская Республика": "Kabardino-Balkaria",
        "Республика Адыгея": "Adygea",
        "Чеченская Республика": "Chechnya",
        "Республика Ингушетия": "Ingushetia",
        # outliers
        "Москва": "Moscow",
        "Санкт-Петербург": "St. Petersburg",
        "Ненецкий автономный округ": "Nenets AO",
        "Магаданская область": "Magadan",
        "Ямало-Ненецкий автономный округ": "Yamalo-Nenets AO",
    }

    texts = []
    for _, row in df.iterrows():
        en = LABEL.get(row["federal_subject_ru"])
        if not en:
            continue
        is_hl = row["highlight"]
        txt = ax.text(
            row["casualties_per_100k"], row["total_bonus_rub"] / 1e6, en,
            fontsize=9 if is_hl else 8,
            fontweight="bold" if is_hl else "normal",
            color="#a8201a" if is_hl else "#333",
            zorder=5,
        )
        texts.append(txt)

    adjust_text(
        texts, ax=ax,
        expand=(1.25, 1.4),
        force_text=(0.4, 0.55),
        force_static=(0.25, 0.35),
        force_pull=(0.005, 0.005),
        arrowprops=dict(arrowstyle="-", color="#888", lw=0.5),
        iter_lim=200,
        min_arrow_len=4,
    )

    ax.set_xlabel("Cumulative confirmed deaths per 100,000 residents "
                  "(Mediazona, May 2026)")
    ax.set_ylabel("Total enlistment bonus, million RUB (April 2026)")
    ax.set_title("Federal-subject joint distribution: current bonus level "
                 "vs cumulative casualty rate",
                 loc="center", fontsize=12, pad=10)
    ax.grid(axis="both", linestyle=":", color="#eeeeee", linewidth=0.6, zorder=0)
    ax.set_xlim(left=0)

    # Caption-friendly note
    ax.text(
        0.5, -0.16,
        f"Dotted lines mark federation medians: {med_cas:.0f} deaths/100K "
        f"and {med_bonus:.2f}M RUB total bonus. "
        f"Upper-left = high bonus / low casualty rate; "
        f"lower-right = low bonus / high casualty rate.",
        transform=ax.transAxes, fontsize=8, color="#666", ha="center",
    )

    plt.tight_layout()
    out = FIGS / "fig_raion_03_bonus_vs_casualties.png"
    plt.savefig(out, dpi=200, bbox_inches="tight")
    plt.close()
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
