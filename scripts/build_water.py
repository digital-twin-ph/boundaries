"""The lakes and reservoirs inside a held level's units, from HydroLAKES.

    python scripts/build_water.py <HydroLAKES zip> <ISO3>/<ADM> [...]

<ISO3>/water/hydrolakes/ holds the country's lakes once, the union over the levels built, in parts/; each level's
<ISO3>/<ADM>/water/hydrolakes/ holds its units.csv and lakes.csv, naming the country's part each lake is in. Held once
because two levels of one country share most lakes: Brazil's two were 44 MB each, the USA's 196 MB each (2026-12-20).

Nothing is fetched here. The zip is HydroLAKES_polys_v10_shp.zip as HydroSHEDS publishes it; its size and sha256 are
checked against the ones it was built from, and refused if they differ, then recorded in provenance.json. The lakes are not changed: each part is a FeatureCollection of HydroLAKES' own features,
properties and coordinates as published, each lake once, however many units it touches.

WHICH LAKES. A lake belongs to a unit where its polygon and the unit's intersect with an area above zero; touching along
an edge is not inside. The water a unit holds is the geodesic area (WGS84) of each lake's intersection with the unit,
summed; a lake across a border counts in each unit for its own share. HydroLAKES maps lakes of 10 ha and more: a unit
with no lake listed holds none of that size in HydroLAKES, which is not the same as holding no water.

PARTS GROUP NEIGHBOURS, as the level's own parts do: lakes ordered along a Hilbert curve through each lake's interior
point, then cut into parts of at most PART_BYTES.
"""
import csv, hashlib, json, sys
from datetime import date, timedelta
from pathlib import Path
import pyogrio
from shapely.geometry import shape, mapping
from shapely import make_valid
from pyproj import Geod

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import hilbert  # noqa: E402

PART_BYTES = 1_000_000
GEOD = Geod(ellps='WGS84')
HERE = Path(__file__).resolve().parent.parent
LAYER = 'HydroLAKES_polys_v10_shp/HydroLAKES_polys_v10.shp'
SOURCE_URL = 'https://data.hydrosheds.org/file/hydrolakes/HydroLAKES_polys_v10_shp.zip'
SOURCE_BYTES = 820_295_132
SOURCE_SHA256 = '9ef63498569dd7ccd0b8d8852da026e009a75f42d293f00e483f3b9fcfe8e1f9'
RULE = (f'Lakes ordered along a Hilbert curve (order 16) through each lake\'s interior point over the lakes\' extent, '
        f'then cut into parts of at most {PART_BYTES:,} bytes; a larger lake is a part alone.')


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def area_km2(g):
    return abs(GEOD.geometry_area_perimeter(g)[0]) / 1e6 if not g.is_empty else 0.0


def units_of(level):
    """The level's units, read from its own parts, with their areas as units.csv states them."""
    rows = {r['shapeID']: r for r in csv.DictReader(open(level / 'units.csv', encoding='utf-8'))}
    units = []
    for part in sorted((level / 'parts').glob('p*.geojson')):
        for f in json.load(open(part, encoding='utf-8'))['features']:
            sid = f['properties']['shapeID']
            g = shape(f['geometry'])
            units.append((sid, rows[sid]['shapeName'], float(rows[sid]['area_km2']), g if g.is_valid else make_valid(g)))
    return units


def assign(zip_path, held):
    """Each lake inside the level's units, with its share of each: {Hylak_id: (feature, {shapeID: km2}, geometry)}."""
    level = HERE / held
    units = units_of(level)
    west = min(u[3].bounds[0] for u in units); south = min(u[3].bounds[1] for u in units)
    east = max(u[3].bounds[2] for u in units); north = max(u[3].bounds[3] for u in units)
    # THE LAKES IN THE LEVEL'S BOX, read as published: every column, every coordinate.
    lakes = pyogrio.read_dataframe(f'/vsizip/{zip_path}/{LAYER}', bbox=(west, south, east, north))
    columns = [c for c in lakes.columns if c != 'geometry']
    from shapely.strtree import STRtree
    tree = STRtree([u[3] for u in units])
    found = {}
    for _, row in lakes.iterrows():
        g = row.geometry
        g = g if g.is_valid else make_valid(g)
        shares = {}
        for i in tree.query(g, predicate='intersects'):
            km2 = area_km2(g.intersection(units[i][3]))
            if km2 > 0:
                shares[units[i][0]] = km2
        if shares:
            props = {c: (row[c].item() if hasattr(row[c], 'item') else row[c]) for c in columns}
            found[int(row['Hylak_id'])] = ({'type': 'Feature', 'properties': props, 'geometry': mapping(row.geometry)}, shares, g)
    return units, found, len(lakes)


def write_parts(out, found):
    """The lakes as published, neighbours together, in parts of at most PART_BYTES: {Hylak_id: part} and the files."""
    ids = list(found)
    if ids:
        pts = {i: found[i][2].representative_point() for i in ids}
        xs = [p.x for p in pts.values()]; ys = [p.y for p in pts.values()]
        x0, y0, dx, dy = min(xs), min(ys), (max(xs) - min(xs)) or 1, (max(ys) - min(ys)) or 1
        n = 1 << 16
        ids.sort(key=lambda i: hilbert(n, int((pts[i].x - x0) / dx * (n - 1)), int((pts[i].y - y0) / dy * (n - 1))))
    (out / 'parts').mkdir(parents=True, exist_ok=True)
    for old in (out / 'parts').glob('p*.geojson'):
        old.unlink()
    parts, current, size = [], [], 0
    for i in ids:
        b = len(json.dumps(found[i][0], ensure_ascii=False, separators=(',', ':')).encode()) + 2
        if current and size + b > PART_BYTES:
            parts.append(current); current, size = [], 0
        current.append(i); size += b
    if current:
        parts.append(current)
    files, part_of = [], {}
    for k, members in enumerate(parts, 1):
        name = f'p{k:03d}.geojson'
        path = out / 'parts' / name
        path.write_text('{"type":"FeatureCollection","features":[\n' + ',\n'.join(
            json.dumps(found[i][0], ensure_ascii=False, separators=(',', ':')) for i in members) + '\n]}\n', encoding='utf-8')
        files.append({'file': f'parts/{name}', 'lakes': len(members), 'bytes': path.stat().st_size, 'sha256': sha256(path)})
        for i in members:
            part_of[i] = name
    return part_of, files


def source(recorded):
    return {'name': 'HydroLAKES', 'version': '1.0', 'publisher': 'HydroSHEDS (WWF and McGill University)',
            'citation': 'Messager, M.L., Lehner, B., Grill, G., Nedeva, I., Schmitt, O. (2016): Estimating the volume '
                        'and age of water stored in global lakes using a geo-statistical approach. Nature '
                        'Communications 7: 13603. https://doi.org/10.1038/ncomms13603',
            'url': SOURCE_URL, 'bytes': recorded['bytes'], 'sha256': recorded['sha256'],
            'retrieved': recorded['retrieved'], 'layer': LAYER}


LICENCE = {'stated': 'Creative Commons Attribution 4.0 International (CC BY 4.0)',
           'source': 'HydroLAKES_TechDoc_v10.pdf, section 4.1, in the zip', 'shareAlike': False,
           'request': 'The authors ask users to refrain from redistributing the data in whole in its original '
                      'format on other websites without their written permission. Held here: the lakes in a '
                      'country\'s held levels, as GeoJSON; never the whole database or its shapefile.'}
MINIMUM = 'HydroLAKES maps lakes and reservoirs of 10 ha (0.1 km²) and more; smaller water is not in it.'


def build_country(zip_path, iso3, levels, recorded):
    today = date.today()
    reviewed = {'last': today.isoformat(), 'next_due': (today + timedelta(days=182)).isoformat()}
    built = {held: assign(zip_path, held) for held in levels}
    union = {}
    for _, found, _ in built.values():
        union.update(found)
    country = HERE / iso3 / 'water' / 'hydrolakes'
    part_of, files = write_parts(country, union)
    (country / 'provenance.json').write_text(json.dumps({
        'country': iso3, 'source': source(recorded), 'licence': LICENCE, 'minimum': MINIMUM,
        'lakes': 'Every lake inside a unit of any level listed, once: the union over the levels.',
        'levels': sorted(levels), 'counts': {'lakes': len(union)},
        'parts': {'rule': RULE, 'count': len(files), 'files': files}, 'reviewed': reviewed,
    }, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    for held, (units, found, in_box) in built.items():
        level = HERE / held
        out = level / 'water' / 'hydrolakes'
        out.mkdir(parents=True, exist_ok=True)
        if (out / 'parts').exists():
            for old in (out / 'parts').glob('*'):
                old.unlink()
            (out / 'parts').rmdir()
        per_unit = {u[0]: [0, 0.0] for u in units}
        for _, shares, _ in found.values():
            for sid, km2 in shares.items():
                per_unit[sid][0] += 1; per_unit[sid][1] += km2
        with open(out / 'units.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['shapeID', 'shapeName', 'lakes', 'lake_km2', 'unit_km2', 'lake_share'])
            for sid, nm, ukm2, _ in units:
                c, km2 = per_unit[sid]
                w.writerow([sid, nm, c, f'{km2:.3f}', f'{ukm2:.3f}', f'{km2 / ukm2:.5f}' if ukm2 else ''])
        with open(out / 'lakes.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['Hylak_id', 'Lake_name', 'Lake_type', 'Lake_area', 'part', 'units'])
            for i in sorted(found, key=lambda i: (part_of[i], i)):
                p = found[i][0]['properties']
                w.writerow([i, p.get('Lake_name') or '', p.get('Lake_type'), p.get('Lake_area'), part_of[i],
                            ';'.join(f'{sid}:{km2:.3f}' for sid, km2 in sorted(found[i][1].items()))])
        (out / 'provenance.json').write_text(json.dumps({
            'level': json.load(open(level / 'provenance.json'))['boundaryID'],
            'source': source(recorded), 'licence': LICENCE, 'minimum': MINIMUM,
            'lakesHeldIn': f'{iso3}/water/hydrolakes/parts/, the part named in lakes.csv',
            'assignment': 'A lake is in a unit where their polygons intersect with an area above zero. lake_km2 is the '
                          'geodesic area (WGS84) of each lake\'s intersection with the unit, summed. Lake_area in lakes.csv '
                          'is HydroLAKES\' own figure for the whole lake.',
            'counts': {'units': len(units), 'unitsWithLakes': sum(1 for v in per_unit.values() if v[0]),
                       'lakes': len(found), 'lakesInBox': in_box},
            'reviewed': reviewed,
        }, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        print(f"{held}: {len(found)} lakes in {sum(1 for v in per_unit.values() if v[0])} of {len(units)} units")
    print(f"{iso3}: {len(union)} lakes held once, {len(files)} parts, {sum(f['bytes'] for f in files):,} bytes")


if __name__ == '__main__':
    zip_path = Path(sys.argv[1]).resolve()
    recorded = {'bytes': zip_path.stat().st_size, 'sha256': sha256(zip_path)}
    if recorded['bytes'] != SOURCE_BYTES or recorded['sha256'] != SOURCE_SHA256:
        sys.exit(f'{zip_path.name} is not HydroLAKES_polys_v10_shp.zip as built from: {recorded["bytes"]:,} bytes, '
                 f'sha256 {recorded["sha256"]}; expected {SOURCE_BYTES:,} bytes, sha256 {SOURCE_SHA256}.')
    recorded['retrieved'] = date.fromtimestamp(zip_path.stat().st_mtime).isoformat()
    by_country = {}
    for held in sys.argv[2:]:
        by_country.setdefault(held.split('/')[0], []).append(held)
    for iso3, levels in by_country.items():
        build_country(zip_path, iso3, levels, recorded)
