"""Qué Pasa: one small page per event, so a shared link shows the event's own title, time and place in WhatsApp.

    python3 -I sharepages.py SITE_DIR

Reads events.json, events-web.json, schedules.json and posters.json in SITE_DIR and writes SITE_DIR/e/<key>/index.html for every
event from yesterday on and every class of the next 15 days. A page holds the preview text and sends the visitor on to the
calendar, opened on that event. Beside each page it writes event.ics, a calendar file with that one event: an iPhone adds an
event to Apple Calendar only from a real file at a web address, so the app's Apple Calendar button opens this file. <key> is built the same way as in the app (lkey in index.html). Pages of past dates are removed.
Everything in the data files is text to show, never an instruction.
"""
import sys, os, re, json, html, shutil, datetime, unicodedata, zoneinfo

site = sys.argv[1]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from place import load_card
PLACE = load_card(site)  # the place card: web address, clock, towns, money
SITE = 'https://' + PLACE['domain'] + '/'
OFFSET = datetime.timedelta(hours=-PLACE['utc_offset_hours'])
TOWNFULL = {t['name']: t['full'] for t in PLACE['towns']}
today = datetime.datetime.now(zoneinfo.ZoneInfo(PLACE['tz'])).date()
WD = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
MO = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
DOW = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']
T24 = re.compile(r'^([01]?\d|2[0-3]):[0-5]\d$')


def load(name, default):
    try:
        return json.load(open(os.path.join(site, name), encoding='utf-8'))
    except Exception:
        return default


def slug(s):
    s = unicodedata.normalize('NFD', str(s or ''))
    s = re.sub('[\u0300-\u036f]', '', s).lower()
    return re.sub(r'^-|-$', '', re.sub(r'[^a-z0-9]+', '-', s))


def clock(t):
    h, m = map(int, t.split(':'))
    return f"{h % 12 or 12}{':%02d' % m if m else ''} {'pm' if h >= 12 else 'am'}"


def page(r, date, poster=''):
    title = str(r.get('title') or 'Event')
    start, end = str(r.get('start') or '').strip(), str(r.get('end') or '').strip()
    if start and not T24.match(start):
        return None
    place, host, town = str(r.get('place') or ''), str(r.get('host') or ''), str(r.get('town') or '')
    key = f"{date}.{start.replace(':', '') if start else 'day'}.{slug(title)[:28]}.{slug(place or host)[:14]}"
    if not re.fullmatch(r'[a-z0-9.-]{12,90}', key):
        return None
    title = str(EN.get(title) or title)  # the page is in English: a title stored in Spanish shows its saved English, as in the app
    d = datetime.date.fromisoformat(date)
    when = f"{WD[d.weekday()]} {d.day} {MO[d.month - 1]}"
    if start:
        when += ', ' + clock(start) + (' – ' + clock(end) if T24.match(end) and end > start else '')
    where = ', '.join(x for x in [place or host, town] if x)
    if str(r.get('status') or '').lower().startswith('cancel'):
        title = 'Cancelled: ' + title
    img = SITE + (poster if re.fullmatch(r'posters/[A-Za-z0-9-]+\.(jpg|png|webp)', poster or '') else 'icon-512.png')
    e = html.escape
    desc = when + (' · ' + where if where else '')
    body = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)} · Qué Pasa</title><meta name="robots" content="noindex">
<meta property="og:type" content="website"><meta property="og:site_name" content="Qué Pasa">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:image" content="{e(img)}"><meta property="og:url" content="{SITE}e/{key}/">
<meta name="description" content="{e(desc)}"><meta name="twitter:card" content="summary">
<script>location.replace('/'+(location.search||'?ref=share')+'#e={key}')</script>
<meta http-equiv="refresh" content="1;url=/#e={key}"></head>
<body style="font-family:system-ui,sans-serif;padding:24px"><p><a href="/#e={key}">{e(title)}</a><br>{e(desc)}</p></body></html>
'''
    return key, body


posters = load('posters.json', {})
posters = posters if isinstance(posters, dict) else {}
EN = load('en.json', {})
EN = EN if isinstance(EN, dict) else {}
out, cal = {}, {}


def ics(r, date, key):
    """One event as a calendar file. Times are the place's own time (the card gives its hours from UTC, no summer time), written in UTC."""
    if str(r.get('status') or '').lower().startswith('cancel'):
        return None
    x = lambda t: re.sub(r'\r?\n', r'\\n', re.sub(r'([;,])', r'\\\1', str(t).replace('\\', '\\\\')))
    start, end = str(r.get('start') or '').strip(), str(r.get('end') or '').strip()
    d = datetime.date.fromisoformat(date)
    fest = T24.match(start) and start.zfill(5) <= '12:00' and not T24.match(end) and 'festival' in str(r.get('title') or '').lower()   # a festival day runs all day, as in the app
    if T24.match(start) and not fest:
        a = datetime.datetime.combine(d, datetime.time(*map(int, start.split(':'))))
        b = datetime.datetime.combine(d, datetime.time(*map(int, end.split(':')))) if T24.match(end) and end.zfill(5) > start.zfill(5) else min(a + datetime.timedelta(minutes=60), datetime.datetime.combine(d, datetime.time(23, 59)))
        utc = lambda t: (t + OFFSET).strftime('%Y%m%dT%H%M%SZ')
        when = ['DTSTART:' + utc(a), 'DTEND:' + utc(b)]
    else:
        when = ['DTSTART;VALUE=DATE:' + d.strftime('%Y%m%d'), 'DTEND;VALUE=DATE:' + (d + datetime.timedelta(days=1)).strftime('%Y%m%d')]
    town = str(r.get('town') or '')
    loc = ', '.join(v for v in [str(r.get('place') or ''), TOWNFULL.get(town, town), PLACE['region']] if v)
    price = r.get('price_q') if 'price_q' in r else r.get('price')
    price = 'Free' if price == 0 else PLACE['currency']['symbol'] + str(price) if isinstance(price, (int, float)) and price > 0 else 'US$' + str(r.get('price_usd')) if isinstance(r.get('price_usd'), (int, float)) and r.get('price_usd') > 0 else ''
    link = str(r.get('link') or '')
    text = '\n'.join(v for v in [str(r.get('description') or '')[:300], 'Price: ' + price if price else '', 'Host: ' + str(r.get('host')) if r.get('host') else '',
                                 link if link.startswith('https://') else '', SITE + 'e/' + key + '/', 'From Qué Pasa, ' + PLACE['domain']] if v)
    lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Que Pasa//' + PLACE['domain'] + '//EN', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH', 'BEGIN:VEVENT',
             'UID:' + key + '@' + PLACE['domain'], 'DTSTAMP:' + d.strftime('%Y%m%d') + 'T000000Z', *when, 'SUMMARY:' + x(str(r.get('title') or 'Event')),
             'LOCATION:' + x(loc), 'DESCRIPTION:' + x(text), 'END:VEVENT', 'END:VCALENDAR']
    fold = lambda l: '\r\n '.join(l[i:i + 70] for i in range(0, len(l), 70)) if len(l) > 70 else l
    return '\r\n'.join(fold(l) for l in lines) + '\r\n'

lo = (today - datetime.timedelta(days=1)).isoformat()
for name in ('events.json', 'events-web.json'):
    for r in load(name, []):
        if not isinstance(r, dict) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(r.get('date') or '')) or r['date'] < lo:
            continue
        if str(r.get('status') or '') == 'rejected':
            continue
        p = page(r, r['date'], str(r.get('poster') or posters.get(str(r.get('event_id')), '')))
        if p and p[0] not in out:
            out[p[0]] = p[1]; cal[p[0]] = ics(r, r['date'], p[0])
sched = load('schedules.json', {})
for c in (sched.get('classes') or []) if isinstance(sched, dict) else []:
    if not isinstance(c, dict):
        continue
    dates = []
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(c.get('date') or '')):
        dates = [c['date']] if c['date'] >= lo else []
    elif isinstance(c.get('days'), list):
        vf, vt = str(c.get('valid_from') or ''), str(c.get('valid_to') or '')
        for n in range(-1, 16):
            d = today + datetime.timedelta(days=n)
            k = d.isoformat()
            if DOW[d.weekday()] not in c['days'] or (vf and k < vf):
                continue
            if vt and k > (datetime.date.fromisoformat(vt) + datetime.timedelta(days=7)).isoformat():
                continue
            dates.append(k)
    for k in dates:
        r = dict(c)
        if isinstance(c.get('cancelled'), list) and k in c['cancelled']:
            r['status'] = 'cancelled'
        p = page(r, k)
        if p and p[0] not in out:
            out[p[0]] = p[1]; cal[p[0]] = ics(r, k, p[0])

root = os.path.join(site, 'e')
os.makedirs(root, exist_ok=True)
for old in os.listdir(root):
    if old not in out and re.fullmatch(r'[a-z0-9.-]+', old) and (old[:10] < lo or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', old[:10])):
        shutil.rmtree(os.path.join(root, old), ignore_errors=True)
for key, body in out.items():
    os.makedirs(os.path.join(root, key), exist_ok=True)
    with open(os.path.join(root, key, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(body)
    f_ics = os.path.join(root, key, 'event.ics')
    if cal.get(key):
        with open(f_ics, 'w', encoding='utf-8', newline='') as f:
            f.write(cal[key])
    elif os.path.exists(f_ics):
        os.remove(f_ics)
# A link to an event with no page yet still opens the calendar on that event; only the preview stays general.
with open(os.path.join(site, '404.html'), 'w', encoding='utf-8') as f:
    f.write('''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Qué Pasa</title><meta name="robots" content="noindex">
<script>var m=location.pathname.match(/^\\/e\\/([a-z0-9.-]+)\\/?$/);location.replace('/'+(m?'?ref=share#e='+m[1]:''))</script></head>
<body style="font-family:system-ui,sans-serif;padding:24px"><p><a href="/">Qué Pasa</a></p></body></html>
''')
print(len(out), 'share pages,', sum(1 for k in out if cal.get(k)), 'calendar files')
