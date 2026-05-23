"""
06_casualty_panel.py — join Mediazona casualty totals to the existing panel,
compute deaths per 100K population, and produce supporting figures.

Inputs:
  data/raw/mediazona_casualties.csv           Russian-name → casualty total
  data/raw/regional_fiscal_denominators_v1.csv  has population per federal subject
  data/processed/panel_geo.gpkg               GADM geometry + bonus panel
  data/processed/panel_cross_section.csv      bonus_in_wage_years + denominators

Outputs:
  data/raw/geo/casualty_crosswalk.csv         Russian-name → panel federal_subject
  data/processed/panel_casualties.csv          merged panel with casualty rates
  figures/fig06_casualty_rate_choropleth.png   per-region casualty rate map
  figures/fig07_bonus_vs_casualty_scatter.png  supply-side (bonus) vs demand-side (casualties)
"""
from __future__ import annotations
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from adjustText import adjust_text
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
GEO = RAW / "geo"
PROC = ROOT / "data" / "processed"
FIG = ROOT / "figures"
FIG.mkdir(parents=True, exist_ok=True)

# Mediazona Russian name → panel federal_subject (English).
# Crimea and Sevastopol are present in Mediazona but excluded from the GADM
# map and analytical frame, so they map to panel rows but won't appear in
# the spatial figure (consistent with the other figures in this memo).
RU_TO_EN = {
    "Алтайский край": "Altai Krai",
    "Амурская область": "Amur Oblast",
    "Архангельская область": "Arkhangelsk Oblast",
    "Астраханская область": "Astrakhan Oblast",
    "Белгородская область": "Belgorod Oblast",
    "Брянская область": "Bryansk Oblast",
    "Владимирская область": "Vladimir Oblast",
    "Волгоградская область": "Volgograd Oblast",
    "Вологодская область": "Vologda Oblast",
    "Воронежская область": "Voronezh Oblast",
    "Еврейская автономная область": "Jewish Autonomous Oblast",
    "Забайкальский край": "Zabaykalsky Krai",
    "Ивановская область": "Ivanovo Oblast",
    "Иркутская область": "Irkutsk Oblast",
    "Кабардино-Балкарская Республика": "Kabardino-Balkaria",
    "Калининградская область": "Kaliningrad Oblast",
    "Калужская область": "Kaluga Oblast",
    "Камчатский край": "Kamchatka Krai",
    "Кемеровская область": "Kemerovo Oblast",
    "Кировская область": "Kirov Oblast",
    "Костромская область": "Kostroma Oblast",
    "Краснодарский край": "Krasnodar Krai",
    "Красноярский край": "Krasnoyarsk Krai",
    "Курганская область": "Kurgan Oblast",
    "Курская область": "Kursk Oblast",
    "Ленинградская область": "Leningrad Oblast",
    "Липецкая область": "Lipetsk Oblast",
    "Магаданская область": "Magadan Oblast",
    "Москва": "Moscow (Federal City)",
    "Московская область": "Moscow Oblast",
    "Мурманская область": "Murmansk Oblast",
    "Ненецкий автономный округ": "Nenets Autonomous Okrug",
    "Нижегородская область": "Nizhny Novgorod Oblast",
    "Новгородская область": "Novgorod Oblast",
    "Новосибирская область": "Novosibirsk Oblast",
    "Омская область": "Omsk Oblast",
    "Оренбургская область": "Orenburg Oblast",
    "Орловская область": "Oryol Oblast",
    "Пензенская область": "Penza Oblast",
    "Пермский край": "Perm Krai",
    "Приморский край": "Primorsky Krai",
    "Псковская область": "Pskov Oblast",
    "Республика Адыгея": "Republic of Adygea",
    "Республика Алтай": "Altai Republic",
    "Республика Башкортостан": "Republic of Bashkortostan",
    "Республика Бурятия": "Republic of Buryatia",
    "Республика Дагестан": "Republic of Dagestan",
    "Республика Ингушетия": "Republic of Ingushetia",
    "Республика Калмыкия": "Republic of Kalmykia",
    "Республика Карачаево-Черкесия": "Karachay-Cherkessia",
    "Республика Карелия": "Republic of Karelia",
    "Республика Коми": "Komi Republic",
    "Республика Крым": "Republic of Crimea",
    "Республика Марий Эл": "Republic of Mari El",
    "Республика Мордовия": "Republic of Mordovia",
    "Республика Саха (Якутия)": "Republic of Sakha (Yakutia)",
    "Республика Северная Осетия-Алания": "Republic of North Ossetia-Alania",
    "Республика Татарстан": "Republic of Tatarstan",
    "Республика Тыва": "Tuva Republic",
    "Республика Хакасия": "Republic of Khakassia",
    "Ростовская область": "Rostov Oblast",
    "Рязанская область": "Ryazan Oblast",
    "Самарская область": "Samara Oblast",
    "Санкт-Петербург": "St. Petersburg (Federal City)",
    "Саратовская область": "Saratov Oblast",
    "Сахалинская область": "Sakhalin Oblast",
    "Свердловская область": "Sverdlovsk Oblast",
    "Севастополь": "Sevastopol (Federal City)",
    "Смоленская область": "Smolensk Oblast",
    "Ставропольский край": "Stavropol Krai",
    "Тамбовская область": "Tambov Oblast",
    "Тверская область": "Tver Oblast",
    "Томская область": "Tomsk Oblast",
    "Тульская область": "Tula Oblast",
    "Тюменская область": "Tyumen Oblast",
    "Удмуртская Республика": "Udmurt Republic",
    "Ульяновская область": "Ulyanovsk Oblast",
    "Хабаровский край": "Khabarovsk Krai",
    "Ханты-Мансийский автономный округ - Югра": "Khanty-Mansi Autonomous Okrug",
    "Челябинская область": "Chelyabinsk Oblast",
    "Чеченская Республика": "Chechen Republic",
    "Чувашская Республика": "Chuvash Republic",
    "Чукотский автономный округ": "Chukotka Autonomous Okrug",
    "Ямало-Ненецкий автономный округ": "Yamalo-Nenets Autonomous Okrug",
    "Ярославская область": "Yaroslavl Oblast",
}

# Rosstat 2025 estimates by federal subject, per the Wikipedia
# "List of federal subjects of Russia by population" article. Covers all
# 83 federal subjects in the GADM frame (excludes Crimea, Sevastopol,
# and the four 2022-claimed territories).
POPULATION_2025 = {
    "Moscow (Federal City)": 13_258_262,
    "Moscow Oblast": 8_766_594,
    "Krasnodar Krai": 5_841_846,
    "St. Petersburg (Federal City)": 5_645_943,
    "Sverdlovsk Oblast": 4_218_204,
    "Rostov Oblast": 4_135_018,
    "Republic of Bashkortostan": 4_046_094,
    "Republic of Tatarstan": 4_016_571,
    "Chelyabinsk Oblast": 3_383_188,
    "Republic of Dagestan": 3_258_993,
    "Samara Oblast": 3_108_944,
    "Nizhny Novgorod Oblast": 3_037_816,
    "Stavropol Krai": 2_883_494,
    "Krasnoyarsk Krai": 2_837_374,
    "Novosibirsk Oblast": 2_784_587,
    "Kemerovo Oblast": 2_526_384,
    "Perm Krai": 2_482_080,
    "Volgograd Oblast": 2_435_355,
    "Saratov Oblast": 2_368_387,
    "Irkutsk Oblast": 2_316_571,
    "Voronezh Oblast": 2_259_610,
    "Altai Krai": 2_098_979,
    "Leningrad Oblast": 2_057_708,
    "Orenburg Oblast": 1_815_655,
    "Omsk Oblast": 1_805_443,
    "Primorsky Krai": 1_798_047,
    "Khanty-Mansi Autonomous Okrug": 1_779_510,
    "Tyumen Oblast": 1_625_129,
    "Chechen Republic": 1_575_819,
    "Belgorod Oblast": 1_481_098,
    "Tula Oblast": 1_455_911,
    "Udmurt Republic": 1_427_018,
    "Vladimir Oblast": 1_295_930,
    "Khabarovsk Krai": 1_273_093,
    "Penza Oblast": 1_225_984,
    "Tver Oblast": 1_189_685,
    "Yaroslavl Oblast": 1_179_301,
    "Ulyanovsk Oblast": 1_164_837,
    "Chuvash Republic": 1_159_757,
    "Bryansk Oblast": 1_132_475,
    "Kirov Oblast": 1_120_178,
    "Vologda Oblast": 1_114_639,
    "Lipetsk Oblast": 1_107_812,
    "Ryazan Oblast": 1_073_981,
    "Kaluga Oblast": 1_064_747,
    "Kursk Oblast": 1_050_134,
    "Tomsk Oblast": 1_039_458,
    "Kaliningrad Oblast": 1_033_128,
    "Republic of Sakha (Yakutia)": 1_007_058,
    "Zabaykalsky Krai": 982_525,
    "Republic of Buryatia": 970_679,
    "Arkhangelsk Oblast": 947_192,
    "Tambov Oblast": 946_010,
    "Astrakhan Oblast": 945_991,
    "Kabardino-Balkaria": 908_090,
    "Ivanovo Oblast": 897_869,
    "Smolensk Oblast": 857_847,
    "Republic of Mordovia": 758_390,
    "Amur Oblast": 750_870,
    "Kurgan Oblast": 744_197,
    "Komi Republic": 714_391,
    "Oryol Oblast": 685_693,
    "Republic of North Ossetia-Alania": 678_454,
    "Republic of Mari El": 665_983,
    "Murmansk Oblast": 650_920,
    "Pskov Oblast": 574_199,
    "Novgorod Oblast": 566_745,
    "Kostroma Oblast": 560_758,
    "Republic of Ingushetia": 534_219,
    "Republic of Khakassia": 525_451,
    "Yamalo-Nenets Autonomous Okrug": 521_655,
    "Republic of Karelia": 518_644,
    "Republic of Adygea": 501_038,
    "Karachay-Cherkessia": 468_531,
    "Sakhalin Oblast": 456_792,
    "Tuva Republic": 338_341,
    "Kamchatka Krai": 287_949,
    "Republic of Kalmykia": 267_376,
    "Altai Republic": 210_099,
    "Jewish Autonomous Oblast": 144_389,
    "Magadan Oblast": 134_202,
    "Chukotka Autonomous Okrug": 47_902,
    "Nenets Autonomous Okrug": 41_829,
}


def main() -> None:
    cas = pd.read_csv(RAW / "mediazona_casualties.csv")
    cas["federal_subject"] = cas["federal_subject_ru"].map(RU_TO_EN)

    unmapped = cas[cas["federal_subject"].isna()]
    if len(unmapped):
        print("WARNING: unmapped Russian names:")
        for _, r in unmapped.iterrows():
            print(f"  {r['federal_subject_ru']}: {r['casualties_total']}")
        raise SystemExit("Fix RU_TO_EN crosswalk and rerun.")

    cas[["federal_subject_ru", "federal_subject"]].to_csv(
        GEO / "casualty_crosswalk.csv", index=False
    )

    panel_geo = gpd.read_file(PROC / "panel_geo.gpkg")
    panel_cs = pd.read_csv(PROC / "panel_cross_section.csv")

    cas["population"] = cas["federal_subject"].map(POPULATION_2025)
    missing_pop = cas[cas["population"].isna()]["federal_subject"].tolist()
    # Crimea + Sevastopol are scraped but have no population in our table
    # (they are excluded from the GADM frame anyway), so it's fine to leave NaN.
    expected_missing = {"Republic of Crimea", "Sevastopol (Federal City)"}
    unexpected = set(missing_pop) - expected_missing
    if unexpected:
        raise SystemExit(f"Unexpected missing population: {unexpected}")
    merged = cas.copy()

    merged["casualties_per_100k"] = (
        merged["casualties_total"] / merged["population"] * 100_000
    )

    # Bring bonus + lisa label from panel
    merged = merged.merge(
        panel_cs[["federal_subject", "total_bonus_rub", "bonus_in_wage_years"]],
        on="federal_subject",
        how="left",
    )

    # LISA labels are computed in 04_spatial.py but not persisted in panel_geo.gpkg;
    # hard-coded here from spatial_stats.txt for the scatter color coding.
    lisa_hh = {
        "Kabardino-Balkaria", "Republic of Kalmykia", "Karachay-Cherkessia",
        "Krasnodar Krai", "Rostov Oblast", "Stavropol Krai", "Volgograd Oblast",
    }
    lisa_ll = {"Arkhangelsk Oblast", "Murmansk Oblast", "Nenets Autonomous Okrug",
               "Perm Krai", "Sakhalin Oblast"}
    def lisa_for(fs: str) -> str:
        if fs in lisa_hh: return "HH (high cluster)"
        if fs in lisa_ll: return "LL (low cluster)"
        return "NS"
    merged["lisa_label"] = merged["federal_subject"].map(lisa_for)

    merged = merged.sort_values("casualties_per_100k", ascending=False)
    merged.to_csv(PROC / "panel_casualties.csv", index=False)

    # Print top + bottom for sanity check
    print("\nTop 15 by deaths per 100K:")
    print(merged.head(15)[["federal_subject", "casualties_total", "population", "casualties_per_100k", "bonus_in_wage_years"]].to_string(index=False))
    print("\nBottom 10:")
    print(merged.dropna(subset=["casualties_per_100k"]).tail(10)[["federal_subject", "casualties_total", "population", "casualties_per_100k", "bonus_in_wage_years"]].to_string(index=False))

    # --- fig06: choropleth of deaths per 100K ---
    figure_choropleth(panel_geo, merged)
    # --- fig07: scatter bonus vs casualty ---
    figure_scatter(merged)


def figure_choropleth(panel_geo: gpd.GeoDataFrame, casualties: pd.DataFrame) -> None:
    gdf = panel_geo.merge(
        casualties[["federal_subject", "casualties_per_100k", "casualties_total"]],
        on="federal_subject",
        how="left",
    )

    fig, ax = plt.subplots(figsize=(13, 7.5), dpi=160)
    gdf.plot(
        column="casualties_per_100k",
        cmap="Reds",
        scheme="user_defined",
        classification_kwds={"bins": [50, 100, 150, 200, 250, 300, 400]},
        legend=True,
        legend_kwds={
            "title": "Confirmed deaths per\n100,000 residents",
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
    leg = ax.get_legend()
    if leg is not None:
        leg._legend_box.align = "left"
        leg.get_title().set_horizontalalignment("left")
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
    out = FIG / "fig06_casualty_rate_choropleth.png"
    plt.savefig(out, bbox_inches="tight", dpi=200)
    plt.close()
    print(f"wrote {out}")


def figure_scatter(d: pd.DataFrame) -> None:
    sub = d.dropna(subset=["casualties_per_100k", "bonus_in_wage_years"]).copy()
    # exclude annexed territories
    sub = sub[~sub["federal_subject"].isin([
        "Republic of Crimea", "Sevastopol (Federal City)",
    ])]
    # color by LISA label if available
    color_map = {
        "HH (high cluster)": "#b2182b",
        "LL (low cluster)": "#2166ac",
        "LH (high outlier)": "#f4a582",
        "HL (low outlier)": "#92c5de",
    }
    sub["color"] = sub.get("lisa_label", pd.Series("NS", index=sub.index)).fillna("NS").map(
        lambda x: color_map.get(x, "#888")
    )

    fig, ax = plt.subplots(figsize=(11, 7.5))
    ax.scatter(
        sub["casualties_per_100k"], sub["bonus_in_wage_years"],
        s=46, c=sub["color"], alpha=0.75, edgecolor="white", linewidth=0.6, zorder=3,
    )

    # Annotate only the federal subjects the prose calls out by name. Adding
    # more labels just clutters a tightly-packed plot without adding signal.
    annotate = {
        # LISA southern high-burden cluster (the upper-left story)
        "Republic of Dagestan", "Kabardino-Balkaria", "Karachay-Cherkessia",
        "Krasnodar Krai", "Stavropol Krai", "Volgograd Oblast",
        # Siberian / Far Eastern high-casualty regions (the lower-right story)
        "Tuva Republic", "Republic of Buryatia", "Zabaykalsky Krai",
        "Altai Republic", "Chukotka Autonomous Okrug",
        # Low-low corner: Moscow, St. Petersburg, Chechen Republic
        "Moscow (Federal City)", "St. Petersburg (Federal City)", "Chechen Republic",
        # Arctic LISA LL outlier
        "Murmansk Oblast",
    }
    texts = []
    for _, row in sub.iterrows():
        if row["federal_subject"] in annotate:
            label = (
                row["federal_subject"]
                .replace(" (Federal City)", "")
                .replace("Republic of ", "")
                .replace(" Autonomous Okrug", " AO")
            )
            t = ax.text(
                row["casualties_per_100k"], row["bonus_in_wage_years"], label,
                fontsize=8, color="#222", zorder=4,
            )
            texts.append(t)

    ax.set_xlabel(
        "Demand-side: confirmed deaths per 100K residents (Mediazona, May 2026)",
        fontsize=10,
    )
    ax.set_ylabel(
        "Supply-side: total bonus in years of regional median wage (April 2026)",
        fontsize=10,
    )
    ax.set_title(
        "Demand vs supply: where high recruitment pressure meets high bonus payment",
        fontsize=12, loc="center", pad=10,
    )
    ax.grid(True, alpha=0.25)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    legend_elements = [
        Patch(facecolor="#b2182b", edgecolor="white", label="LISA southern high-burden cluster"),
        Patch(facecolor="#2166ac", edgecolor="white", label="LISA Arctic Northwest low-burden cluster"),
        Patch(facecolor="#888", edgecolor="white", label="all other federal subjects"),
    ]
    ax.legend(handles=legend_elements, loc="upper right", fontsize=8.5, frameon=False)

    # Resolve label overlaps after the legend is drawn.
    # adjustText 1.3+ API: force_text/force_static/force_pull, expand,
    # iter_lim, min_arrow_len, arrowprops.
    adjust_text(
        texts, ax=ax,
        force_text=(1.5, 2.0),
        force_static=(0.8, 1.0),
        force_pull=(0.003, 0.003),
        expand=(1.4, 1.6),
        iter_lim=500,
        min_arrow_len=8,
        arrowprops={"arrowstyle": "-", "color": "#888", "lw": 0.5, "alpha": 0.6},
    )

    fig.text(
        0.5, 0.02,
        "Sources: Mediazona × BBC Russian Service confirmed-death tracker (200.zona.media, accessed May 2026); "
        "gogov.ru via Wayback Apr 23 2026; Rosstat regional median wages and population.",
        ha="center", fontsize=7.5, color="#555",
    )
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    out = FIG / "fig07_bonus_vs_casualty_scatter.png"
    plt.savefig(out, dpi=200, bbox_inches="tight")
    plt.close()
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
