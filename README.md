# Boundaries

Administrative boundaries from [geoBoundaries](https://www.geoboundaries.org) (gbOpen), held so that
[Fieldwork](https://github.com/fieldwork-app/fieldwork) can list a country's units before any shapes are downloaded,
and then download only the shapes chosen.

geoBoundaries publishes each level as one file: Brazil's 5,570 municipalities are 76 MB, which has to arrive before a
single name can be shown. Here the same level is a list of its units (0.7 MB) and 69 parts of at most 1 MB. Rio de
Janeiro state's 92 municipalities are in 4 of them.

## What each level holds

```
<ISO3>/<ADM>/
  level.json        geoBoundaries' description of the level, as its API returned it
  units.csv         one row per unit: shapeID, name, ISO code, the part holding it, an interior point,
                    bounding box, area in km², vertices and bytes
  parts/pNNN.geojson  the level's own features, unchanged, grouped with their neighbours
  provenance.json   boundaryID, release, licence, who drew it, the source file's URL, size and sha256,
                    how the parts were cut, the unit count checked, and when it was last reviewed
```

## The rules

- **As published.** Each feature in `parts/` is geoBoundaries' feature: its properties and coordinates are not
  changed, simplified or repaired. The build checks that the parts hold every unit of the source file and no other.
- **The licence first.** geoBoundaries states a licence per boundary, not per source. Each level's `provenance.json`
  names it and whether it is share-alike. A level is a folder of its own, so a share-alike level (the DR Congo's ADM1,
  ODbL from OpenStreetMap) is never mixed into another's files.
- **Parts group neighbours, not provinces.** Units are ordered along a Hilbert curve through each unit's interior
  point and cut into parts of at most 1,000,000 bytes. Grouping by province would need the ADM1 level, which may come
  from another source under another licence.
- **Pinned by content.** geoBoundaries' boundaryID *"changes only if the underlying data changes"*. A level here is
  the boundaryID in its `provenance.json`; a new one is a new build, never an edit.
- **Reviewed every six months.** Each level's boundaryID is compared with what geoBoundaries currently publishes. A
  change is reported in `REVIEWS.md` and rebuilt from the new file; nothing is replaced silently.

## Levels held

Started with the levels Fieldwork's worked examples use.

| Level | boundaryID | Units | Parts | Licence | Used by |
|---|---|---|---|---|---|
| BRA ADM1 | BRA-ADM1-14911670 | 27 | 5 | CC BY 2.5 | |
| BRA ADM2 | BRA-ADM2-56859067 | 5,570 | 69 | CC BY 3.0 IGO | Dengue in Rio de Janeiro state, 2024 |
| COD ADM1 | COD-ADM1-28894549 | 26 | 6 | **ODbL 1.0** (share-alike) | Ebola in the DR Congo (started) |
| COD ADM2 | COD-ADM2-63176286 | 189 | 6 | CC BY 3.0 IGO | Ebola in the DR Congo (started) |
| KOR ADM1 | KOR-ADM1-68945753 | 17 | 1 | Public Domain | MERS in South Korea, 2015 |
| RWA ADM1 | RWA-ADM1-91480417 | 5 | 3 | CC BY 4.0 | |
| RWA ADM2 | RWA-ADM2-39286606 | 30 | 6 | CC BY 4.0 | Population models beside a census |
| SLE ADM0 | SLE-ADM0-89611731 | 1 | 1 | CC BY 4.0 | Measles in Sierra Leone, 2019 |
| SSD ADM1 | SSD-ADM1-48771326 | 10 | 1 | CC BY 3.0 IGO | Ebola in the DR Congo: health facilities near the South Sudan border |
| USA ADM1 | USA-ADM1-66186276 | 56 | 10 | Public Domain | Oswego, 1940 |
| USA ADM2 | USA-ADM2-52423323 | 3,233 | 10 | Public Domain | Child asthma and ozone in New York City |

### The world's countries

| Level | Countries | Parts | Licence | Used by |
|---|---|---|---|---|
| ALL ADM0 | 144 | 29 | each its own, none share-alike (CC BY, public domain, OGL and others) | Open-access epidemiology journals, 2026 |
| ALL ADM0-share-alike | 89 | 23 | each its own, **ODbL 1.0 or CC BY-SA** (share-alike) | Open-access epidemiology journals, 2026 |

geoBoundaries has no world file under one licence: each country's ADM0 carries its own. So the 233 countries are two
levels, the share-alike ones apart, and a map of the world loads both. These are geoBoundaries' **simplified** files
(`simplifiedGeometryGeoJSON`, 74.8 MB for all 233, against 401 MB for the full-detail composite), enough for a map of
countries and not for measuring a border. Each level's `sources.csv` gives every country's boundaryID, licence, who drew
it, and its file's URL, size and sha256; `units.csv` adds the boundaryID, licence and who drew it to each row. Built with
`python scripts/build_world.py <saved-copies folder>`, from geoBoundaries' release built 2 and 6 November 2026.

**What the files say about themselves, found 2026-11-30.** Two countries' features carry a province's properties:
India's (IND-ADM0-84047592, 3.27 million km², the whole country) is named *Puducherry* with shapeISO *IN-PY*, and
Italy's (ITA-ADM0-42024856) *Nord-Ovest* with none. Seven carry no shapeISO: Tokelau, Saint Pierre and Miquelon, Nepal
(named *NEPAL*), Slovenia, the Philippines (*The Philippines*), Antarctica and Myanmar. Kept as published. Each shapeID
begins with its file's boundaryID number (84047592B… is IND-ADM0-84047592), and `units.csv` gives each row its file's
boundaryID, so a country's code is read from its file.

### The world's countries, for a world map: Natural Earth

| Level | Countries | Parts | Licence | Used by |
|---|---|---|---|---|
| ALL ADM0-natural-earth-50m | 248 | 4 | public domain, but Gibraltar CC BY 4.0 | Open-access epidemiology journals, 2026 |

[Natural Earth](https://www.naturalearthdata.com/)'s countries at 1:50 million, release 5.1.2: 1,620 polygons and 99,613
vertices, against 31,309 polygons and 1.75 million vertices in geoBoundaries' simplified files above. Drawn for maps of
the world, with borders as they stand on the ground, as a cartographic choice. **For drawing, and for joining a table
by country code, on a world map; never for measuring.** Fieldwork refuses these outlines to any step that measures or
places points, and the geoBoundaries levels above stay for that.

Not from geoBoundaries, so the rules above that name it do not apply as written: the features are Natural Earth's,
unchanged but for three changes, made so that every country a table names has an outline to join to (the practitioner,
2026-12-04); the level is pinned by the file's sha256, in `provenance.json`, which lists each change. A unit's name and
code are Natural Earth's `NAME` and `ISO_A3_EH` (its `ISO_A3` is -99 for France and Norway).

- French Guiana, Guadeloupe, Martinique, Mayotte and Réunion, which Natural Earth draws as pieces of France, are units
  of their own: the same pieces, moved and not redrawn.
- Gibraltar, which Natural Earth does not draw at 1:50m, is geoBoundaries' outline from ALL ADM0 above, CC BY 4.0.
- Kosovo, with no code in Natural Earth, has XKX, the code geoBoundaries gives it, in `level.json`'s `codes`.

Northern Cyprus, Somaliland and the Siachen Glacier have no code there and none here. Built with
`python scripts/build_natural_earth.py <ne_50m_admin_0_countries.geojson>`.

South Sudan's ADM1, added 2026-12-21, is the file at the same commit `9469f09`. Its description was read that day,
when geoBoundaries' current release was built on 2 November 2026, so its `provenance.json` gives that build date; the
boundaryID and the source's update date (19 January 2023) are the same in both.

The countries' levels above are from geoBoundaries' release built 12 December 2023, files at commit `9469f09` of
[wmgeolab/geoBoundaries](https://github.com/wmgeolab/geoBoundaries).

## Water inside the levels: HydroLAKES

So that Fieldwork can keep moved points out of lakes, and say how much of a unit is water, each held level has the
lakes inside its units from [HydroLAKES](https://www.hydrosheds.org/products/hydrolakes) 1.0 (Messager et al. 2016,
https://doi.org/10.1038/ncomms13603). HydroLAKES maps lakes and reservoirs of 10 ha (0.1 km²) and more; smaller
water, and rivers, are not in it.

```
<ISO3>/water/hydrolakes/
  parts/pNNN.geojson  every lake inside a unit of any of the country's held levels, once, as published
  provenance.json     the source file's URL, size and sha256, the licence, the parts' rule and the review dates
<ISO3>/<ADM>/water/hydrolakes/
  units.csv           one row per unit: shapeID, name, lakes, lake area in km², unit area in km², lake share
  lakes.csv           one row per lake: Hylak_id, name, type, area, the part holding it, and the km² in each unit
  provenance.json     the level's boundaryID and the counts
```

- **As published.** A lake is HydroLAKES' feature, its attributes and coordinates unchanged. A lake across a border is
  held whole (Lake Kivu is 2,400.88 km², about 995 km² of it in Rwanda); `lakes.csv` gives the km² in each unit.
- **The licence.** CC BY 4.0 (HydroLAKES technical documentation, section 4.1). The authors ask that the data not be
  redistributed in whole in its original format on other websites without their written permission: held here are
  only the lakes inside the held levels, as GeoJSON, never the whole database or its shapefile.
- **Countries held**, so far:

| Country | Levels | Lakes | Parts | Size |
|---|---|---|---|---|
| BRA | ADM1, ADM2 | 21,209 | 45 | 43 MB |
| COD | ADM1, ADM2 | 944 | 3 | 2.5 MB |
| KOR | ADM1 | 630 | 2 | 1.0 MB |
| RWA | ADM1, ADM2 | 66 | 1 | 0.5 MB |
| SLE | ADM0 | 58 | 1 | 0.1 MB |

  The USA's levels have no water here yet: their 104,488 lakes would be about 196 MB, and North America is left for
  now.

```
python scripts/build_water.py <HydroLAKES_polys_v10_shp.zip> RWA/ADM1 RWA/ADM2
```

The build reads the zip as downloaded and refuses one whose sha256 differs from the one it names. It needs
`geopandas`, `pyogrio`, `shapely` and `pyproj`.

## Water inside the levels: OpenStreetMap river areas

HydroLAKES has no rivers. So that a unit's land leaves out wide rivers as well as lakes, some held levels also have
the river areas inside their units from OpenStreetMap, as Geofabrik publishes them in its free shapefiles: the
`gis_osm_water_a_free_1.shp` layer, class `riverbank` (a river drawn as an area). A river mapped only as a line has no
area and is not here, so a unit's river area is what mappers have drawn, not all the river there is.

```
<ISO3>/water/osm-riverbanks/
  parts/pNNN.geojson  every river area inside a unit of any of the country's held levels, once, as published
  provenance.json     the extract's URL, date, size, sha256 and md5, the licence, the parts' rule and the counts
<ISO3>/<ADM>/water/osm-riverbanks/
  units.csv           one row per unit: shapeID, name, river areas, river km², river km² not already lake, unit km², river share
  rivers.csv          one row per river area: osm_id, name, the part holding it, and the units it touches
  provenance.json     the level's boundaryID and the counts
```

- **Not counted twice.** Where OpenStreetMap's river area and a HydroLAKES lake overlap (a river widening into a
  reservoir), `river_km2_not_lake` is the river area outside the lakes. A unit's land is
  `unit_km2 − lake_km2 − river_km2_not_lake`.
- **The licence.** ODbL 1.0, share-alike, © OpenStreetMap contributors. These files are held in their own
  `osm-riverbanks` folders, apart from the CC BY lakes and boundaries, and anything made from them carries ODbL.
- **Levels drawn differently.** geoBoundaries draws Rwanda's ADM1 and ADM2 with outlines that do not match: land
  inside ADM2 and not ADM1 is 40.0 km² (4.6 km² of it river), and inside ADM1 and not ADM2 is 28.0 km² (1.3 km²
  river). Each level's figures are right for its own outlines, so the two levels' totals differ.
- **Part of a country.** Geofabrik has no single free shapefile for Brazil, so Brazil's river areas are from its
  Sudeste region: Espírito Santo, Minas Gerais, Rio de Janeiro and São Paulo (spelled as geoBoundaries spells them,
  `COVERS` in the script). Only those four states are listed, and of ADM2 the municipalities whose interior point lies
  in them; the other 23 states are not in `units.csv`, so Fieldwork gives them no land figure rather than land with
  their rivers left in.
- **Countries held**, so far (extracts of 2026-12-25 and 2026-12-27):

| Country | Levels | River areas | River km² (not lake) | Parts | Size |
|---|---|---|---|---|---|
| RWA | ADM1 | 233, in 5 of 5 units | 23.5 (23.4) | 2 | 1.5 MB |
| RWA | ADM2 | 233, in 21 of 30 units | 26.8 (26.6) | | |
| SLE | ADM0 | 196 | 476.6 (475.4) | 3 | 2.3 MB |
| COD | ADM1 | 1,734, in 26 of 26 units | 13,096.2 (13,020.4) | 48 | 44 MB |
| COD | ADM2 | 1,711, in 154 of 189 units | 12,530.9 (12,455.5) | | |
| KOR | ADM1 | 2,060, in 17 of 17 units | 691.0 (645.4) | 8 | 7.0 MB |
| BRA | ADM1 | 2,102, in 4 of 4 units (Sudeste only) | 2,153.5 (1,601.2) | 40 | 36 MB |
| BRA | ADM2 | 2,103, in 662 of 1,666 units (Sudeste only) | 2,063.0 (1,589.5) | | |

  Rwanda's 234 river areas, the union over both levels, are held once. DR Congo's two levels differ by 565 km² of river, as Rwanda's do, by their outlines; where
  is not measured here.

```
python scripts/build_riverbanks.py <country>-<YYMMDD>-free.shp.zip RWA/ADM1 RWA/ADM2
```

The build reads the zip as downloaded, checks its md5 against Geofabrik's `MD5SUMS` beside it, and subtracts the
country's HydroLAKES lakes where they are held (build those first).

## Building a level

```
python scripts/build.py <folder of saved geoBoundaries answers> BRA/ADM2
```

The folder holds the API's answer and the level's GeoJSON as they were downloaded, with a `RECORDED.json` giving each
one's URL, size and sha256. The build fetches nothing and refuses a file whose sha256 differs. It needs `shapely` and
`pyproj`.

## Citing

geoBoundaries asks to be cited as: Runfola, D. et al. (2020) geoBoundaries: A global database of political
administrative boundaries. PLoS ONE 15(4): e0231866. https://doi.org/10.1371/journal.pone.0231866. Each level also
names who drew it (`drawnBy` in `provenance.json`); cite them under the level's own licence.
