"""Check every outside link in the Qué Pasa data files. Usage: python3 -I linkcheck.py DATA_DIR
Prints one line per broken link: BROKEN <status> <url> <- where it is used. Exit code 0 always.
Links to WhatsApp, Instagram and Facebook are not opened (they block robots); a 401, 403 or 429 counts as working."""
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
d = sys.argv[1]
def load(n, default):
    try: return json.load(open(os.path.join(d, n), encoding='utf-8'))
    except Exception: return default
uses = {}
def add(u, where):
    if isinstance(u, str) and u.startswith('https://'): uses.setdefault(u.strip(), []).append(where)
for f in ('events.json', 'events-web.json'):
    for e in load(f, []):
        if isinstance(e, dict):
            add(e.get('link'), f + ': ' + str(e.get('title'))); add(e.get('contact'), f + ' contact: ' + str(e.get('title')))
s = load('schedules.json', {})
for c in s.get('classes', []) if isinstance(s, dict) else []:
    add(c.get('link'), 'class: ' + str(c.get('host'))); add(c.get('contact'), 'class contact: ' + str(c.get('host')))
for n, h in (s.get('hosts', {}) if isinstance(s, dict) else {}).items():
    if isinstance(h, dict): add(h.get('schedule'), 'host schedule: ' + n); add(h.get('contact'), 'host contact: ' + n)
for o in load('offerings.json', []):
    if isinstance(o, dict): add(o.get('link'), 'practitioner: ' + str(o.get('name'))); add(o.get('contact'), 'practitioner contact: ' + str(o.get('name')))
for f in ('contacts.json', 'contacts-venues.json'):
    c = load(f, {})
    for k, v in (c.items() if isinstance(c, dict) else []): add(v, f + ': ' + k)
vv = load('venues.json', {})
for x in (vv.get('venues', []) if isinstance(vv, dict) else []):
    if isinstance(x, dict):
        add(x.get('website'), 'venue website: ' + str(x.get('name')))
        if x.get('schedule') != x.get('website'): add(x.get('schedule'), 'venue schedule: ' + str(x.get('name')))
SKIP = ('google.com/maps', 'wa.me/', 'instagram.com/', 'facebook.com/', 'chat.whatsapp.com/', 'api.whatsapp.com/', 'event.whatsapp.com/')
def check(u):
    if any(x in u for x in SKIP): return u, 'skipped'
    try:
        r = subprocess.run(['curl', '-sL', '--max-time', '25', '-o', '/dev/null', '-w', '%{http_code}', '-A',
                            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36', '--', u],
                           capture_output=True, text=True, timeout=40)
        return u, r.stdout.strip() or '000'
    except Exception:
        return u, '000'
with ThreadPoolExecutor(6) as ex: res = list(ex.map(check, sorted(uses)))
bad = 0
for u, code in res:
    if code == 'skipped' or code in ('401', '403', '429') or code.startswith(('2', '3')): continue
    bad += 1; print('BROKEN', code, u, '<-', '; '.join(sorted(set(uses[u]))[:4]))
print(f'{len(res)} links, {sum(1 for _, c in res if c == "skipped")} not opened, {bad} broken')
