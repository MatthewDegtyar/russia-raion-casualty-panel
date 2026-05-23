# russia-raion-casualty-panel

Open-source data and code for a raion-level analysis of confirmed Russian military casualties (Mediazona × BBC Russian Service), joined to GeoNames coordinates, OpenStreetMap `admin_level=6` raion polygons, and Rosstat 8-digit OKTMO codes. Approximately 211,000 confirmed deaths attributed across 83 internationally-recognized federal subjects since February 2022.

The supporting dataset is published on Kaggle: <https://www.kaggle.com/datasets/matthewdegtyar/russia-mediazona-casualties-bonuses-panel-0526>.

The writing sample built on this panel is in [`memo/russia_raion_casualty_density.pdf`](memo/russia_raion_casualty_density.pdf).

## Headline finding

The federal-subject summary statistic widely cited from Mediazona reporting is roughly representative of the underlying raion distribution inside Buryatia, Tuva, Zabaykalsky Krai, and Sakha (Yakutia) — the four ethnic-minority republics that already anchor force-generation analysis. In federal subjects with a metropolitan-anchored structure, the same summary averages over peripheral clusters of municipalities running 1.5 to 3× the federal-subject rate. Sverdlovsk Oblast (federal-subject rate 172) contains six municipalities at 312 to 462 per 100K; Kirov Oblast (rate 273) contains four rural raions on the Komi border at 412 to 572. Neither federal subject appears on the standard force-generation high-casualty list.

## Repo layout

```
src/        Build pipeline (Python). Numbered roughly in execution order.
memo/       Writing sample (Markdown + rendered PDF + LaTeX preamble).
figures/    PNGs referenced by the memo and the supporting LinkedIn post.
share/      The CSVs uploaded to Kaggle plus their audit + metadata files.
```

## Pipeline (high level)

1. **Scrape Mediazona's per-region «населенные пункты» pages** for confirmed-death attribution at settlement resolution (`src/09_scrape_mediazona_settlements.py`, ~27K settlement-region rows).
2. **Geocode against GeoNames Russia** with normalized-Cyrillic and fuzzy name matching at ≥0.90 similarity (`src/11_geocode_settlements.py`, 94 percent coverage by casualty volume).
3. **Point-in-polygon join to OpenStreetMap `admin_level=6` raion polygons** (`src/12_spatial_join_raions.py`, 91 percent of casualty volume).
4. **Name-match each raion to Rosstat OKTMO** (8-digit code) within each federal subject (`src/13_join_oktmo.py`, 86 percent).
5. **Correct the population denominator** via a Wikidata SPARQL pull on P1082, with Wikipedia infobox fallback for raions Wikidata is missing (`src/17_…22_…`; 1,757 raions matched).
6. **Audit the joined panel** structurally and against the upstream sources (`src/14_audit_share_bundle.py`; 73-check pre-publication suite).

## Reproducibility

The repo intentionally does not bundle raw scrapes or processed `gpkg` files (≈255 MB). To reproduce:

- Get the cleaned panel from Kaggle (link above).
- Or re-run the scraping pipeline from `src/05_*`, `src/09_*`, `src/17_*`, `src/19_*`. The Mediazona scrapers need a residential-proxy provider; population fetches respect a 100 req/min global rate limit; Wikidata SPARQL is unauthenticated.

## Memo (writing sample)

[`memo/russia_raion_casualty_density.pdf`](memo/russia_raion_casualty_density.pdf) — *Inside the Federal Subject: Raion-Level Concentration of Confirmed Russian Military Deaths, May 2026*. Five pages, one figure in the rendered PDF (more in this repo's `figures/`). Source markdown alongside.

## Sources

- Mediazona × BBC Russian Service confirmed-death tracker — <https://200.zona.media>.
- Wikidata SPARQL endpoint — <https://query.wikidata.org>.
- GeoNames Russia data dump — <http://download.geonames.org/export/dump/RU.zip>.
- OpenStreetMap raion polygons via the `timurkanaz/Russia_geojson_OSM` repository.
- Rosstat All-Russian Classifier of Territories of Municipal Formations (OKTMO), May 2026 vintage — <https://rosstat.gov.ru/opendata/7708234640-oktmo>.

## License

MIT.
