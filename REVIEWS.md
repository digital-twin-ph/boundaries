# Reviews

Each level's boundaryID is compared with what geoBoundaries currently publishes, every six months. Each review is a
row here; a changed boundaryID is rebuilt as a new level, never edited in place.

| Date | Levels | Found | Next due |
|---|---|---|---|
| 2026-11-20 | All ten, at their build | Built from geoBoundaries' release of 12 December 2023 (commit `9469f09`) | 2027-05-21 |
| 2026-12-20 | Water: HydroLAKES 1.0 for BRA, COD, KOR, RWA and SLE | Built from `HydroLAKES_polys_v10_shp.zip`, sha256 `9ef63498…e1f9` | 2027-06-20 |
| 2026-12-21 | SSD ADM1, added | The file at commit `9469f09`, sha256 `87ff5de6…e5d4`; geoBoundaries' current boundaryID for it is the same, `SSD-ADM1-48771326` | 2027-06-21 |
| 2026-12-31 | SLE ADM2, added | `SLE-ADM2-65957751`, 14 districts as stated, CC BY 3.0 IGO, drawn by the Government of Sierra Leone and OCHA ROWCA, sha256 `968956ce…ed84`. Served from a snapshot URL (`64c2d8ec…e03ed`), not the `9469f09` commit the other levels were built from, because that is what the API documents today | 2027-07-01 |
