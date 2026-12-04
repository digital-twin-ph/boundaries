"""Build the world's countries for a world map from Natural Earth's 1:50m countries, into ALL/ADM0-natural-earth-50m/.

    python scripts/build_natural_earth.py <ne_50m_admin_0_countries.geojson>

Natural Earth draws its countries for maps at 1:50 million: generalised, with borders as they stand on the ground, drawn
as a cartographic choice. They are held here to be drawn, and joined to a table by country code, on a world map, and
never to measure from: Fieldwork refuses them to any step that measures or places points (Fieldwork's experiment 52,
narrowed by the practitioner on 2026-12-04). geoBoundaries' ALL/ADM0 stays for that.

Nothing is fetched here. The file must be release 5.1.2's, by its sha256. Each feature is Natural Earth's, properties and
coordinates unchanged, but for three changes the practitioner chose on 2026-12-04 so that every country an author's
institution names has a unit to join to:

- France's overseas departments (French Guiana, Guadeloupe, Martinique, Mayotte, Réunion), which Natural Earth draws as
  pieces of France, are split off as units of their own. The pieces are Natural Earth's, moved and not redrawn.
- Gibraltar, too small for Natural Earth to draw at 1:50m, is taken from geoBoundaries' world countries held here
  (ALL/ADM0), under its own licence, CC BY 4.0.
- Kosovo, which Natural Earth draws with no code (-99), is given XKX, the code geoBoundaries gives it, in level.json's
  `codes`; its feature is left as Natural Earth's.

The parts group neighbours along a Hilbert curve, as build.py's do.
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
NOTED = ('Public domain (Natural Earth), but Gibraltar, from geoBoundaries under CC BY 4.0: credit geoBoundaries and '
         'the source it names. See provenance.json.')

# France's pieces, each wholly inside its box (west, south, east, north), and how many pieces each department has.
SPLIT_FROM = 'FRA'
SPLIT = [('GUF', 'French Guiana', (-55, 1, -51, 6), 1), ('GLP', 'Guadeloupe', (-62, 15.8, -61, 16.6), 3),
         ('MTQ', 'Martinique', (-61.3, 14.3, -60.7, 15), 1), ('REU', 'Réunion', (55, -21.5, 56, -20.8), 1),
         ('MYT', 'Mayotte', (45, -13.1, 45.3, -12.6), 1)]
# A unit Natural Earth does not draw at this scale, from a level held here: its code, and the level.
BORROWED = [('GIB', 'ALL/ADM0')]
# A code for a unit Natural Earth draws with none: its ADM0_A3, and the code geoBoundaries gives it.
CODES = {'KOS': 'XKX'}


def inside(ring, box):
    return all(box[0] <= x <= box[2] and box[1] <= y <= box[3] for x, y in ring)


def split(features):
    """France's overseas pieces as units of their own; France keeps the rest of its pieces and its properties."""
    france = next(f for f in features if f['properties'][FIELDS['id']] == SPLIT_FROM)
    pieces, kept = {code: [] for code, *_ in SPLIT}, []
    for polygon in france['geometry']['coordinates']:
        owner = [code for code, _, box, _ in SPLIT if inside(polygon[0], box)]
        if len(owner) > 1:
            raise SystemExit(f'a piece of {SPLIT_FROM} is in more than one box: {owner}')
        (pieces[owner[0]] if owner else kept).append(polygon)
    for code, name, _, count in SPLIT:
        if len(pieces[code]) != count:
            raise SystemExit(f'{name}: {len(pieces[code])} pieces of {SPLIT_FROM} found, {count} expected')
    france['geometry'] = {'type': 'MultiPolygon', 'coordinates': kept}
    return [{'type': 'Feature', 'properties': {FIELDS['id']: code, FIELDS['name']: name, FIELDS['code']: code,
                                               'SPLIT_FROM': SPLIT_FROM},
             'geometry': {'type': 'MultiPolygon', 'coordinates': pieces[code]} if count > 1
             else {'type': 'Polygon', 'coordinates': pieces[code][0]}}
            for code, name, _, count in SPLIT]


def borrowed():
    """Each borrowed unit's feature, with where it came from, read from the level held here and its sources.csv."""
    out = []
    for code, level in BORROWED:
        with open(HERE / level / 'units.csv') as fh:
            unit = next(u for u in csv.DictReader(fh) if u['shapeISO'] == code)
        with open(HERE / level / 'sources.csv') as fh:
            source = next(r for r in csv.DictReader(fh) if r['boundaryISO'] == code)
        part = json.loads((HERE / level / 'parts' / unit['part']).read_text())
        feature = next(f for f in part['features'] if f['properties'].get('shapeISO') == code)
        out.append(({'type': 'Feature', 'properties': {FIELDS['id']: code, FIELDS['name']: unit['shapeName'],
                                                       FIELDS['code']: code, 'FROM': f'{level} {source["boundaryID"]}'},
                     'geometry': feature['geometry']},
                    {'licence': source['licence'], 'drawnBy': 'geoBoundaries', 'level': level,
                     'boundaryID': source['boundaryID'], 'url': source['url'], 'sha256': source['sha256'],
                     'licenceSource': source['licenceSource'], 'part': unit['part']}))
    return out


def build(path):
    raw = path.read_bytes()
    if len(raw) != SOURCE['bytes'] or hashlib.sha256(raw).hexdigest() != SOURCE['sha256']:
        raise SystemExit(f'{path}: not release {SOURCE["version"]}\'s file (its size or sha256 differs)')
    features = json.loads(raw)['features']
    unchanged = len(features)
    features += split(features)
    lent = borrowed()
    features += [f for f, _ in lent]
    whence = {f['properties'][FIELDS['id']]: w for f, w in lent}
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
    level = dict(SOURCE, name="The world's countries, for a world map", units=len(rows), licence=NOTED, fields=FIELDS,
                 codes=CODES,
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
            p = r['f']['properties']; b = r['bounds']; i = p[FIELDS['id']]
            code = CODES.get(i, p.get(FIELDS['code'], ''))
            w.writerow([i, p[FIELDS['name']], '' if code == FIELDS['noCode'] else code, r['part'],
                        f'{r["point"][0]:.5f}', f'{r["point"][1]:.5f}', *(f'{v:.5f}' for v in b),
                        f'{r["area"]:.3f}', r['vertices'], r['bytes'], f'ALL/{NAME}',
                        whence[i]['licence'] if i in whence else LICENCE,
                        whence[i]['drawnBy'] if i in whence else 'Natural Earth'])

    today = date.today()
    provenance = {
        'level': f'ALL/{NAME}', 'name': "The world's countries, for a world map",
        'licence': {'stated': NOTED, 'shareAlike': False,
                    'units by licence': {LICENCE: len(rows) - len(whence),
                                         **{w['licence']: sum(1 for x in whence.values() if x['licence'] == w['licence'])
                                            for w in whence.values()}}},
        'release': {'service': 'Natural Earth', 'version': SOURCE['version'], 'scale': SOURCE['scale'],
                    'geometry': "Natural Earth's features, unchanged, but for the changes below"},
        'changes': {
            'decided': 'The practitioner, 2026-12-04: Natural Earth with changes, so that every country an author\'s '
                       'institution names has a unit to join to.',
            'split from France': {code: f'{count} piece{"s" if count > 1 else ""} of {SPLIT_FROM}, wholly inside '
                                        f'{list(box)} (west, south, east, north), moved and not redrawn'
                                  for code, _, box, count in SPLIT},
            'borrowed': {i: {k: w[k] for k in ('level', 'boundaryID', 'licence', 'licenceSource', 'url', 'sha256', 'part')}
                         | {'scale': "geoBoundaries' simplified outline, finer than 1:50m"} for i, w in whence.items()},
            'codes': {i: f'{c}, the code geoBoundaries gives it; Natural Earth gives none' for i, c in CODES.items()},
        },
        'use': level['use'],
        'source': {k: SOURCE[k] for k in ('url', 'bytes', 'sha256', 'retrieved')},
        'parts': {'rule': RULE.replace("over the level's extent", 'over the whole world'), 'count': len(parts),
                  'files': part_files},
        'checked': {'units in the file': unchanged, 'units split off': len(SPLIT), 'units borrowed': len(whence),
                    'units in the parts': sum(p['units'] for p in part_files),
                    f'{FIELDS["id"]} unique': True,
                    'units with no code': sorted(r['f']['properties'][FIELDS['name']] for r in rows
                                                 if r['f']['properties'].get(FIELDS['code']) == FIELDS['noCode']
                                                 and r['f']['properties'][FIELDS['id']] not in CODES)},
        'reviewed': {'last': today.isoformat(), 'next_due': (today + timedelta(days=182)).isoformat()},
    }
    (out / 'provenance.json').write_text(json.dumps(provenance, indent=2, ensure_ascii=False) + '\n')
    print(f'ALL/{NAME}: {len(rows)} countries, {len(parts)} parts, largest {max(p["bytes"] for p in part_files):,} bytes')


if __name__ == '__main__':
    build(Path(sys.argv[1]))
