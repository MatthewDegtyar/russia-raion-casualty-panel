"""
15_raion_figures.py — figures for the raion casualty-density memo.

fig_raion_01: ranked dot plot — top 20 raions by per-capita confirmed deaths
  vs their federal subject's overall rate. Shows the within-FS dispersion.

fig_raion_02: small-multiples choropleth — Buryatia, Zabaykalsky Krai,
  Tuva, Sakha. Each panel colors raion polygons by deaths per 100K, with
  the federal-subject overall rate annotated and the top raion labeled.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib as mpl
import numpy as np
import pandas as pd
from matplotlib.patches import Patch
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parent.parent
SHARE = ROOT / "share"
OSM = ROOT / "data" / "raw" / "osm_russia_regions"
FIGS = ROOT / "figures"
FIGS.mkdir(parents=True, exist_ok=True)

mpl.rcParams.update({
    "font.family": "Times New Roman",
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.labelsize": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
})


# Cyrillic → English transliteration for figure labels.
# Federal subjects use the established English names; raion stems use the
# standard linguistic transliteration (consonant + "-sky" suffix).
FS_EN = {
    "Республика Бурятия": "Republic of Buryatia",
    "Забайкальский край": "Zabaykalsky Krai",
    "Республика Тыва": "Tuva Republic",
    "Республика Саха (Якутия)": "Republic of Sakha (Yakutia)",
    "Свердловская область": "Sverdlovsk Oblast",
    "Челябинская область": "Chelyabinsk Oblast",
    "Пермский край": "Perm Krai",
    "Республика Хакасия": "Republic of Khakassia",
    "Томская область": "Tomsk Oblast",
    "Ямало-Ненецкий автономный округ": "Yamalo-Nenets AO",
    "Псковская область": "Pskov Oblast",
    "Брянская область": "Bryansk Oblast",
    "Удмуртская Республика": "Udmurtia",
    "Иркутская область": "Irkutsk Oblast",
    "Архангельская область": "Arkhangelsk Oblast",
    "Алтайский край": "Altai Krai",
    "Кемеровская область": "Kemerovo Oblast",
    "Красноярский край": "Krasnoyarsk Krai",
    "Приморский край": "Primorsky Krai",
    "Хабаровский край": "Khabarovsk Krai",
    "Смоленская область": "Smolensk Oblast",
    "Оренбургская область": "Orenburg Oblast",
}

RAION_EN = {
    "Дульдургинский район": "Duldurginsky raion",
    "Олёкминский район": "Olyokminsky raion",
    "Улуг-Хемский район": "Ulug-Khemsky raion",
    "Хоринский район": "Khorinsky raion",
    "Байкаловский район": "Baykalovsky raion",
    "Чесменский район": "Chesmensky raion",
    "Еравнинский район": "Eravninsky raion",
    "Ординский район": "Ordinsky raion",
    "Тункинский район": "Tunkinsky raion",
    "Тазовский муниципальный район": "Tazovsky municipal raion",
    "Кяхтинский район": "Kyakhtinsky raion",
    "Бардымский район": "Bardymsky raion",
    "Парабельский район": "Parabelsky raion",
    "Таштыпский район": "Tashtypsky raion",
    "Ак-Довурак": "Ak-Dovurak",
    "Приаргунский район": "Priargunsky raion",
    "Могойтуйский район": "Mogoytuysky raion",
    "Закаменский район": "Zakamensky raion",
    "Тандинский район": "Tandinsky raion",
    "Оловяннинский район": "Olovyanninsky raion",
    "Сорск": "Sorsk (urban okrug)",
    "Алейск": "Aleysk (urban okrug)",
    "Очерский район": "Ochyorsky raion",
    "Сухой Лог": "Sukhoi Log (urban okrug)",
    "Артемовский": "Artyomovsky (urban okrug)",
    "Бикинский район": "Bikinsky raion",
    "Енисейск": "Yeniseysk (urban okrug)",
    "Красноуфимск": "Krasnoufimsk (urban okrug)",
    "Онежский район": "Onezhsky raion",
    "Тяжинский район": "Tyazhinsky raion",
    "Клинцы": "Klintsy (urban okrug)",
    "Яковлевский район": "Yakovlevsky raion",
    "Кезский район": "Kezsky raion",
    "Ельнинский район": "Yelninsky raion",
    "Эхирит-Булагатский район": "Ekhirit-Bulagatsky raion",
    "Минусинск": "Minusinsk (urban okrug)",
    "Новоорский район": "Novoorsky raion",
}


def en_fs(name: str) -> str:
    return FS_EN.get(name, _translit(name))


# Simple BGN/PCGN-style transliteration for Russian raion names not in the
# manual map. Good enough for figure labels.
_TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}


def _translit(s: str) -> str:
    out = []
    for ch in str(s):
        lo = ch.lower()
        if lo in _TRANSLIT:
            tl = _TRANSLIT[lo]
            out.append(tl.capitalize() if ch.isupper() and tl else tl)
        else:
            out.append(ch)
    return "".join(out)


def en_raion(name: str) -> str:
    if name in RAION_EN:
        return RAION_EN[name]
    # Auto-transliterate, then English-ize the suffix
    s = _translit(name)
    s = s.replace("rayon", "raion").replace("rayonu", "raion")
    s = re.sub(r"\bMunitsipalnyy raion\b", "municipal raion", s)
    return s


def _norm_raion(name: str) -> str:
    """Strip 'район' / 'муниципальный район' suffix and lowercase for matching."""
    if pd.isna(name):
        return ""
    s = str(name).strip().lower()
    for suff in (" муниципальный район", " район", "ский район"):
        if s.endswith(suff):
            s = s[: -len(suff)]
    s = s.replace("ё", "е").replace("-", " ").strip()
    return s


def load_raion_panel() -> pd.DataFrame:
    """Aggregate settlements to raion-level casualties + populations."""
    s = pd.read_csv(SHARE / "russia_mediazona_settlements_geocoded.csv")
    sp = s.dropna(subset=["raion_ru", "population"]).copy()
    sp = sp[sp["population"] > 0]
    raion = sp.groupby(["federal_subject_ru", "raion_ru"]).agg(
        casualties=("casualties", "sum"),
        population=("population", "sum"),
        n_settlements=("settlement_ru_raw", "count"),
    ).reset_index()
    raion = raion[raion["population"] >= 5_000].copy()
    raion["per_100k"] = raion["casualties"] / raion["population"] * 100_000
    return raion


def load_fs_rate() -> pd.DataFrame:
    fs = pd.read_csv(SHARE / "russia_regional_casualties_may_2026.csv")
    return fs[["federal_subject_ru", "casualties_per_100k"]].rename(
        columns={"casualties_per_100k": "fs_per_100k"})


def fig_raion_01(raion: pd.DataFrame, fs: pd.DataFrame) -> Path:
    """Top-N ranked dot plot showing raion rates under Rosstat/Wiki denominators
    (corrected) alongside their federal-subject overall rate.

    Earlier versions of this figure used the GeoNames-summed settlement
    population as the raion-level denominator, which systematically undercounts
    rural raions (Wikipedia/Rosstat 2021 census shows the GeoNames-summed sum
    is roughly 45 percent of true raion population across the top raions).
    This version reads from data/processed/raion_rates_corrected.csv, which
    has Rosstat/Wikipedia populations for the top raions.
    """
    # Read the bulk-fetched set: all raions above their FS rate under the
    # corrected (Wikidata SPARQL → Rosstat) denominator.
    above_path = ROOT / "data" / "processed" / "raion_above_fs.csv"
    above = pd.read_csv(above_path)
    above = above.rename(columns={"fs_rate": "fs_per_100k"})
    above["per_100k"] = above["rate_wiki"]
    # Show top 20 by absolute corrected rate (subset of the full ~400)
    top = above.sort_values("per_100k", ascending=False).head(20).copy()
    top["label"] = (
        top["raion_ru"].map(en_raion) + ", " +
        top["federal_subject_ru"].map(en_fs)
    )
    top = top.sort_values("per_100k", ascending=True)

    fig, ax = plt.subplots(figsize=(9, 8.2))
    y = np.arange(len(top))

    # Lines from FS-rate dot to raion-rate dot
    ax.hlines(y, top["fs_per_100k"], top["per_100k"], color="#cfd6dd",
              linewidth=2.0, zorder=1)
    ax.scatter(top["fs_per_100k"], y, s=55, color="#7a8a99",
               edgecolor="white", linewidth=0.6,
               label="federal-subject overall rate", zorder=2)
    ax.scatter(top["per_100k"], y, s=85, color="#a8201a",
               edgecolor="white", linewidth=0.7,
               label="raion rate", zorder=3)

    # Russia-wide reference line — computed from the actual federal-subject panel
    fs_panel = pd.read_csv(SHARE / "russia_regional_casualties_may_2026.csv")
    rus_rate = (fs_panel["casualties_total"].sum() /
                fs_panel["population_2025"].sum() * 100_000)
    ax.axvline(rus_rate, color="#3f7d97", linestyle=":", linewidth=1.0, zorder=0)
    ax.text(rus_rate + 8, -0.5, f"Russia-wide rate ≈ {rus_rate:.0f}/100K",
            fontsize=8, color="#3f7d97", va="center")

    ax.set_yticks(y)
    ax.set_yticklabels(top["label"], fontsize=8.5)
    ax.set_xlabel("confirmed deaths per 100,000 residents (Mediazona, May 2026)")
    fig.suptitle("Top municipalities by per-capita confirmed deaths, "
                 "Wikidata / Wikipedia population denominator",
                 fontsize=12, y=0.98)
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, -0.10),
              frameon=False, fontsize=8.5, ncols=1,
              handletextpad=0.6, borderaxespad=0.0)
    ax.set_xlim(0, top["per_100k"].max() * 1.08)
    ax.grid(axis="x", linestyle=":", color="#dddddd", linewidth=0.5)
    ax.tick_params(axis="x", labelsize=8.5)

    plt.tight_layout()
    out = FIGS / "fig_raion_01_top20.png"
    plt.savefig(out, dpi=200, bbox_inches="tight")
    plt.close()
    print(f"wrote {out}")
    return out


def load_subject_raions(target_fs: list[str]) -> dict[str, gpd.GeoDataFrame]:
    """Load OSM raion polygons for the named federal subjects."""
    out: dict[str, gpd.GeoDataFrame] = {}
    for geojson_path in OSM.rglob("*.geojson"):
        fname = geojson_path.stem
        region_ru = fname.split("_")[0]
        if region_ru not in target_fs:
            continue
        with open(geojson_path, encoding="utf-8") as f:
            data = json.load(f)
        rows = []
        for feature in data.get("features", []):
            props = feature.get("properties", {})
            geom = feature.get("geometry")
            if geom is None:
                continue
            rows.append({
                "raion_ru": props.get("district", ""),
                "geometry": shape(geom),
            })
        gdf = gpd.GeoDataFrame(rows, crs="EPSG:4326")
        out[region_ru] = gdf
    return out


def fig_raion_02(raion: pd.DataFrame, fs: pd.DataFrame) -> Path:
    """Small-multiples choropleth for four high-density federal subjects."""
    target_fs = [
        "Республика Бурятия",
        "Забайкальский край",
        "Республика Тыва",
        "Республика Саха (Якутия)",
    ]
    polys = load_subject_raions(target_fs)
    fs_rates = fs.set_index("federal_subject_ru")["fs_per_100k"].to_dict()

    # build a common color scale across all four panels
    in_panel = raion[raion["federal_subject_ru"].isin(target_fs)].copy()
    vmax = in_panel["per_100k"].quantile(0.97)
    vmin = 0

    fig, axes = plt.subplots(2, 2, figsize=(10, 10))
    axes = axes.flatten()
    cmap = mpl.cm.OrRd

    for ax, fs_name in zip(axes, target_fs):
        gdf = polys.get(fs_name)
        if gdf is None or len(gdf) == 0:
            ax.text(0.5, 0.5, f"no polygons for {fs_name}", ha="center", va="center")
            ax.axis("off")
            continue

        gdf = gdf.copy()
        gdf["raion_key"] = gdf["raion_ru"].apply(_norm_raion)
        rates = raion[raion["federal_subject_ru"] == fs_name].copy()
        rates["raion_key"] = rates["raion_ru"].apply(_norm_raion)
        rate_lookup = rates.set_index("raion_key")["per_100k"].to_dict()
        gdf["per_100k"] = gdf["raion_key"].map(rate_lookup)

        # Russia-tuned Albers
        gdf_proj = gdf.to_crs(
            "+proj=aea +lat_0=50 +lon_0=100 +lat_1=50 +lat_2=70 "
            "+x_0=0 +y_0=0 +ellps=WGS84 +datum=WGS84 +units=m +no_defs"
        )

        gdf_proj.plot(
            column="per_100k",
            ax=ax,
            cmap=cmap,
            vmin=vmin, vmax=vmax,
            edgecolor="white",
            linewidth=0.3,
            missing_kwds={"color": "#eeeeee", "edgecolor": "white",
                          "linewidth": 0.3, "hatch": "//"},
        )

        # Label top raion
        rates_in = rates.dropna(subset=["per_100k"])
        if len(rates_in):
            top_row = rates_in.sort_values("per_100k", ascending=False).iloc[0]
            top_key = top_row["raion_key"]
            match = gdf_proj[gdf_proj["raion_key"] == top_key]
            if len(match):
                centroid = match.iloc[0].geometry.centroid
                ax.annotate(
                    f"{en_raion(top_row['raion_ru'])}\n{top_row['per_100k']:.0f}/100K",
                    xy=(centroid.x, centroid.y),
                    xytext=(20, 25), textcoords="offset points",
                    fontsize=8.5, color="#222",
                    arrowprops=dict(arrowstyle="-", color="#222", lw=0.7),
                    bbox=dict(boxstyle="round,pad=0.25", fc="white",
                              ec="#666", lw=0.5, alpha=0.92),
                )

        fs_rate = fs_rates.get(fs_name, np.nan)
        ax.set_title(
            f"{en_fs(fs_name)}\nfederal-subject rate: {fs_rate:.0f} deaths / 100K",
            fontsize=10.5, loc="center",
        )
        ax.axis("off")

    # "no match" legend sits ABOVE the colorbar
    legend_handles = [
        Patch(facecolor="#eeeeee", edgecolor="white", hatch="//",
              label="no GeoNames-population match (rate not computed)"),
    ]
    fig.legend(handles=legend_handles, loc="lower center",
               bbox_to_anchor=(0.5, 0.085), frameon=False, fontsize=8.5)

    # shared colorbar
    sm = mpl.cm.ScalarMappable(norm=mpl.colors.Normalize(vmin=vmin, vmax=vmax), cmap=cmap)
    sm.set_array([])
    cax = fig.add_axes([0.30, 0.04, 0.4, 0.018])
    cbar = fig.colorbar(sm, cax=cax, orientation="horizontal")
    cbar.set_label("confirmed deaths per 100,000 residents (raion level)",
                   fontsize=9)
    cbar.ax.tick_params(labelsize=8)

    fig.suptitle(
        "Where the casualty burden sits inside the four highest-rate federal subjects",
        fontsize=12, y=0.98,
    )

    plt.subplots_adjust(top=0.88, bottom=0.13, hspace=0.18, wspace=0.05,
                        left=0.02, right=0.98)
    out = FIGS / "fig_raion_02_choropleth.png"
    plt.savefig(out, dpi=200)  # no bbox_inches=tight; preserve full canvas width
    plt.close()
    print(f"wrote {out}")
    return out


def main() -> None:
    raion = load_raion_panel()
    fs = load_fs_rate()
    print(f"raion panel: {len(raion):,} raions (pop ≥ 5K with matched settlements)")
    fig_raion_01(raion, fs)
    fig_raion_02(raion, fs)


if __name__ == "__main__":
    main()
