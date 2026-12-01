"""Build the world's countries (ADM0) from geoBoundaries' simplified files, one level per licence kind.

    python scripts/build_world.py <saved-copies folder>

geoBoundaries publishes no single world file under one licence: each country's ADM0 has its own. So the 233 countries
are held as two levels, never mixed: ALL/ADM0 (no share-alike terms) and ALL/ADM0-share-alike (ODbL or CC BY-SA).
Each country's feature is geoBoundaries' simplified feature, unchanged; the simplification is theirs.

As build.py: nothing is fetched, a file whose sha256 differs from RECORDED.json is refused, parts group neighbours.
"""
import csv, hashlib, json, sys
from datetime import date, timedelta
from pathlib import Path
from shapely.geometry import shape
from build import GEOD, PART_BYTES, RULE, hilbert, vertices, dump, HERE

API_KEY = 'geoboundaries/api/gbOpen/ALL/ADM0.json'
SHARE_ALIKE = ('odbl', 'open database', 'sharealike', 'share-alike', 'share alike', 'cc by-sa', 'cc-by-sa')


def share_alike(licence):
    return any(t in (licence or '').lower() for t in SHARE_ALIKE)


def build(saved):
    index = json.loads((saved / 'RECORDED.json').read_text())['copies']
    meta = json.loads((saved / API_KEY).read_text())
    if hashlib.sha256((saved / API_KEY).read_bytes()).hexdigest() != index[API_KEY]['sha256']:
        raise SystemExit(f'{API_KEY}: sha256 differs from RECORDED.json')
    levels = {'ADM0': [], 'ADM0-share-alike': []}
    for m in meta:
        key = 'geoboundaries/files/' + m['simplifiedGeometryGeoJSON'].split('/data/', 1)[1]
        raw = (saved / key).read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        if sha != index[key]['sha256']:
            raise SystemExit(f'{key}: sha256 differs from RECORDED.json')
        features = json.loads(raw)['features']
        if len(features) != 1:
            raise SystemExit(f'{key}: {len(features)} features, one expected')
        levels['ADM0-share-alike' if share_alike(m['boundaryLicense']) else 'ADM0'].append(
            dict(meta=m, f=features[0], source={'url': index[key]['url'], 'bytes': len(raw), 'sha256': sha,
                                                'retrieved': index[key]['recorded'][:10]}))
    for name, countries in levels.items():
        write(name, countries, index[API_KEY]['url'])


def write(name, countries, described_at):
    rows = []
    for c in countries:
        g = shape(c['f']['geometry'])
        p = g.representative_point()
        rows.append(dict(c, point=(p.x, p.y), bounds=g.bounds, area=abs(GEOD.geometry_area_perimeter(g)[0]) / 1e6,
                         vertices=vertices(c['f']['geometry']), bytes=len(dump(c['f']).encode())))
    n = 1 << 16
    for r in rows:  # the whole world as the extent, so both levels share one curve
        x = int((r['point'][0] + 180) / 360 * (n - 1)); y = int((r['point'][1] + 90) / 180 * (n - 1))
        r['key'] = hilbert(n, x, y)
    rows.sort(key=lambda r: (r['key'], r['meta']['boundaryISO']))
    parts, current, size = [], [], 0
    for r in rows:
        if current and size + r['bytes'] > PART_BYTES:
            parts.append(current); current, size = [], 0
        current.append(r); size += r['bytes']
    if current:
        parts.append(current)

    out = HERE / 'ALL' / name
    if (out / 'parts').exists():
        for old in (out / 'parts').glob('*.geojson'):
            old.unlink()
    (out / 'parts').mkdir(parents=True, exist_ok=True)
    level_meta = sorted((r['meta'] for r in rows), key=lambda m: m['boundaryISO'])
    (out / 'level.json').write_text(json.dumps(level_meta, indent=1, ensure_ascii=False) + '\n')
    part_files = []
    for i, part in enumerate(parts, 1):
        file = f'p{i:03d}.geojson'
        body = '{"type":"FeatureCollection","features":[\n' + ',\n'.join(dump(r['f']) for r in part) + '\n]}\n'
        (out / 'parts' / file).write_text(body)
        part_files.append({'file': f'parts/{file}', 'units': len(part), 'bytes': len(body.encode()),
                           'sha256': hashlib.sha256(body.encode()).hexdigest()})
        for r in part:
            r['part'] = file

    with open(out / 'units.csv', 'w', newline='') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(['shapeID', 'shapeName', 'shapeISO', 'part', 'point_lon', 'point_lat', 'west', 'south', 'east',
                    'north', 'area_km2', 'vertices', 'bytes', 'boundaryID', 'licence', 'drawnBy'])
        for r in rows:
            p = r['f']['properties']; b = r['bounds']; m = r['meta']
            w.writerow([p['shapeID'], p['shapeName'], p.get('shapeISO', ''), r['part'],
                        f'{r["point"][0]:.5f}', f'{r["point"][1]:.5f}', *(f'{v:.5f}' for v in b),
                        f'{r["area"]:.3f}', r['vertices'], r['bytes'], m['boundaryID'], m['boundaryLicense'],
                        m.get('boundarySource')])
    with open(out / 'sources.csv', 'w', newline='') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(['boundaryISO', 'boundaryID', 'licence', 'licenceSource', 'drawnBy', 'yearRepresented',
                    'buildDate', 'url', 'bytes', 'sha256', 'retrieved'])
        for r in sorted(rows, key=lambda r: r['meta']['boundaryISO']):
            m, s = r['meta'], r['source']
            w.writerow([m['boundaryISO'], m['boundaryID'], m['boundaryLicense'], m.get('licenseSource'),
                        m.get('boundarySource'), str(m.get('boundaryYearRepresented', '')).removesuffix('.0'),
                        m.get('buildDate'), s['url'], s['bytes'], s['sha256'], s['retrieved']])

    today = date.today()
    licences = {}
    for r in rows:
        licences[r['meta']['boundaryLicense']] = licences.get(r['meta']['boundaryLicense'], 0) + 1
    provenance = {
        'level': f'ALL/{name}', 'name': 'Countries of the world, simplified',
        'licence': {'stated': 'each country its own: see sources.csv', 'countries by licence': licences,
                    'shareAlike': name.endswith('share-alike')},
        'release': {'service': 'geoBoundaries', 'set': 'gbOpen', 'describedAt': described_at,
                    'buildDates': sorted({r['meta']['buildDate'] for r in rows}),
                    'geometry': "geoBoundaries' simplified file for each country (simplifiedGeometryGeoJSON), unchanged"},
        'source': {'files': len(rows), 'bytes': sum(r['source']['bytes'] for r in rows),
                   'each': 'sources.csv: URL, bytes, sha256 and date retrieved of each country\'s file'},
        'parts': {'rule': RULE.replace("over the level's extent", 'over the whole world'), 'count': len(parts),
                  'files': part_files},
        'checked': {'units in the files': len(rows), 'units in the parts': sum(p['units'] for p in part_files),
                    'one feature a file': True},
        'reviewed': {'last': today.isoformat(), 'next_due': (today + timedelta(days=182)).isoformat()},
    }
    (out / 'provenance.json').write_text(json.dumps(provenance, indent=2, ensure_ascii=False) + '\n')
    print(f'ALL/{name}: {len(rows)} countries, {len(parts)} parts, largest {max(p["bytes"] for p in part_files):,} bytes')


if __name__ == '__main__':
    build(Path(sys.argv[1]))
