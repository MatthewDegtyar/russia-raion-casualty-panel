"""
04_spatial.py — spatial-analysis layer for the ISW enlistment-bonus memo.

Inputs:
  - data/processed/panel_cross_section.csv     (89 federal subjects, bonus / wage / revenue ratios)
  - data/raw/geo/gadm41_RUS_1.json             (GADM 4.1 Russia ADM1, 83 federal subjects;
                                                excludes Crimea / Sevastopol / 2022-annexed
                                                territories, consistent with the international view)

Outputs:
  - data/raw/geo/region_crosswalk.csv          (panel federal_subject  <->  GADM NAME_1)
  - data/processed/panel_geo.gpkg              (panel joined to geometry, 83 rows)
  - figures/fig03_choropleth_bonus_wage_years.png
  - figures/fig04_retrenchment_cluster.png
  - data/processed/spatial_stats.txt           (Moran's I result, LISA labels)

Methodology:
  bonus_in_wage_years is computed in 02_analyze.py.
  Spatial weights: Queen contiguity over the 83 GADM polygons.
  Global Moran's I on bonus_in_wage_years tests whether the regressive
  pattern is geographically clustered or random.
  Local Moran (LISA) at p<0.05 identifies high-high (cluster of high
  ratios) and low-low (cluster of low ratios) federal subjects.

  Oct 2025 retrenchment indicator is a hand-coded binary based on
  ISW reporting: Mari El, Chuvashia, Samara, St. Petersburg, Sakha,
  Yamalo-Nenets, Bashkortostan, Nizhny Novgorod cut their regional
  bonus components between Oct 1 and Nov 30 2025.
"""
from __future__ import annotations
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from libpysal.weights import Queen
from esda.moran import Moran, Moran_Local
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
FIG = ROOT / "figures"
GEO = RAW / "geo"

# Panel federal_subject  ->  GADM NAME_1.
# 83 entries. Six panel rows are intentionally unmapped (Crimea, Sevastopol,
# DPR, LPR, Kherson, Zaporizhzhia) — they have no internationally-recognized
# GADM polygon and are excluded from the map by design.
CROSSWALK = {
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

# ISW-reported Oct-Nov 2025 retrenchment cohort.
# Direction is documented for all eight; explicit ruble cuts only for the
# first five. Sources: ISW Force Generation Updates Oct-Nov 2025 and ROCA
# assessments citing the Ukraine Center for Countering Disinformation Telegram.
RETRENCHMENT_2025 = {
    "Republic of Mari El",
    "Chuvash Republic",
    "Samara Oblast",
    "St. Petersburg (Federal City)",
    "Republic of Sakha (Yakutia)",
    "Yamalo-Nenets Autonomous Okrug",
    "Republic of Bashkortostan",
    "Nizhny Novgorod Oblast",
}


def write_crosswalk() -> pd.DataFrame:
    cw = pd.DataFrame(
        sorted(CROSSWALK.items()),
        columns=["federal_subject", "gadm_name_1"],
    )
    cw.to_csv(GEO / "region_crosswalk.csv", index=False)
    return cw


def load_geo_panel() -> gpd.GeoDataFrame:
    gdf = gpd.read_file(GEO / "gadm41_RUS_1.json")[["NAME_1", "geometry"]]
    panel = pd.read_csv(PROC / "panel_cross_section.csv")
    panel["gadm_name_1"] = panel["federal_subject"].map(CROSSWALK)

    unmapped = panel[panel["gadm_name_1"].isna()]["federal_subject"].tolist()
    print(f"unmapped panel rows (intentional, no GADM polygon): {len(unmapped)}")
    for u in unmapped:
        print(f"  - {u}")

    mapped = panel.dropna(subset=["gadm_name_1"]).copy()
    merged = gdf.merge(
        mapped,
        left_on="NAME_1",
        right_on="gadm_name_1",
        how="left",
        validate="one_to_one",
    )

    missing_in_panel = merged[merged["federal_subject"].isna()]["NAME_1"].tolist()
    if missing_in_panel:
        raise AssertionError(
            f"GADM polygons with no panel row (should be empty): {missing_in_panel}"
        )

    # Custom Albers Equal Area Conic tuned for Russia (lon_0=100, parallels 50N/70N).
    # ESRI:102013 (Europe Albers) collapses the eastern two-thirds of the country.
    russia_albers = (
        "+proj=aea +lat_1=50 +lat_2=70 +lat_0=56 +lon_0=100 "
        "+x_0=0 +y_0=0 +ellps=WGS84 +datum=WGS84 +units=m +no_defs"
    )
    merged = merged.to_crs(russia_albers)
    merged["retrenchment_2025"] = merged["federal_subject"].isin(RETRENCHMENT_2025).astype(int)
    # Structural retrenchment capacity. The federal floor is federally mandated
    # and not the regional government's to cut; only the regional supplement can
    # be retrenched. headroom = total_bonus - federal_floor.
    merged["retrenchment_headroom_rub"] = (
        merged["total_bonus_rub"].fillna(0) - merged["federal_floor_rub"].fillna(0)
    ).clip(lower=0)
    merged["regional_share"] = (
        merged["retrenchment_headroom_rub"] / merged["total_bonus_rub"].replace(0, pd.NA)
    )
    merged.to_file(PROC / "panel_geo.gpkg", driver="GPKG")
    return merged


def compute_moran(gdf: gpd.GeoDataFrame) -> tuple[Moran, Moran_Local, Moran, Queen]:
    w = Queen.from_dataframe(gdf, use_index=False)
    w.transform = "r"

    y_ratio = gdf["bonus_in_wage_years"].fillna(gdf["bonus_in_wage_years"].median()).values
    moran_ratio = Moran(y_ratio, w, permutations=999)
    lisa_ratio = Moran_Local(y_ratio, w, permutations=999, seed=42)

    y_retrench = gdf["retrenchment_2025"].values.astype(float)
    moran_retrench = Moran(y_retrench, w, permutations=999)

    return moran_ratio, lisa_ratio, moran_retrench, w


def write_spatial_stats(
    moran_ratio: Moran,
    lisa_ratio: Moran_Local,
    moran_retrench: Moran,
    gdf: gpd.GeoDataFrame,
) -> None:
    lines = []
    lines.append("Spatial statistics — ISW enlistment-bonus memo")
    lines.append("=" * 60)
    lines.append("")
    lines.append("Global Moran's I — bonus_in_wage_years (continuous)")
    lines.append(f"  I      = {moran_ratio.I:.4f}")
    lines.append(f"  E[I]   = {moran_ratio.EI:.4f}")
    lines.append(f"  p-sim  = {moran_ratio.p_sim:.4f}  (999 permutations)")
    lines.append(f"  z-sim  = {moran_ratio.z_sim:.4f}")
    lines.append("")
    lines.append("Global Moran's I — Oct 2025 retrenchment indicator (binary)")
    lines.append(f"  I      = {moran_retrench.I:.4f}")
    lines.append(f"  E[I]   = {moran_retrench.EI:.4f}")
    lines.append(f"  p-sim  = {moran_retrench.p_sim:.4f}  (999 permutations)")
    lines.append(f"  z-sim  = {moran_retrench.z_sim:.4f}")
    lines.append("")

    sig = lisa_ratio.p_sim < 0.05
    q = lisa_ratio.q
    quad_map = {1: "HH (high cluster)", 2: "LH (high outlier)", 3: "LL (low cluster)", 4: "HL (low outlier)"}
    labels = ["NS"] * len(gdf)
    for i, (s, qi) in enumerate(zip(sig, q)):
        if s:
            labels[i] = quad_map.get(int(qi), "NS")
    gdf["lisa_label"] = labels

    lines.append("LISA — significant (p<0.05) clusters on bonus_in_wage_years")
    for _, row in gdf[gdf["lisa_label"] != "NS"].iterrows():
        lines.append(
            f"  {row['federal_subject']:<40s}  {row['lisa_label']:<20s}"
            f"  ratio={row['bonus_in_wage_years']:.2f}"
        )
    lines.append("")
    lines.append("Notes:")
    lines.append("  - Queen contiguity weights over 83 GADM ADM1 polygons.")
    lines.append("  - Crimea, Sevastopol, and the 4 territories annexed 2022")
    lines.append("    are excluded from the spatial frame (no GADM polygon).")
    lines.append("  - 999 random permutations; seed=42 on the LISA call.")

    (PROC / "spatial_stats.txt").write_text("\n".join(lines))
    print("\n".join(lines))


def figure_choropleth(gdf: gpd.GeoDataFrame) -> None:
    fig, ax = plt.subplots(figsize=(13, 7.5), dpi=160)
    gdf.plot(
        column="bonus_in_wage_years",
        cmap="YlOrRd",
        scheme="quantiles",
        k=6,
        legend=True,
        legend_kwds={
            "title": "Bonus in years of\nregional median wage",
            "loc": "lower left",
            "fontsize": 8,
            "title_fontsize": 9,
            "frameon": False,
        },
        edgecolor="white",
        linewidth=0.3,
        ax=ax,
        missing_kwds={"color": "lightgrey", "edgecolor": "white", "linewidth": 0.3, "label": "no data"},
    )
    # Align legend title and entries to the same left margin.
    leg = ax.get_legend()
    if leg is not None:
        leg._legend_box.align = "left"
        leg.get_title().set_horizontalalignment("left")
    ax.set_title(
        "Russia regional enlistment-bonus burden, April 2026\n"
        "Years of regional median wage required to fund the one-time bonus",
        fontsize=11,
        loc="center",
        pad=12,
    )
    ax.set_axis_off()
    plt.tight_layout()
    out = FIG / "fig03_choropleth_bonus_wage_years.png"
    plt.savefig(out, bbox_inches="tight", dpi=200)
    plt.close()
    print(f"wrote {out}")


def figure_retrenchment(gdf: gpd.GeoDataFrame, moran_retrench: Moran) -> None:
    fig, ax = plt.subplots(figsize=(13, 7.5), dpi=160)

    base = gdf.copy()
    base["retrench_color"] = np.where(base["retrenchment_2025"] == 1, "#b2182b", "#f0f0f0")
    base.plot(
        color=base["retrench_color"],
        edgecolor="white",
        linewidth=0.3,
        ax=ax,
    )

    pts = base[base["retrenchment_2025"] == 1].copy()
    pts["centroid"] = pts.geometry.centroid
    pts_xy = pts.set_geometry("centroid")
    pts_xy.plot(
        ax=ax,
        marker="o",
        color="black",
        markersize=14,
        zorder=5,
    )

    # Label the isolated retrenchment subjects; defer the European-Russia
    # cluster to a single grouped callout to avoid label collision.
    isolated = {"Republic of Sakha (Yakutia)", "Yamalo-Nenets Autonomous Okrug", "St. Petersburg (Federal City)"}
    cluster_members = []
    for _, row in pts_xy.iterrows():
        label = (
            row["federal_subject"]
            .replace("Republic of ", "")
            .replace(" (Federal City)", "")
            .replace(" Autonomous Okrug", " AO")
        )
        if row["federal_subject"] in isolated:
            ax.annotate(
                label,
                xy=(row["centroid"].x, row["centroid"].y),
                xytext=(8, 6),
                textcoords="offset points",
                fontsize=8.5,
                color="black",
                weight="bold",
            )
        else:
            cluster_members.append(label)

    # Single grouped callout for the European-Russia cluster.
    cluster_pts = pts_xy[~pts_xy["federal_subject"].isin(isolated)]
    if len(cluster_pts) > 0:
        cx = cluster_pts["centroid"].x.mean()
        cy = cluster_pts["centroid"].y.mean()
        callout = "European-Russia cluster:\n" + ", ".join(sorted(cluster_members))
        ax.annotate(
            callout,
            xy=(cx, cy),
            xytext=(-280, -60),
            textcoords="offset points",
            fontsize=8.5,
            color="black",
            weight="bold",
            arrowprops={"arrowstyle": "-", "color": "black", "lw": 0.6, "shrinkA": 4, "shrinkB": 4},
            bbox={"boxstyle": "round,pad=0.4", "fc": "white", "ec": "black", "lw": 0.5},
        )

    ax.set_title(
        "October–November 2025 enlistment-bonus retrenchment cohort — "
        "not statistically clustered at n=8\n"
        f"Global Moran's I on the binary indicator = {moran_retrench.I:.3f}, "
        f"p = {moran_retrench.p_sim:.3f} (999 permutations)",
        fontsize=11,
        loc="center",
        pad=12,
    )
    ax.set_axis_off()

    legend_elements = [
        Patch(facecolor="#b2182b", edgecolor="white", label="reduced or suspended bonus, Oct–Nov 2025"),
        Patch(facecolor="#f0f0f0", edgecolor="white", label="other federal subject"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor="black", markersize=7, label="regional capital (geometric)"),
    ]
    ax.legend(handles=legend_elements, loc="lower left", fontsize=8, frameon=False)
    ax.text(
        0.99,
        -0.02,
        "Source: ISW Force Generation Updates and ROCA assessments, Oct–Nov 2025 "
        "(citing Ukraine Center for Countering Disinformation Telegram for Mari El / Chuvashia / Samara). "
        "Boundaries: GADM 4.1.",
        transform=ax.transAxes,
        ha="right",
        va="top",
        fontsize=7,
        color="#555",
    )
    plt.tight_layout()
    out = FIG / "fig04_retrenchment_cluster.png"
    plt.savefig(out, bbox_inches="tight", dpi=200)
    plt.close()
    print(f"wrote {out}")


def figure_headroom(gdf: gpd.GeoDataFrame) -> None:
    """Choropleth of structural retrenchment capacity: total_bonus - federal_floor."""
    fig, ax = plt.subplots(figsize=(13, 7.5), dpi=160)
    plot_gdf = gdf.copy()
    plot_gdf["headroom_m_rub"] = plot_gdf["retrenchment_headroom_rub"] / 1e6

    plot_gdf.plot(
        column="headroom_m_rub",
        cmap="PuBu",
        scheme="user_defined",
        classification_kwds={"bins": [0.0001, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0]},
        legend=True,
        legend_kwds={
            "title": "Room to cut\n(million rubles)",
            "loc": "lower left",
            "fontsize": 8,
            "title_fontsize": 9,
            "frameon": False,
        },
        edgecolor="white",
        linewidth=0.3,
        ax=ax,
        missing_kwds={
            "color": "lightgrey", "edgecolor": "white", "linewidth": 0.3, "label": "no data",
        },
    )
    leg = ax.get_legend()
    if leg is not None:
        leg._legend_box.align = "left"
        leg.get_title().set_horizontalalignment("left")

    # Outline the retrenchment cohort federal subjects so readers can locate
    # them against the headroom map.
    cohort = plot_gdf[plot_gdf["retrenchment_2025"] == 1]
    cohort.boundary.plot(ax=ax, edgecolor="#b2182b", linewidth=1.2, zorder=4)

    ax.set_title(
        "Structural retrenchment capacity, April 2026\n"
        "Regional-supplement headroom above the federally-mandated 400,000-ruble floor",
        fontsize=11,
        loc="center",
        pad=12,
    )
    ax.set_axis_off()
    ax.text(
        0.99, -0.02,
        "Source: gogov.ru via Wayback (2026-04-23); federal floor = 400,000 rubles per signature.  "
        "Red outline: federal subjects that exercised headroom Oct–Nov 2025.  "
        "Boundaries: GADM 4.1 (excludes Crimea, Sevastopol, and territories annexed 2022).",
        transform=ax.transAxes,
        ha="right",
        va="top",
        fontsize=7,
        color="#555",
    )
    plt.tight_layout()
    out = FIG / "fig05_retrenchment_headroom.png"
    plt.savefig(out, bbox_inches="tight", dpi=200)
    plt.close()
    print(f"wrote {out}")


def write_headroom_stats(gdf: gpd.GeoDataFrame) -> None:
    """Summary stats supporting the capacity-framing prose."""
    d = gdf[["federal_subject", "retrenchment_headroom_rub", "regional_share", "lisa_label"]].copy()
    d["headroom_m"] = d["retrenchment_headroom_rub"] / 1e6

    lines = []
    lines.append("Retrenchment-capacity summary — Section 4 reference values")
    lines.append("=" * 60)
    lines.append("")
    total = d["retrenchment_headroom_rub"].sum() / 1e9
    lines.append(f"Total federation regional-supplement exposure: {total:.1f}B rubles per signature")
    lines.append("")

    lisa_hh = d[d["lisa_label"] == "HH (high cluster)"].sort_values("headroom_m", ascending=False)
    lisa_hh_total = lisa_hh["retrenchment_headroom_rub"].sum() / 1e9
    lines.append(f"LISA HH cluster — n={len(lisa_hh)}, cumulative headroom = {lisa_hh_total:.2f}B rubles:")
    for _, r in lisa_hh.iterrows():
        lines.append(f"  {r['federal_subject']:<40s}  {r['headroom_m']:>5.2f}M  share={r['regional_share']:.1%}")
    lines.append("")

    top10 = d.sort_values("headroom_m", ascending=False).head(10)
    lines.append("Top-10 by absolute headroom:")
    for _, r in top10.iterrows():
        marker = "*" if r["lisa_label"] == "HH (high cluster)" else " "
        lines.append(f"  {marker} {r['federal_subject']:<40s}  {r['headroom_m']:>5.2f}M  share={r['regional_share']:.1%}")
    lines.append("  (* = inside LISA HH southern cluster)")
    lines.append("")

    floor_only = d[d["retrenchment_headroom_rub"] == 0].sort_values("federal_subject")
    lines.append(f"Federal subjects at the federal floor only (zero retrenchment capacity), n={len(floor_only)}:")
    for _, r in floor_only.iterrows():
        lines.append(f"  {r['federal_subject']}")

    text = "\n".join(lines)
    (PROC / "headroom_stats.txt").write_text(text)
    print(text)


def main() -> None:
    write_crosswalk()
    gdf = load_geo_panel()
    moran_ratio, lisa_ratio, moran_retrench, _ = compute_moran(gdf)
    write_spatial_stats(moran_ratio, lisa_ratio, moran_retrench, gdf)
    figure_choropleth(gdf)
    figure_retrenchment(gdf, moran_retrench)
    figure_headroom(gdf)
    write_headroom_stats(gdf)


if __name__ == "__main__":
    main()
