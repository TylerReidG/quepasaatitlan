#!/usr/bin/env python3
"""Qué Pasa: writes one place's card (place.json) into the app.

    python3 -I tools/place.py [APP_DIR] [--card OTHER/place.json] [--check]

The app (index.html) is the same for every place. Everything that belongs to one place (its towns, web address, clock,
money, map, WhatsApp group, the few texts that name it) lives in place.json. This tool copies the card into the app:
  - the line `const PLACE=/*PLACE*/{...}/*END*/;` in the script (everything in the card except "ops");
  - the page title and description in the head;
  - the texts between <!--P:key--> and <!--/P--> in the page (the line under the name, the "Add your event" lines);
  - manifest.webmanifest (the name of the home-screen app).
With --check it changes nothing and exits 1 when the app does not match the card, or when a town's name or the place's
web address is written anywhere in the app outside those spots. tools/save.py runs the check before every save.
"""
import html, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_card(path=None):
    """The checked card. path: a place.json, or a folder that holds one; with nothing given, the one beside the app."""
    path = path or ROOT
    if os.path.isdir(path):
        here = os.path.join(path, 'place.json')
        path = here if os.path.exists(here) else os.path.join(ROOT, 'place.json')
    with open(path, encoding='utf-8') as f:
        c = json.load(f)
    need = lambda ok, why: ok or sys.exit('place.json: ' + why)
    need(re.fullmatch(r'[a-z0-9-]{2,40}', str(c.get('slug', ''))), 'slug must be lower-case letters, digits and hyphens')
    need(re.fullmatch(r'[a-z0-9-]+(\.[a-z0-9-]+)+', str(c.get('domain', ''))), 'domain must be a bare web address such as quepasaatitlan.com')
    need(isinstance(c.get('towns'), list) and 1 <= len(c['towns']) <= 8, 'towns must list 1 to 8 towns')
    for t in c['towns']:
        need(isinstance(t, dict) and str(t.get('name', '')).strip() and str(t.get('full', '')).strip(), 'every town needs a name and a full name')
        need(re.fullmatch(r'[a-z0-9 ]{3,40}', str(t.get('match', ''))), 'every town needs "match": the start of its name in plain lower-case letters')
        m = t.get('map')
        need(isinstance(m, list) and len(m) == 3 and all(isinstance(x, (int, float)) for x in m) and abs(m[0]) <= 90 and abs(m[1]) <= 180, 'every town needs "map": [latitude, longitude, zoom]')
    for k in ('title', 'description', 'region', 'tz', 'phone_example'):
        need(isinstance(c.get(k), str) and c[k].strip(), k + ' is missing')
    need(isinstance(c.get('utc_offset_hours'), (int, float)) and -12 <= c['utc_offset_hours'] <= 14, 'utc_offset_hours must be a number (Guatemala is -6)')
    cur = c.get('currency') or {}
    need(all(isinstance(cur.get(k), str) and cur[k] for k in ('symbol', 'name', 'find')), 'currency needs symbol, name and find')
    try:
        re.compile(cur['find'])
    except re.error:
        need(False, 'currency.find is not a valid pattern')
    for k in ('tagline',):
        need(isinstance(c.get(k), dict) and c[k].get('en') and c[k].get('es'), k + ' needs "en" and "es"')
    g = c.get('group') or {}
    need(isinstance(g.get('name'), str) and g['name'] and isinstance(g.get('lead'), dict) and g['lead'].get('en') and g['lead'].get('es'), 'group needs name and lead (en, es)')
    for p in c.get('phrases', []):
        need(isinstance(p, list) and len(p) == 3 and all(isinstance(x, str) for x in p) and re.fullmatch(r'[gimsu]*', p[1]), 'each phrase is [pattern, flags, Spanish]')
    return c


def static_texts(c):
    """The texts that are written straight into the page, in English. The app adds their Spanish from the card."""
    return {'tagline': c['tagline']['en'], 'add_lead': c['group']['lead']['en'],
            'group_line': 'Share it in the WhatsApp group "' + c['group']['name'] + '"',
            'price_label': 'Price in ' + c['currency']['name']}


def stamp(s, c):
    pub = {k: v for k, v in c.items() if k != 'ops'}
    block = json.dumps(pub, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    s, n = re.subn(r'const PLACE=/\*PLACE\*/.*?/\*END\*/;', lambda m: 'const PLACE=/*PLACE*/' + block + '/*END*/;', s, flags=re.S)
    assert n == 1, 'the app must hold exactly one PLACE line'
    s, n = re.subn(r'<title>[^<]*</title>', lambda m: '<title>' + html.escape(c['title'], quote=False) + '</title>', s, count=1)
    assert n == 1
    s, n = re.subn(r'<meta name="description" content="[^"]*">', lambda m: '<meta name="description" content="' + html.escape(c['description']) + '">', s, count=1)
    assert n == 1
    for key, text in static_texts(c).items():
        s, n = re.subn(r'<!--P:' + key + r'-->.*?<!--/P-->', lambda m: '<!--P:' + key + '-->' + html.escape(text, quote=False) + '<!--/P-->', s, flags=re.S)
        assert n == 1, 'the page must hold exactly one <!--P:' + key + '--> spot'
    return s


def stamp_venues(s, c):
    """The venue master list page names the towns in one spot."""
    names = [t['full'] for t in c['towns']]
    towns = names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' and ' + names[-1]
    return re.sub(r'<!--P:venue_towns-->.*?<!--/P-->', lambda m: '<!--P:venue_towns-->' + html.escape(towns, quote=False) + '<!--/P-->', s, flags=re.S)


def leftovers(s, c):
    """Words of this place that are written in the app outside the card's own spots."""
    t = re.sub(r'const PLACE=/\*PLACE\*/.*?/\*END\*/;', '', s, flags=re.S)
    t = re.sub(r'<!--P:[a-z_]+-->.*?<!--/P-->', '', t, flags=re.S)
    t = re.sub(r'<title>[^<]*</title>|<meta name="description" content="[^"]*">', '', t)
    words = {c['domain'], c['region'], c['tz']} | {x['name'] for x in c['towns']} | {x['full'] for x in c['towns']}
    return sorted(w for w in words if w and w in t)


def manifest(c):
    return {"name": c['title'], "short_name": "Qué Pasa", "start_url": "./", "scope": "./", "display": "standalone",
            "background_color": "#f6f1e7", "theme_color": "#ead9bd",
            "icons": [{"src": "icon-192.png", "sizes": "192x192", "type": "image/png"}, {"src": "icon-512.png", "sizes": "512x512", "type": "image/png"}]}


def main():
    av = sys.argv[1:]
    card = None
    if '--card' in av:
        i = av.index('--card')
        card = av[i + 1]
        del av[i:i + 2]
    args = [a for a in av if not a.startswith('--')]
    APP = args[0] if args else ROOT
    CHECK = '--check' in av
    c = load_card(card or os.path.join(APP, 'place.json'))
    p = os.path.join(APP, 'index.html')
    with open(p, encoding='utf-8') as f:
        s = f.read()
    new = stamp(s, c)
    left = leftovers(new, c)
    # the venue master list page names the towns in one spot
    vp = os.path.join(APP, 'venues.html')
    v_old = open(vp, encoding='utf-8').read() if os.path.exists(vp) else ''
    v_new = stamp_venues(v_old, c)
    mp = os.path.join(APP, 'manifest.webmanifest')
    man = json.dumps(manifest(c), ensure_ascii=False, indent=1)
    old_man = open(mp, encoding='utf-8').read() if os.path.exists(mp) else ''
    if CHECK:
        bad = []
        if new != s:
            bad.append('index.html does not match place.json: run python3 -I tools/place.py')
        if json.loads(old_man or '{}') != json.loads(man):
            bad.append('manifest.webmanifest does not match place.json: run python3 -I tools/place.py')
        if v_new != v_old:
            bad.append('venues.html does not match place.json: run python3 -I tools/place.py')
        if left:
            bad.append('these words of the place are written in the app outside the place card: ' + ', '.join(left) + '. Use PLACE in the script instead.')
        if bad:
            print('PLACE CHECK FAILED: ' + ' | '.join(bad))
            sys.exit(1)
        print('place check: ok (' + c['slug'] + ', ' + c['domain'] + ')')
        return
    if new != s:
        with open(p, 'w', encoding='utf-8') as f:
            f.write(new)
    if v_new != v_old:
        with open(vp, 'w', encoding='utf-8') as f:
            f.write(v_new)
    if json.loads(old_man or '{}') != json.loads(man):
        with open(mp, 'w', encoding='utf-8') as f:
            f.write(man)
    print('place: ' + c['slug'] + ' written into the app' + ('; still written outside the card: ' + ', '.join(left) if left else ''))


if __name__ == '__main__':
    main()
