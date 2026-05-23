"""
12_spatial_join_raions.py — point-in-polygon join Mediazona settlements
(via their GeoNames lat/lon) to Russian municipal-district (raion) polygons
from OpenStreetMap admin_level=6, courtesy of the timurkanaz/Russia_geojson_OSM
repo.

Result: each geocoded Mediazona settlement gets a raion name in Russian.
This is one step below federal-subject and one step above settlement.
ISW analysts who want OKTMO can do a name-based lookup from raion name to
the Rosstat OKTMO classifier (8-digit raion-level OKTMO) much more easily
than the geocoding work in src/11.

Outputs:
  data/processed/mediazona_settlements_geocoded_raion.csv
    federal_subject_ru, settlement_ru_raw, casualties, geonameid,
    geoname_cyrillic, geoname_latin, latitude, longitude, population,
    match_type, raion_ru
"""
from __future__ import annotations
import json
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import shape, Point

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
OSM_DIR = RAW / "osm_russia_regions"


def load_raions() -> gpd.GeoDataFrame:
    """Load all raion polygons from the OSM-derived geojson files."""
    rows = []
    for geojson_path in sorted(OSM_DIR.rglob("*.geojson")):
        # Filename pattern: "<Cyrillic>_<English>.geojson"
        fname = geojson_path.stem
        region_ru = fname.split("_")[0]
        region_en = "_".join(fname.split("_")[1:]) if "_" in fname else ""
        with open(geojson_path, encoding="utf-8") as f:
            data = json.load(f)
        for feature in data.get("features", []):
            props = feature.get("properties", {})
            geom = feature.get("geometry")
            if geom is None:
                continue
            rows.append({
                "region_ru": region_ru,
                "region_en": region_en,
                "raion_ru": props.get("district", ""),
                "geometry": shape(geom),
            })
    gdf = gpd.GeoDataFrame(rows, crs="EPSG:4326")
    print(f"Loaded {len(gdf):,} raion polygons across {gdf['region_ru'].nunique()} federal subjects")
    return gdf


def main() -> None:
    print("Loading geocoded settlements...")
    settlements = pd.read_csv(PROC / "mediazona_settlements_geocoded.csv")
    print(f"  {len(settlements):,} total rows")
    geo = settlements.dropna(subset=["latitude", "longitude"]).copy()
    print(f"  {len(geo):,} with lat/lon (geocoded)")

    geo_gdf = gpd.GeoDataFrame(
        geo,
        geometry=gpd.points_from_xy(geo["longitude"], geo["latitude"]),
        crs="EPSG:4326",
    )

    print("\nLoading raion polygons...")
    raions = load_raions()

    print("\nSpatial-joining settlements → raions...")
    joined = gpd.sjoin(geo_gdf, raions[["raion_ru", "region_ru", "geometry"]],
                       how="left", predicate="within")

    n_with_raion = joined["raion_ru"].notna().sum()
    print(f"  {n_with_raion:,}/{len(geo_gdf):,} settlements assigned a raion "
          f"({n_with_raion/len(geo_gdf):.1%})")

    # Some settlements may be assigned to multiple raions due to polygon overlap
    # at boundaries; deduplicate by keeping first match (one row per settlement).
    joined = joined.drop_duplicates(subset=["federal_subject_ru", "settlement_ru_raw", "geonameid"])
    # Drop the join-helper column
    if "index_right" in joined.columns:
        joined = joined.drop(columns=["index_right"])
    if "region_ru" in joined.columns:
        joined = joined.drop(columns=["region_ru"])

    # Merge raion info back to the full settlements table (including unmatched
    # ones that never had lat/lon)
    raion_lookup = joined[["federal_subject_ru", "settlement_ru_raw", "geonameid", "raion_ru"]]
    final = settlements.merge(
        raion_lookup,
        on=["federal_subject_ru", "settlement_ru_raw", "geonameid"],
        how="left",
    )

    out = PROC / "mediazona_settlements_geocoded_raion.csv"
    final.to_csv(out, index=False)
    print(f"\nWrote {out}")
    print(f"  Total rows: {len(final):,}")
    print(f"  With lat/lon: {final['latitude'].notna().sum():,}")
    print(f"  With raion: {final['raion_ru'].notna().sum():,}")

    # Casualty-volume coverage of raion assignment
    total_cas = final["casualties"].sum()
    raion_cas = final[final["raion_ru"].notna()]["casualties"].sum()
    print(f"  Casualty volume with raion: {raion_cas:,}/{total_cas:,} "
          f"({raion_cas/total_cas:.1%})")

    # Print example unmatched-by-raion (had lat/lon but no raion polygon found)
    no_raion_with_xy = final[final["latitude"].notna() & final["raion_ru"].isna()]
    print(f"\n  Geocoded but no raion match: {len(no_raion_with_xy):,}")
    if len(no_raion_with_xy):
        top = no_raion_with_xy.sort_values("casualties", ascending=False).head(5)
        print("  Top 5 by casualties:")
        for _, r in top.iterrows():
            print(f"    {r['federal_subject_ru']:<30s} {r['settlement_ru_raw']:<20s} "
                  f"({r['latitude']:.3f}, {r['longitude']:.3f}) cas={int(r['casualties'])}")


if __name__ == "__main__":
    main()
