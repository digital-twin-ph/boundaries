"""Build the world's countries for a world map from Natural Earth's 1:50m countries, into ALL/ADM0-natural-earth-50m/.

    python scripts/build_natural_earth.py <ne_50m_admin_0_countries.geojson>

Natural Earth draws its countries for maps at 1:50 million: generalised, with borders as they stand on the ground, drawn
as a cartographic choice. They are held here to be drawn, and joined to a table by country code, on a world map, and
never to measure from: Fieldwork refuses them to any step that measures or places points (Fieldwork's experiment 52,
narrowed by the practitioner on 2026-12-04). geoBoundaries' ALL/ADM0 stays for that.

Nothing is fetched here. The file must be release 5.1.2's, by its sha256. Each feature is Natural Earth's, properties and
coordinates unchanged; the parts group neighbours along a Hilbert curve, as build.py's do.
"""
import csv, hashlib, json, sys
from datetime import date, timedelta
from pathlib import Path
from shapely.geometry import shape
from build import GEOD, PART_BYTES, RULE, hilbert, vertices, dump, HERE

NAME = 'ADM0-natural-earth-50m'
SOURCE = {
    'service': 'Natural Earth', 'scale': '1:50m', 'version': '5.1.2',
    'repository': 'https://github.com/nvkelso/natural-earth-vector',
    'file': 'geojson/ne_50m_admin_0_countries.geojson',
    'url': 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_50m_admin_0_countries.geojson',
    'bytes': 3083490, 'sha256': '3e458fc036ad0a66411f2c1e6cac49c5d7bfb81cb1123bc513b22511a2b7fdeb', 'retrieved': '2026-12-04',
}
# Which of Natural Earth's own properties name a unit. ISO_A3_EH, not ISO_A3, which is -99 for France and Norway; -99 is
# Natural Earth's word for no code (Somaliland, Kosovo, Northern Cyprus, the Siachen Glacier), and a unit with it has none.
FIELDS = {'id': 'ADM0_A3', 'name': 'NAME', 'code': 'ISO_A3_EH', 'noCode': '-99'}
LICENCE = 'Public domain. Natural Earth states no restrictions on use.'


def build(path):
    raw = path.read_bytes()
    if len(raw) != SOURCE['bytes'] or hashlib.sha256(raw).hexdigest() != SOURCE['sha256']:
        raise SystemExit(f'{path}: not release {SOURCE["version"]}\'s file (its size or sha256 differs)')
    features = json.loads(raw)['features']
    ids = [f['properties'][FIELDS['id']] for f in features]
    if len(set(ids)) != len(ids):
        raise SystemExit(f'{FIELDS["id"]} repeats, so it cannot name a unit')
    rows = []
    for f in features:
        g = shape(f['geometry'])
        p = g.representative_point()
        rows.append(dict(f=f, point=(p.x, p.y), bounds=g.bounds, area=abs(GEOD.geometry_area_perimeter(g)[0]) / 1e6,
                         vertices=vertices(f['geometry']), bytes=len(dump(f).encode())))
    n = 1 << 16
    for r in rows:
        x = int((r['point'][0] + 180) / 360 * (n - 1)); y = int((r['point'][1] + 90) / 180 * (n - 1))
        r['key'] = hilbert(n, x, y)
    rows.sort(key=lambda r: (r['key'], r['f']['properties'][FIELDS['id']]))
    parts, current, size = [], [], 0
    for r in rows:
        if current and size + r['bytes'] > PART_BYTES:
            parts.append(current); current, size = [], 0
        current.append(r); size += r['bytes']
    if current:
        parts.append(current)

    out = HERE / 'ALL' / NAME
    if (out / 'parts').exists():
        for old in (out / 'parts').glob('*.geojson'):
            old.unlink()
    (out / 'parts').mkdir(parents=True, exist_ok=True)
    level = dict(SOURCE, name="The world's countries, for a world map", units=len(rows), licence=LICENCE, fields=FIELDS,
                 use='Drawn, and joined to a table by country code, on a world map. Never measured from.')
    (out / 'level.json').write_text(json.dumps(level, indent=1, ensure_ascii=False) + '\n')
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
            p = r['f']['properties']; b = r['bounds']
            code = p.get(FIELDS['code'], '')
            w.writerow([p[FIELDS['id']], p[FIELDS['name']], '' if code == FIELDS['noCode'] else code, r['part'],
                        f'{r["point"][0]:.5f}', f'{r["point"][1]:.5f}', *(f'{v:.5f}' for v in b),
                        f'{r["area"]:.3f}', r['vertices'], r['bytes'], f'ALL/{NAME}', LICENCE, 'Natural Earth'])

    today = date.today()
    provenance = {
        'level': f'ALL/{NAME}', 'name': "The world's countries, for a world map",
        'licence': {'stated': LICENCE, 'shareAlike': False},
        'release': {'service': 'Natural Earth', 'version': SOURCE['version'], 'scale': SOURCE['scale'],
                    'geometry': "Natural Earth's features, unchanged"},
        'use': level['use'],
        'source': {k: SOURCE[k] for k in ('url', 'bytes', 'sha256', 'retrieved')},
        'parts': {'rule': RULE.replace("over the level's extent", 'over the whole world'), 'count': len(parts),
                  'files': part_files},
        'checked': {'units in the file': len(features), 'units in the parts': sum(p['units'] for p in part_files),
                    f'{FIELDS["id"]} unique': True,
                    'units with no code': sorted(r['f']['properties'][FIELDS['name']] for r in rows
                                                 if r['f']['properties'].get(FIELDS['code']) == FIELDS['noCode'])},
        'reviewed': {'last': today.isoformat(), 'next_due': (today + timedelta(days=182)).isoformat()},
    }
    (out / 'provenance.json').write_text(json.dumps(provenance, indent=2, ensure_ascii=False) + '\n')
    print(f'ALL/{NAME}: {len(rows)} countries, {len(parts)} parts, largest {max(p["bytes"] for p in part_files):,} bytes')


if __name__ == '__main__':
    build(Path(sys.argv[1]))
