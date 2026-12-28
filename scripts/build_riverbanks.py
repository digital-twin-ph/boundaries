"""The river areas inside a held level's units, from OpenStreetMap through Geofabrik's free shapefiles.

    python scripts/build_riverbanks.py <Geofabrik <country>-<yymmdd>-free.shp.zip> <ISO3>/<ADM> [...]

Held as the lakes are (build_water.py): <ISO3>/water/osm-riverbanks/ holds the country's river areas once, in parts/;
each level's <ISO3>/<ADM>/water/osm-riverbanks/ holds its units.csv and rivers.csv. In folders of their own, because
OpenStreetMap is ODbL 1.0, share-alike, and is never mixed into another source's files.

Nothing is fetched here. The zip is the dated extract Geofabrik publishes; its size and sha256 are recorded in
provenance.json, with the date in its name and the md5 Geofabrik published beside it.

WHICH POLYGONS. The water areas layer, gis_osm_water_a_free_1, class `riverbank`: the areas of rivers, streams and
canals as mapped (Geofabrik puts a river drawn as an area there). Lakes, reservoirs and wetlands are other classes and
are not held here: lakes come from HydroLAKES. Each polygon as published: OpenStreetMap's id, code, class, name and
coordinates.

WHICH UNITS. A river area belongs to a unit where their polygons intersect with an area above zero. A unit's river_km2 is
the geodesic area (WGS84) of the union of its river areas inside it, so two that overlap count once. river_km2_not_lake
is that less what HydroLAKES already counts as lake in the unit, so a unit's land is unit_km2 − lake_km2 −
river_km2_not_lake, and no water is taken away twice.

WHAT IS NOT IN IT. A river mapped only as a line has no area, and is not here: most small rivers. How much of a country's
rivers is mapped as an area depends on its mappers.
"""
import csv, hashlib, json, re, sys
from datetime import date, timedelta
from pathlib import Path
import pyogrio
from shapely.geometry import shape, mapping
from shapely import make_valid
from shapely.ops import unary_union
from shapely.strtree import STRtree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import hilbert  # noqa: E402
from build_water import area_km2, units_of, sha256, PART_BYTES  # noqa: E402

HERE = Path(__file__).resolve().parent.parent
LAYER = 'gis_osm_water_a_free_1.shp'
CLASS = 'riverbank'
NAME = re.compile(r'^(?P<region>[a-z-]+)-(?P<date>\d{6})-free\.shp\.zip$')
RULE = (f'River areas ordered along a Hilbert curve (order 16) through each one\'s interior point over their extent, '
        f'then cut into parts of at most {PART_BYTES:,} bytes; a larger one is a part alone.')
# WHERE EACH EXTRACT IS PUBLISHED, by its region's name: Geofabrik files a country under its continent, and a country too
# large for one free shapefile under its regions.
PUBLISHED = {'rwanda': 'africa', 'sierra-leone': 'africa', 'congo-democratic-republic': 'africa',
             'south-korea': 'asia', 'sudeste': 'south-america/brazil'}
# AN EXTRACT OF PART OF A COUNTRY covers only some of its units. Geofabrik's Sudeste is four of Brazil's 27 states, so
# a unit elsewhere is not written at all: a unit the river list does not hold has no land figure in Fieldwork, never land
# with its rivers left in. The states as geoBoundaries spells them; a unit of a finer level is covered where its interior
# point lies in one of them.
COVERS = {'sudeste': ('BRA/ADM1', ('Espirito Santo', 'Minas Gerais', 'Rio de Jeneiro', 'Sao Paulo'))}
LICENCE = {'stated': 'Open Data Commons Open Database License 1.0 (ODbL 1.0)', 'shareAlike': True,
           'attribution': '© OpenStreetMap contributors',
           'source': 'https://www.openstreetmap.org/copyright; Geofabrik\'s free shapefiles carry the same licence'}


def lakes_of(iso3):
    """HydroLAKES' lakes held for the country, as one geometry, or None where none are held."""
    parts = sorted((HERE / iso3 / 'water' / 'hydrolakes' / 'parts').glob('p*.geojson'))
    gs = [shape(f['geometry']) for p in parts for f in json.load(open(p, encoding='utf-8'))['features']]
    return unary_union([g if g.is_valid else make_valid(g) for g in gs]) if gs else None


def covers_of(region):
    """What an extract of part of a country covers, in words, for both provenance files; nothing for a whole country."""
    if region not in COVERS:
        return {}
    level, names = COVERS[region]
    return {'covers': f"Only Geofabrik's {region} region: the units of {level} named {', '.join(names)}, and of a finer "
                      "level those whose interior point lies in them. The other units of the country are not listed."}


def covered(region):
    """The area an extract of part of a country covers, as one geometry, or None where it covers the whole country."""
    if region not in COVERS:
        return None
    level, names = COVERS[region]
    held = [u for u in units_of(HERE / level) if u[1] in names]
    if len(held) != len(names):
        sys.exit(f'{region}: {level} holds {sorted(u[1] for u in held)}, not all of {sorted(names)}.')
    return unary_union([u[3] for u in held])


def assign(zip_path, held, region):
    level = HERE / held
    units = units_of(level)
    within = covered(region)
    if within is not None:
        units = [u for u in units if within.contains(u[3].representative_point())]
    box = (min(u[3].bounds[0] for u in units), min(u[3].bounds[1] for u in units),
           max(u[3].bounds[2] for u in units), max(u[3].bounds[3] for u in units))
    areas = pyogrio.read_dataframe(f'/vsizip/{zip_path}/{LAYER}', bbox=box)
    in_box = int((areas['fclass'] == CLASS).sum())
    areas = areas[areas['fclass'] == CLASS]
    columns = [c for c in areas.columns if c != 'geometry']
    tree = STRtree([u[3] for u in units])
    found = {}
    for _, row in areas.iterrows():
        g = row.geometry if row.geometry.is_valid else make_valid(row.geometry)
        inside = [i for i in tree.query(g, predicate='intersects') if area_km2(g.intersection(units[i][3])) > 0]
        if inside:
            props = {c: (row[c].item() if hasattr(row[c], 'item') else row[c]) for c in columns}
            found[str(row['osm_id'])] = ({'type': 'Feature', 'properties': props, 'geometry': mapping(row.geometry)},
                                         [units[i][0] for i in inside], g)
    return units, found, in_box


def write_parts(out, found):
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
        files.append({'file': f'parts/{name}', 'rivers': len(members), 'bytes': path.stat().st_size, 'sha256': sha256(path)})
        for i in members:
            part_of[i] = name
    return part_of, files


def build_country(zip_path, iso3, levels, recorded):
    today = date.today()
    reviewed = {'last': today.isoformat(), 'next_due': (today + timedelta(days=182)).isoformat()}
    built = {held: assign(zip_path, held, recorded['region']) for held in levels}
    union = {}
    for _, found, _ in built.values():
        union.update(found)
    country = HERE / iso3 / 'water' / 'osm-riverbanks'
    part_of, files = write_parts(country, union)
    lakes = lakes_of(iso3)
    source = {'name': 'OpenStreetMap, through Geofabrik\'s free shapefiles', 'publisher': 'Geofabrik GmbH',
              'url': recorded['url'], 'file': zip_path.name, 'extract': recorded['extract'], 'bytes': recorded['bytes'],
              'sha256': recorded['sha256'], 'md5': recorded['md5'], 'retrieved': recorded['retrieved'],
              'layer': LAYER, 'class': CLASS}
    (country / 'provenance.json').write_text(json.dumps({
        'country': iso3, 'source': source, 'licence': LICENCE,
        'rivers': 'Every river area inside a unit of any level listed, once: the union over the levels.',
        'notIn': 'A river mapped only as a line has no area and is not here.',
        **covers_of(recorded['region']),
        'levels': sorted(levels), 'counts': {'rivers': len(union)},
        'parts': {'rule': RULE, 'count': len(files), 'files': files}, 'reviewed': reviewed,
    }, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    for held, (units, found, in_box) in built.items():
        level = HERE / held
        out = level / 'water' / 'osm-riverbanks'
        out.mkdir(parents=True, exist_ok=True)
        lake_km2 = {r['shapeID']: float(r['lake_km2']) for r in csv.DictReader(open(level / 'water' / 'hydrolakes' / 'units.csv', encoding='utf-8'))} \
            if (level / 'water' / 'hydrolakes' / 'units.csv').exists() else {}
        rows = []
        for sid, nm, ukm2, ug in units:
            mine = [found[i][2] for i in found if sid in found[i][1]]
            river = unary_union(mine).intersection(ug) if mine else None
            km2 = area_km2(river) if river is not None else 0.0
            not_lake = area_km2(river.difference(lakes)) if river is not None and lakes is not None else km2
            rows.append([sid, nm, len(mine), f'{km2:.3f}', f'{not_lake:.3f}', f'{ukm2:.3f}', f'{km2 / ukm2:.5f}' if ukm2 else ''])
        with open(out / 'units.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['shapeID', 'shapeName', 'rivers', 'river_km2', 'river_km2_not_lake', 'unit_km2', 'river_share'])
            w.writerows(rows)
        with open(out / 'rivers.csv', 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['osm_id', 'name', 'part', 'units'])
            for i in sorted(found, key=lambda i: (part_of[i], i)):
                w.writerow([i, found[i][0]['properties'].get('name') or '', part_of[i], ';'.join(sorted(found[i][1]))])
        with_rivers = sum(1 for r in rows if r[2])
        (out / 'provenance.json').write_text(json.dumps({
            'level': json.load(open(level / 'provenance.json'))['boundaryID'], 'source': source, 'licence': LICENCE,
            'riversHeldIn': f'{iso3}/water/osm-riverbanks/parts/, the part named in rivers.csv',
            'assignment': 'A river area is in a unit where their polygons intersect with an area above zero. river_km2 is the '
                          'geodesic area (WGS84) of the union of the unit\'s river areas inside it; river_km2_not_lake is '
                          'that less the HydroLAKES lakes held for the country, so a unit\'s land is unit_km2 − lake_km2 − '
                          'river_km2_not_lake.',
            'notIn': 'A river mapped only as a line has no area and is not here.',
            **covers_of(recorded['region']),
            'counts': {'units': len(units), 'unitsWithRivers': with_rivers, 'rivers': len(found), 'riversInBox': in_box},
            'reviewed': reviewed,
        }, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        print(f"{held}: {len(found)} river areas in {with_rivers} of {len(units)} units, "
              f"{sum(float(r[3]) for r in rows):,.1f} km² ({sum(float(r[4]) for r in rows):,.1f} km² not already lake)")
    print(f"{iso3}: {len(union)} river areas held once, {len(files)} parts, {sum(f['bytes'] for f in files):,} bytes")


if __name__ == '__main__':
    zip_path = Path(sys.argv[1]).resolve()
    m = NAME.match(zip_path.name)
    if not m:
        sys.exit(f'{zip_path.name} is not a dated Geofabrik extract, <region>-<yymmdd>-free.shp.zip.')
    md5 = hashlib.md5()
    with open(zip_path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 24), b''):
            md5.update(block)
    md5 = md5.hexdigest()
    sums = {line.split()[1]: line.split()[0] for line in open(zip_path.parent / 'MD5SUMS') if line.strip()}
    if sums.get(zip_path.name) != md5:
        sys.exit(f'{zip_path.name}: md5 {md5} is not the one Geofabrik published, {sums.get(zip_path.name)}.')
    if m['region'] not in PUBLISHED:
        sys.exit(f'{m["region"]}: where Geofabrik publishes it is not known here; add it to PUBLISHED.')
    d = m['date']
    recorded = {'bytes': zip_path.stat().st_size, 'sha256': sha256(zip_path), 'md5': md5,
                'extract': f'20{d[:2]}-{d[2:4]}-{d[4:]}',
                'retrieved': date.fromtimestamp(zip_path.stat().st_mtime).isoformat(),
                'region': m['region'],
                'url': f'https://download.geofabrik.de/{PUBLISHED[m["region"]]}/{m["region"]}/{zip_path.name}'}
    by_country = {}
    for held in sys.argv[2:]:
        by_country.setdefault(held.split('/')[0], []).append(held)
    for iso3, levels in by_country.items():
        build_country(zip_path, iso3, levels, recorded)
