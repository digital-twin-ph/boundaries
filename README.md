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

The countries' levels above are from geoBoundaries' release built 12 December 2023, files at commit `9469f09` of
[wmgeolab/geoBoundaries](https://github.com/wmgeolab/geoBoundaries).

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
