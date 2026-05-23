---
title: "Inside the Federal Subject: Raion-Level Concentration of Confirmed Russian Military Deaths, May 2026"
author: "Matthew Degtyar"
date: "May 19, 2026"
---

## Key Takeaway

ISW's *Force Generation Updates* identify Buryatia, Zabaykalsky Krai, the Tuva Republic, and the Republic of Sakha (Yakutia) as the federal subjects sending the most recruits per capita. Raion-level data confirms the federal-subject summary statistic is roughly representative inside those subjects: most rural raions inside the headline four sit close to their federal subject's overall rate, with limited intra-subject dispersion. The pattern is different in federal subjects whose overall rate sits at or below the Russia-wide average of approximately 147 confirmed deaths per 100,000 residents. There, individual municipalities (small post-Soviet industrial-satellite cities and peripheral rural raions) run at 1.5 to 3 times the federal-subject rate while a metropolitan core averages them down. Two cases document the pattern. **Sverdlovsk Oblast** (federal-subject rate 172) contains a cluster of six municipalities at 312 to 462 per 100,000; the cluster mixes three Soviet-era small industrial cities (Sukhoi Log, Artyomovsky, Krasnoufimsk) and three rural raions (Taborinsky, Baykalovsky, Kamyshlovsky), all peripheral to Yekaterinburg and the central Urals industrial belt. **Kirov Oblast** (federal-subject rate 273) contains four rural raions on the Komi border (Svechinsky, Oparinsky, Luzsky, Verkhnekamsky) at 412 to 572 per 100,000. Neither federal subject appears on the standard force-generation high-casualty list. The structural type is consistent across the broader matched panel: where a federal subject contains a large metropolitan core, the peripheral cluster becomes visible at municipality resolution. A municipality-level layer at OKTMO resolution would add this dimension to *Force Generation Update* tracking for federal subjects with a metropolitan-anchored structure.

## What the federal-subject lens captures and what it misses

Mediazona and BBC Russian Service maintain the closest open-source proxy for Russian military deaths: a confirmed-death tracker at 200.zona.media that records approximately 211,000 deaths since February 2022 across the 83 internationally-recognized federal subjects (excluding Crimea, Sevastopol, and the four federal subjects Russia claimed annexation of in 2022, outside the GADM 4.1 frame). Attribution to a specific federal subject relies on obituaries, social-media notices, and regional-government announcements reaching Mediazona's volunteer compilers. The federal-subject totals are widely cited, including in ISW's *Russian Force Generation and Technological Adaptations Update* series.

Per-capita normalization at the federal-subject level shows a familiar pattern: the Tuva Republic at 560 confirmed deaths per 100,000 residents, the Chukotka Autonomous Okrug at 530, the Republic of Buryatia at 470, Zabaykalsky Krai at 460, and the Altai Republic at 374, three to eight times the rates recorded in southern North Caucasus federal subjects or in Moscow. Inside the headline federal subjects, the federal-subject rate is a reasonable summary of the underlying raion distribution: most rural raions inside Buryatia, Tuva, Zabaykalsky, and Sakha record per-capita rates close to or modestly above their own federal-subject overall rate. Reporting at finer resolution inside them adds limited substantive insight.

The lens behaves differently in federal subjects whose overall rate sits at or below the Russia-wide average. There, a metropolitan core (Yekaterinburg, Perm, Voronezh, Chelyabinsk) carries enough of the federal subject's population to pull the rate down, while peripheral municipalities (small post-Soviet industrial cities and rural agricultural raions) run substantially above. Resolving this requires reading the panel at municipality scale rather than at the federal-subject scale.

## Methodology: settlement → raion → OKTMO

Mediazona publishes per-region «населенные_пункты» pages that attribute confirmed deaths to individual settlements. Scraping the 82 federal-subject pages produced 27,075 settlement-region rows. Joining those settlements to specific raions required three steps. First, a within-federal-subject lookup against the GeoNames Russia gazetteer keyed by normalized Cyrillic name, with the highest-population candidate selected when multiple matched and a fuzzy-match residual at ≥0.90 similarity. This step recovered settlement coordinates for **94.1 percent of total casualty volume**. Second, a point-in-polygon spatial join against 2,341 OpenStreetMap admin_level=6 raion polygons assigned a specific raion to 91.2 percent of casualty volume. Third, name-matching of raion names to Rosstat's All-Russian Classifier of Territories of Municipal Formations (OKTMO, May 2026 vintage) within each federal subject produced an 8-digit raion-level code that joins directly to Rosstat's municipal-level statistics, covering 85.8 percent of total casualty volume.

Raion-level per-capita rates are computed against Russian-language census populations. The GeoNames settlement populations carried in the underlying panel are unsuitable as a denominator in rural Russia: GeoNames coverage skews toward settlements with postal codes or formal census recognition, leaving small rural villages systematically undercounted by roughly 55 percent for the smallest rural raions. The correction at panel scale uses two complementary sources: a SPARQL query against query.wikidata.org for every Russian municipal raion with a P1082 (population) claim, yielding 47,028 (raion, year, population) observations covering 1,757 distinct raions; and a per-article Wikipedia fetch for an additional 122 municipalities that Wikidata is missing P1082 claims for. Deduplicated, the two sources yield 1,780 unique (raion, federal-subject) pairs with a population estimate; 1,530 match a raion in the panel by name.

## Evidence: the Sverdlovsk and Kirov clusters

Figure 1 shows the top 20 municipalities by per-capita confirmed-death rate under the corrected denominator. Several entries are urban okrugs rather than rural raions; Russia's admin_level=6 boundary set treats both as municipality-equivalent units, and Mediazona's casualty attribution operates at the same resolution.

![Top 20 municipalities by per-capita confirmed-death rate. The red dot is the corrected municipality rate; the gray dot is the federal subject's overall rate. Dashed vertical line marks the Russia-wide rate of approximately 147 per 100,000. Source: Mediazona × BBC Russian Service confirmed-death tracker (scraped May 15, 2026); municipality populations from Wikidata SPARQL (latest reported value, P1082) supplemented by per-article Wikipedia infobox fetches; federal-subject rates from Rosstat 2025 population estimates.](../figures/fig_raion_01_top20.png)

The headline finding is **Sverdlovsk Oblast**, a federal subject not on the standard force-generation high-casualty list. Sverdlovsk's federal-subject rate is 172 per 100,000, below the Russia-wide average. Six municipalities inside it sit above that rate:

| Municipality | Rate per 100K | Multiple vs FS rate (172) | Type |
|---|---|---|---|
| Sukhoi Log (urban okrug) | 462 | 2.7× | Soviet-era industrial city |
| Artyomovsky (urban okrug) | 431 | 2.5× | Soviet-era industrial city |
| Taborinsky raion | 384 | 2.2× | Rural agricultural |
| Baykalovsky raion | 372 | 2.2× | Rural agricultural |
| Krasnoufimsk (urban okrug) | 369 | 2.2× | Soviet-era industrial city |
| Kamyshlovsky | 312 | 1.8× | Mixed urban/rural |

The cluster mixes three small Soviet-era single-industry cities (Sukhoi Log: cement and refractory minerals; Artyomovsky: coal; Krasnoufimsk: forestry and rail-machinery) of 28,000–39,000 residents and three rural municipalities of 5,000–20,000 residents (Taborinsky, Baykalovsky, Kamyshlovsky), all peripheral to Yekaterinburg and the central Urals industrial belt. The federal-subject rate is pulled down by Yekaterinburg's 1.5 million residents and the major industrial cities of the Urals corridor; the peripheral six are six times further out on the rate distribution than the federal-subject summary suggests.

**Kirov Oblast** is the cleanest replication. Kirov's federal-subject rate is 273 per 100,000, modestly above the Russia-wide average but well below the headline tier. Four rural-agricultural raions on the Komi border sit above the federal-subject rate while the federal subject as a whole reads as moderate: Svechinsky raion at 572 per 100,000 (2.1× the federal-subject rate), Oparinsky at 463 (1.7×), Luzsky at 454 (1.7×), and Verkhnekamsky at 412 (1.5×). Kirov city (population ~510,000) and its agglomeration carry the federal-subject rate down; the rural northern raions carry the actual recruitment burden up.

The pattern replicates beyond these two cases. Across the matched panel, 418 municipalities sit above their federal-subject rate; the right tail of the distribution concentrates in federal subjects with a metropolitan-anchored structure, including Krasnoyarsk Krai, Perm Krai, Khabarovsk Krai, Voronezh Oblast (where Repyovsky raion at 667 per 100,000 against a federal-subject rate of 131 is the largest single multiple in the panel at 5.1×), Tomsk Oblast, Arkhangelsk Oblast, Bryansk Oblast, and Chelyabinsk Oblast. None of these federal subjects appears in the standard force-generation high-casualty list. The structural type is consistent: small post-Soviet industrial cities and peripheral rural raions on the edge of a metropolitan core.

## Implication

The federal-subject summary statistic fairly represents the underlying raion distribution in the headline ethnic-minority republics (Buryatia, Tuva, Zabaykalsky, Sakha), where intra-subject dispersion is limited. In federal subjects with a metropolitan-anchored structure, the same summary statistic averages over a peripheral cluster of municipalities running 1.5 to 3 times the federal-subject rate. The Sverdlovsk and Kirov cases above are the documented examples; the broader matched panel suggests the pattern extends across roughly a dozen additional federal subjects whose municipality-level recruitment burden is visible only at OKTMO resolution.

A municipality-level layer at OKTMO resolution would add this dimension to *Force Generation Update* tracking without changing the framework for the headline tier where the federal-subject summary already works. The supporting CSV (`russia_mediazona_settlements_geocoded.csv`, 26,637 settlement-level rows with federal-subject, raion, and 8-digit OKTMO code) merges directly to Rosstat's municipal economic indicators on `oktmo_8`.

## Caveats

Mediazona's count is a lower bound on actual deaths and rural losses are believed to be underrepresented relative to urban losses; the aggregate raion-level finding is therefore likely a lower bound on the rural concentration. Buryat, Sakha, and Tuvan diaspora networks and regional Russian-language press surface casualty notices more reliably than quieter Russian-majority municipalities of comparable size, so precise rank order among the top raions reflects reporting intensity as much as actual deaths.

619 of the 2,149 panel raions (29 percent) have no Wikidata or Wikipedia population estimate. Kurgan Oblast, the Nenets Autonomous Okrug, Karachay-Cherkessia, and North Ossetia–Alania return zero matches; the Khanty-Mansi Autonomous Okrug, Sakhalin Oblast, Moscow Oblast, Chechnya, and Magadan Oblast each match under 25 percent of their panel raions. The North Caucasus blind spot is particularly worth flagging: federal-subject-level data shows Chechnya, Karachay-Cherkessia, and North Ossetia well below the Russia-wide rate, but the raion-level picture inside them is not observable from this analysis. A sanity cap of 800 confirmed deaths per 100,000 was applied to drop 11 municipalities with implausibly high rates that almost certainly reflect OSM polygon overlap between cities and surrounding rural raions of the same name (seven of the 11 are Kemerovo Oblast city/raion pairs). None of the dropped 11 fall in Sverdlovsk, Kirov, or any other federal subject highlighted in the body.

## Sources cited

- Mediazona × BBC Russian Service, confirmed-death tracker, https://200.zona.media (scraped May 15, 2026; cumulative since February 2022).
- ISW, *Russian Force Generation and Technological Adaptations Update* series, July 2024 – March 2026.
- Wikidata SPARQL endpoint, query.wikidata.org, population claims (P1082) for Russian municipal raions.
- GeoNames Russia data dump, http://download.geonames.org/export/dump/RU.zip.
- OpenStreetMap contributors, admin_level=6 polygons via the timurkanaz/Russia_geojson_OSM repository.
- Rosstat, All-Russian Classifier of Territories of Municipal Formations (OKTMO), May 2026 vintage, https://rosstat.gov.ru/opendata/7708234640-oktmo.

---

*Dataset:* the full panel (six joined CSVs plus the OKTMO-coded settlement-level file, 26,637 rows) is published on Kaggle at <https://www.kaggle.com/datasets/matthewdegtyar/russia-mediazona-casualties-bonuses-panel-0526>.
