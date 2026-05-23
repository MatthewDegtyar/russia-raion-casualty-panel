"""
23_labeled_fs_choropleth.py — re-render the federal-subject choropleth with text
labels on the 14 federal subjects that appear in the raion-level figures.

Output: figures/fig_raion_00_fs_choropleth_labeled.png
"""
from __future__ import annotations
from pathlib import Path

import geopandas as gpd
import matplotlib as mpl
import matplotlib.pyplot as plt
import pandas as pd

mpl.rcParams.update({
    "font.family": "Times New Roman",
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.labelsize": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
})

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
OUT = ROOT / "figures" / "fig_raion_00_fs_choropleth_labeled.png"

# Federal subjects that appear in the top-20 raion figure (image 2) or
# the four-FS small-multiple (image 3).
CALLOUTS = {
    "Voronezh Oblast": "Voronezh",
    "Kirov Oblast": "Kirov",
    "Orenburg Oblast": "Orenburg",
    "Chelyabinsk Oblast": "Chelyabinsk",
    "Perm Krai": "Perm",
    "Kemerovo Oblast": "Kemerovo",
    "Altai Krai": "Altai Krai",
    "Republic of Khakassia": "Khakassia",
    "Republic of Buryatia": "Buryatia",
    "Tuva Republic": "Tuva",
    "Zabaykalsky Krai": "Zabaykalsky",
    "Republic of Sakha (Yakutia)": "Sakha",
    "Sakhalin Oblast": "Sakhalin",
    "Chukotka Autonomous Okrug": "Chukotka",
}


def main() -> None:
    panel_geo = gpd.read_file(PROC / "panel_geo.gpkg")
    casualties = pd.read_csv(PROC / "panel_casualties.csv")

    gdf = panel_geo.merge(
        casualties[["federal_subject", "casualties_per_100k", "casualties_total"]],
        on="federal_subject", how="left",
    )

    fig, ax = plt.subplots(figsize=(13, 7.5), dpi=160)
    gdf.plot(
        column="casualties_per_100k", cmap="Reds",
        scheme="user_defined",
        classification_kwds={"bins": [50, 100, 150, 200, 250, 300, 400]},
        legend=True,
        legend_kwds={
            "title": "Confirmed deaths per\n100,000 residents",
            "loc": "lower left", "fontsize": 8.5, "title_fontsize": 9, "frameon": False,
        },
        edgecolor="white", linewidth=0.3, ax=ax,
        missing_kwds={"color": "lightgrey", "edgecolor": "white", "linewidth": 0.3, "label": "no data"},
    )
    leg = ax.get_legend()
    if leg is not None:
        leg._legend_box.align = "left"
        leg.get_title().set_horizontalalignment("left")

    sub = gdf[gdf["federal_subject"].isin(CALLOUTS)].copy()
    sub["label"] = sub["federal_subject"].map(CALLOUTS)
    sub["anchor"] = sub.geometry.representative_point()

    missing = set(CALLOUTS) - set(sub["federal_subject"])
    if missing:
        print(f"WARNING: not in panel_geo: {missing}")
    print(f"labeling {len(sub)} federal subjects: {sorted(sub['federal_subject'].tolist())}")

    # Manual offsets in 100km units (Albers Equal Area, meters).
    # All labels placed outside their polygons; leader line connects label → polygon.
    UNIT = 100_000
    MANUAL_OFFSET_100KM = {
        # European Russia: push west, off the map edge over Europe
        "Voronezh Oblast":             (-8,   0),
        "Kirov Oblast":                (-7,   1),
        # Urals: Perm north, Chelyabinsk east, Orenburg south
        "Perm Krai":                   ( 7,   2),
        "Chelyabinsk Oblast":          ( 7,  -1),
        "Orenburg Oblast":             ( 0,  -8),
        # Southern Siberia: push south over Kazakhstan / Mongolia / China
        "Altai Krai":                  (-4,  -6),
        "Kemerovo Oblast":             ( 0,  -7),
        "Republic of Khakassia":       ( 2,  -5),
        "Tuva Republic":               ( 1,  -5),
        "Republic of Buryatia":        ( 1,  -7),
        "Zabaykalsky Krai":            ( 3,  -7),
        # Far East
        "Republic of Sakha (Yakutia)": ( 0,  18),   # north into Arctic Ocean
        "Sakhalin Oblast":             ( 8,  -4),   # east-south into Pacific
        "Chukotka Autonomous Okrug":   ( 8,  -5),   # east-south into Bering Sea
    }
    MANUAL_OFFSET = {k: (v[0] * UNIT, v[1] * UNIT) for k, v in MANUAL_OFFSET_100KM.items()}

    texts = []
    for _, row in sub.iterrows():
        ax_x, ax_y = row["anchor"].x, row["anchor"].y
        ox, oy = MANUAL_OFFSET.get(row["federal_subject"], (0, 0))
        lx, ly = ax_x + ox, ax_y + oy
        ax.plot(ax_x, ax_y, marker="o", markersize=2.5, color="#111", zorder=5)
        ax.plot([ax_x, lx], [ax_y, ly], color="#333", lw=0.5, zorder=5)
        t = ax.text(
            lx, ly, row["label"],
            fontsize=8, color="#111", weight="semibold",
            ha="center", va="center", zorder=6,
            bbox=dict(boxstyle="round,pad=0.22", fc="white", ec="#333", lw=0.5, alpha=0.95),
        )
        texts.append(t)

    ax.set_title(
        "Confirmed Russian military deaths per 100,000 residents, May 2026\n"
        "Mediazona / BBC Russian Service cumulative count since February 2022",
        fontsize=11, loc="center", pad=12,
    )
    ax.set_axis_off()
    ax.text(
        0.99, -0.02,
        "Source: 200.zona.media (Mediazona × BBC Russian Service confirmed-death tracker). "
        "Population: Rosstat 2024.  Boundaries: GADM 4.1 (excludes Crimea, Sevastopol, "
        "and territories annexed 2022).",
        transform=ax.transAxes, ha="right", va="top", fontsize=7, color="#555",
    )
    plt.tight_layout()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(OUT, bbox_inches="tight", dpi=200)
    plt.close()
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
