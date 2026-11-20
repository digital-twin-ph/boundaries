"""Build one geoBoundaries level into <ISO3>/<ADM>/: level.json, units.csv, parts/, provenance.json.

    python scripts/build.py <saved-copies folder> <ISO3>/<ADM> [...]

The saved-copies folder holds geoBoundaries' answers as they were downloaded (its RECORDED.json lists each with its
URL, size and sha256). Nothing is fetched here. The shapes are not changed: each part is a FeatureCollection of the
level's own features, properties and coordinates as geoBoundaries published them.

PARTS GROUP NEIGHBOURS. Units are ordered along a Hilbert curve through each unit's interior point, then cut into
parts of at most PART_BYTES (a unit larger than that is a part alone). Grouping by province would need the ADM1
level, which can come from another source under another licence: the DRC's ADM1 is ODbL from OpenStreetMap and its
ADM2 CC BY 3.0 IGO from OCHA.
"""
import csv, hashlib, json, sys
from datetime import date, timedelta
from pathlib import Path
from shapely.geometry import shape
from pyproj import Geod

PART_BYTES = 1_000_000
GEOD = Geod(ellps='WGS84')
HERE = Path(__file__).resolve().parent.parent
RULE = (f'Units ordered along a Hilbert curve (order 16) through each unit\'s interior point over the level\'s extent, '
        f'then cut into parts of at most {PART_BYTES:,} bytes; a larger unit is a part alone.')


def hilbert(n, x, y):
    d, s = 0, n // 2
    while s > 0:
        rx, ry = int((x & s) > 0), int((y & s) > 0)
        d += s * s * ((3 * rx) ^ ry)
        if ry == 0:
            if rx == 1:
                x, y = n - 1 - x, n - 1 - y
            x, y = y, x
        s //= 2
    return d


def vertices(g):
    return sum(len(r) for poly in g['coordinates'] for r in poly) if g['type'] == 'MultiPolygon' \
        else sum(len(r) for r in g['coordinates'])


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':'))


def build(saved, level):
    iso, adm = level.split('/')
    index = json.loads((saved / 'RECORDED.json').read_text())['copies']
    meta_path = f'geoboundaries/api/gbOpen/{iso}/{adm}.json'
    meta_raw = (saved / meta_path).read_text()
    meta = json.loads(meta_raw)
    meta = meta[0] if isinstance(meta, list) else meta
    file_key = next(k for k in index if k.startswith('geoboundaries/files/') and k.endswith(f'/{iso}/{adm}/geoBoundaries-{iso}-{adm}.geojson'))
    raw = (saved / file_key).read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if sha != index[file_key]['sha256']:
        raise SystemExit(f'{file_key}: sha256 differs from RECORDED.json')
    features = json.loads(raw)['features']

    rows = []
    for f in features:
        g = shape(f['geometry'])
        p = g.representative_point()
        area = abs(GEOD.geometry_area_perimeter(g)[0]) / 1e6
        rows.append(dict(f=f, point=(p.x, p.y), bounds=g.bounds, area=area,
                         vertices=vertices(f['geometry']), bytes=len(dump(f).encode())))
    west = min(r['bounds'][0] for r in rows); south = min(r['bounds'][1] for r in rows)
    east = max(r['bounds'][2] for r in rows); north = max(r['bounds'][3] for r in rows)
    n = 1 << 16
    for r in rows:
        x = int((r['point'][0] - west) / ((east - west) or 1) * (n - 1))
        y = int((r['point'][1] - south) / ((north - south) or 1) * (n - 1))
        r['key'] = hilbert(n, x, y)
    rows.sort(key=lambda r: (r['key'], r['f']['properties']['shapeID']))

    parts, current, size = [], [], 0
    for r in rows:
        if current and size + r['bytes'] > PART_BYTES:
            parts.append(current); current, size = [], 0
        current.append(r); size += r['bytes']
    if current:
        parts.append(current)

    out = HERE / iso / adm
    if (out / 'parts').exists():
        for old in (out / 'parts').glob('*.geojson'):
            old.unlink()
    (out / 'parts').mkdir(parents=True, exist_ok=True)
    (out / 'level.json').write_text(meta_raw)
    width = max(3, len(str(len(parts))))
    part_files = []
    for i, part in enumerate(parts, 1):
        name = f'p{i:0{width}d}.geojson'
        body = '{"type":"FeatureCollection","features":[\n' + ',\n'.join(dump(r['f']) for r in part) + '\n]}\n'
        (out / 'parts' / name).write_text(body)
        part_files.append({'file': f'parts/{name}', 'units': len(part), 'bytes': len(body.encode()),
                           'sha256': hashlib.sha256(body.encode()).hexdigest()})
        for r in part:
            r['part'] = name

    with open(out / 'units.csv', 'w', newline='') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(['shapeID', 'shapeName', 'shapeISO', 'part', 'point_lon', 'point_lat',
                    'west', 'south', 'east', 'north', 'area_km2', 'vertices', 'bytes'])
        for r in rows:
            p = r['f']['properties']; b = r['bounds']
            w.writerow([p['shapeID'], p['shapeName'], p.get('shapeISO', ''), r['part'],
                        f'{r["point"][0]:.5f}', f'{r["point"][1]:.5f}',
                        *(f'{v:.5f}' for v in b), f'{r["area"]:.3f}', r['vertices'], r['bytes']])

    today = date.today()
    units = int(meta.get('admUnitCount') or 0)
    provenance = {
        'boundaryID': meta['boundaryID'], 'iso3': iso, 'level': adm,
        'name': meta.get('boundaryName'), 'canonical': meta.get('boundaryCanonical'),
        'yearRepresented': str(meta.get('boundaryYearRepresented', '')).removesuffix('.0'),
        'licence': {'stated': meta.get('boundaryLicense'), 'source': meta.get('licenseSource'),
                    'shareAlike': any(t in (meta.get('boundaryLicense') or '').lower()
                                      for t in ('odbl', 'open database', 'share', 'cc by-sa', 'cc-by-sa'))},
        'drawnBy': meta.get('boundarySource'), 'drawnByURL': meta.get('boundarySourceURL'),
        'release': {'service': 'geoBoundaries', 'set': 'gbOpen', 'buildDate': meta.get('buildDate'),
                    'sourceDataUpdateDate': meta.get('sourceDataUpdateDate'),
                    'describedAt': index[meta_path]['url']},
        'source': {'url': index[file_key]['url'], 'documentedURL': meta.get('gjDownloadURL'),
                   'bytes': len(raw), 'sha256': sha, 'retrieved': index[file_key]['recorded'][:10]},
        'parts': {'rule': RULE, 'count': len(parts), 'files': part_files},
        'checked': {'units in the file': len(features), 'admUnitCount stated': units,
                    'match': len(features) == units,
                    'units in the parts': sum(p['units'] for p in part_files)},
        'reviewed': {'last': today.isoformat(), 'next_due': (today + timedelta(days=182)).isoformat()},
    }
    (out / 'provenance.json').write_text(json.dumps(provenance, indent=2, ensure_ascii=False) + '\n')
    print(f'{level} {meta["boundaryID"]}: {len(features)} units (stated {units}), {len(parts)} parts, '
          f'largest {max(p["bytes"] for p in part_files):,} bytes, {provenance["licence"]["stated"]}')


if __name__ == '__main__':
    saved = Path(sys.argv[1])
    for level in sys.argv[2:]:
        build(saved, level)
