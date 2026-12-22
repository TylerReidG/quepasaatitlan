#!/usr/bin/env python3
"""Qué Pasa: one printable poster (Letter size PDF) per venue.

    python3 venueposter.py <data folder> <output folder> [--start YYYY-MM-DD] [--only "Host name"] [--site] [--schedule]

Each poster carries the venue's name, a photo from the venue's own page when photos.json has one, colours taken from
that photo, the kinds of things that happen there, and a large
QR code that opens the venue's page on the place's site, where the schedule is always current. It prints no dates
or times, so it never goes out of date. A venue with no photo in photos.json gets no poster. With --schedule it prints the venue's classes and events for 7 days from
--start (default: tomorrow at the place) instead. No logo is used: a venue can add its own.
"""
import colorsys, datetime, html, json, os, re, sys, unicodedata, glob
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from place import load_card
PLACE = load_card()  # set again in main() from the data folder
SITE = 'https://' + PLACE['domain'] + '/'
FOOT = 'All events in ' + ' and '.join(t['name'] for t in PLACE['towns']) + ' · ' + PLACE['domain']
DOW = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']
DAYN = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
TYPEC = {'yoga': '#6f8f3a', 'dance': '#c2552d', 'music': '#7a4a8c', 'food': '#c98a1b', 'cultural': '#2f6f9f', 'healing': '#2a8a86',
         'workshop': '#a8642a', 'performance': '#b03a5b', 'other': '#6b6257'}
# colours for venues that have no photo of their own in photos.json: (accent, deep)
SET = {'KEFI Collective': ('#b8643a', '#3a2e25'), 'Karuna Atitlán': ('#c0912f', '#4a2a1c'), 'Eden Holistic Retreat': ('#c0912f', '#22332a'),
       'Trece Cielos': ('#b8643a', '#1f3236'), 'Love Probiotics': ('#c0912f', '#2e3424')}


def slug(s):
    s = unicodedata.normalize('NFD', s)
    s = ''.join(c for c in s if unicodedata.category(c) != 'Mn').lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')


def load(folder, name, default):
    try:
        with open(os.path.join(folder, name), encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default


def fmt(t):
    if not re.fullmatch(r'\d\d:\d\d', t or ''):
        return ''
    h, m = int(t[:2]), int(t[3:])
    return f"{h % 12 or 12}{(':%02d' % m) if m else ''} {'pm' if h >= 12 else 'am'}"


def price(e):
    p = e.get('price_q')
    d = str(e.get('description') or '')
    if p == 0 or p == '0':
        return 'Free'
    if isinstance(p, (int, float)) and p > 0:
        return f'Q{int(p)}'
    if e.get('price_usd'):
        return f"US${int(e['price_usd'])}"
    m = re.search(r'US\$\s?(\d+)', d)
    if m:
        return 'US$' + m.group(1)
    if re.search(r'donation', d, re.I):
        return 'By donation'
    return ''


EARTH = {  # earth tones only: (accent, deep). No pinks or purples, whatever the photo holds.
    'terracotta': ('#b8643a', '#3b2a1f'), 'ochre': ('#c0912f', '#3a3122'), 'olive': ('#7f8a44', '#2e3424'),
    'forest': ('#4f7a56', '#22332a'), 'lake': ('#4b7d84', '#1f3236'), 'clay': ('#a67a58', '#3a2e25')}


def palette(path):
    """The earth tone nearest to the main colour of the venue's own photo."""
    im = Image.open(path).convert('RGB').resize((64, 64))
    px = [colorsys.rgb_to_hsv(r / 255, g / 255, b / 255) for r, g, b in list(im.get_flattened_data() if hasattr(im, 'get_flattened_data') else im.getdata())]
    strong = sorted(px, key=lambda p: p[1] * (0.35 + p[2]), reverse=True)[:400]
    bins = {}
    for h, s, v in strong:
        bins.setdefault(int(h * 12), []).append(h)
    best = max(bins.values(), key=len)
    deg = 360 * sum(best) / len(best)
    name = ('terracotta' if deg < 28 or deg >= 330 else 'ochre' if deg < 58 else 'olive' if deg < 95 else 'forest' if deg < 165
            else 'lake' if deg < 260 else 'clay')
    return EARTH[name]


def gather(folder, start):
    """Per host: weekly classes (grouped by time and title), dated classes in the 7 days, and events for 35 days."""
    days = [start + datetime.timedelta(days=i) for i in range(7)]
    iso = [d.isoformat() for d in days]
    far = (start + datetime.timedelta(days=35)).isoformat()
    sc = load(folder, 'schedules.json', {})
    hosts = sc.get('hosts', {})
    alias = {}
    for n, h in hosts.items():
        for p in (h.get('places') or []):
            alias[p] = n
    out = {}
    host_of = lambda h: out.setdefault(h, {'weekly': {}, 'dated': [], 'events': [], 'old': False})
    item = lambda d, e, kind: {'d': d, 's': e.get('start') or '', 'e': e.get('end') or '', 't': str(e.get('title') or '').strip(), 'type': e.get('type') or 'other',
                               'p': price(e), 'k': kind, 'b': str(e.get('blurb') or '').strip()}
    for c in sc.get('classes', []):
        host = c.get('host')
        if not host or str(c.get('status') or '').startswith('cancel'):
            continue
        if c.get('date'):
            if c['date'] in iso:
                host_of(host)['dated'].append(item(c['date'], c, 'class'))
            continue
        vt = c.get('valid_to')
        if vt and vt < (start - datetime.timedelta(days=10)).isoformat():
            continue  # a timetable that ended more than 10 days ago is not printed
        if c.get('valid_from') and c['valid_from'] > iso[-1]:
            continue
        h = host_of(host)
        if vt and vt < iso[0]:
            h['old'] = True  # the host posts a new timetable each week and this week's is not posted yet
        key = (c.get('start') or '', str(c.get('title') or '').strip(), price(c))
        g = h['weekly'].setdefault(key, {**item('', c, 'class'), 'days': set()})
        g['days'] |= {d for d in (c.get('days') or []) if d in DOW}
    seen = set()
    allev = [e for e in load(folder, 'events.json', []) + load(folder, 'events-web.json', []) if isinstance(e, dict)]
    venues = set(hosts) | set(out) | {e.get('host') for e in allev if e.get('host') and e.get('host') == e.get('place')}
    for e in allev:
        if not isinstance(e, dict) or not (iso[0] <= str(e.get('date')) <= far) or str(e.get('status')) in ('rejected', 'cancelled'):
            continue
        host = e.get('host') or e.get('place') or ''
        host = alias.get(host, host)
        place = alias.get(e.get('place') or '', e.get('place') or '')
        # an event shows on its host's poster and on the poster of the venue it is held at
        for v in dict.fromkeys([host, place if place in venues else '']):
            key = (v, e['date'], re.sub(r'[^a-z0-9]', '', str(e.get('title')).lower())[:12])
            if not v or key in seen:
                continue
            seen.add(key)
            host_of(v)['events'].append(item(e['date'], e, 'event'))
    for h in out.values():
        h['dated'].sort(key=lambda i: (i['d'], i['s'] or '99'))
        h['events'].sort(key=lambda i: (i['d'], i['s'] or '99'))
        # a class given on one or two days sorts by its day; a daily class comes first
        h['weekly'] = sorted(h['weekly'].values(), key=lambda i: (-1 if len(i['days']) >= 5 else min(DOW.index(d) for d in i['days']) if i['days'] else 9, i['s'] or '99', i['t']))
    out = {h: v for h, v in out.items() if h in venues}  # venues only: no poster for a teacher who has no place of their own
    return days, out, hosts


def daylabel(ds):
    idx = sorted(DOW.index(d) for d in ds)
    if len(idx) == 7:
        return 'Every day'
    if len(idx) >= 3 and idx == list(range(idx[0], idx[-1] + 1)):
        return f'{DAYN[idx[0]][:3]} to {DAYN[idx[-1]][:3]}'
    return ', '.join(DAYN[i][:3] for i in idx)


CSS = """
@page{size:8.5in 11in;margin:0}
*{box-sizing:border-box}html,body{margin:0}
body{width:816px;height:1056px;font-family:Figtree,system-ui,sans-serif;color:#2a2520;background:#f6f1e7;position:relative;overflow:hidden}
.top{position:relative;height:var(--th);background:var(--deep);color:#fff;overflow:hidden}
.top img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.top:after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(43,33,26,0) 0,rgba(43,33,26,0) 22%,rgba(43,33,26,.55) 62%,rgba(43,33,26,.92) 100%)}
.top.short:after{background:linear-gradient(180deg,rgba(30,26,22,.45) 0,rgba(30,26,22,.85) 100%)}
.top.plain:after{background:none}
.arc{position:absolute;right:-120px;top:-150px;width:520px;height:520px;border-radius:50%;border:60px solid color-mix(in srgb,var(--acc) 70%,transparent);opacity:.55}
.arc.b{right:120px;top:120px;width:300px;height:300px;border-width:36px;opacity:.3}
.name{position:absolute;left:48px;right:48px;bottom:26px;z-index:2}
.name h1{margin:0;font-family:Marcellus,Georgia,serif;font-weight:400;font-size:var(--fs);line-height:1.02;letter-spacing:.005em;text-wrap:balance}
.name p{margin:8px 0 0;font-size:19px;font-weight:600;color:#f1e6d2}
.bar{height:10px;background:var(--acc)}
.mid{padding:20px 48px 0}
.wk{display:flex;justify-content:space-between;align-items:baseline;margin:0 0 12px;font-size:15px;color:#5c544a}
.wk b{font-family:Marcellus,Georgia,serif;font-weight:400;font-size:27px;color:var(--deep)}
.list{column-count:2;column-gap:34px}
.day{break-inside:avoid;margin:0 0 13px}
.day h2{margin:0 0 4px;padding:0 0 3px;font-size:14.5px;font-weight:700;letter-spacing:.01em;color:var(--deep);border-bottom:2px solid var(--acc)}
.row{display:grid;grid-template-columns:74px 1fr;gap:8px;padding:2.5px 0;font-size:var(--rs);line-height:1.25}
.row time{font-weight:600;color:#5c544a;white-space:nowrap}
.row span i{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--c);margin-right:6px;transform:translateY(-1px)}
.row small{color:#6a6156;font-size:.88em;white-space:nowrap}
.row.ev span{font-weight:700}
.grid{display:grid;grid-template-columns:repeat(7,1fr);gap:6px}
.grid .col h2{margin:0 0 5px;padding:5px 0 4px;text-align:center;font-size:12.5px;font-weight:700;color:#fff;background:var(--deep);border-radius:7px}
.cell{margin:0 0 4px;padding:4px 5px 5px;border-radius:6px;background:#fff;border-left:4px solid var(--c);font-size:var(--gs);line-height:1.18}
.cell time{display:block;font-weight:700;color:#5c544a;font-size:.92em}
.cell small{display:block;color:#6a6156;font-size:.9em}
.cell.ev{background:color-mix(in srgb,var(--acc) 22%,#fff)}
.foot{position:absolute;left:0;right:0;bottom:0;height:232px;padding:20px 48px 0;display:grid;grid-template-columns:164px 1fr;gap:26px;background:#fff;border-top:10px solid var(--acc)}
.qr{width:164px;height:164px}
.qr svg{display:block;width:164px;height:164px}
.foot h3{margin:4px 0 4px;font-family:Marcellus,Georgia,serif;font-weight:400;font-size:29px;line-height:1.08;color:var(--deep)}
.foot p{margin:0 0 5px;font-size:15px;line-height:1.35;color:#4a4339}
.foot .qp{margin-top:9px;font-size:13.5px;color:#6a6156}
table{width:100%;border-collapse:collapse;font-size:var(--rs);line-height:1.25}
td{padding:var(--rp) 0;border-bottom:1px solid #e3dccd;vertical-align:top}
td.tm{width:1%;padding-right:1.3em;font-weight:600;color:#5c544a;white-space:nowrap}
td.dy{width:1%;padding-left:1em;text-align:right;color:var(--deep);font-weight:600;white-space:nowrap}
td i{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--c);margin-right:7px;transform:translateY(-1px)}
td small{color:#6a6156;font-size:.9em}
td em{display:block;font-style:normal;color:#6a6156;font-size:.9em;margin:1px 0 0 15px}
h4{margin:var(--hm) 0 5px;font-size:14px;font-weight:700;letter-spacing:.01em;color:var(--deep);border-bottom:2px solid var(--acc);padding-bottom:3px}
h4:first-of-type{margin-top:0}
.site{position:absolute;right:48px;top:22px;z-index:2;font-size:14px;font-weight:600;color:#fff;background:rgba(30,26,22,.62);padding:5px 12px;border-radius:99px}
.foot .qp b{font-family:Marcellus,Georgia,serif;font-weight:400;font-size:18px;color:#2a2520;margin-right:6px}
"""


def poster(host, days, h, hosts, photos, folder, qrjs, site, th, k):
    """k scales the type down when a first try did not fit on the page."""
    esc = html.escape
    ph = [p for p in (photos.get(host) or []) if os.path.exists(os.path.join(folder, p))]
    acc, deep = palette(os.path.join(folder, ph[0])) if ph else SET.get(host, ('#c2552d', '#2f4a3f'))
    col = lambda i: TYPEC.get(i['type'], TYPEC['other'])
    d0, d1 = days[0], days[-1]
    rng = f"{d0.day} {MON[d0.month - 1]} – {d1.day} {MON[d1.month - 1]}" if d0.month != d1.month else f"{d0.day} – {d1.day} {MON[d1.month - 1]}"
    iso = [d.isoformat() for d in days]
    dstr = lambda x: (lambda d: f"{DAYN[d.weekday()][:3]} {d.day} {MON[d.month - 1]}")(datetime.date.fromisoformat(x))
    tspan = lambda i: (fmt(i['s']) + (' – ' + fmt(i['e']) if fmt(i['e']) else '')) if fmt(i['s']) else 'Ask for the time'
    week_events = [e for e in h['events'] if e['d'] in iso]
    if len(h['dated']) > 26:  # a full dated timetable: one column per day
        by = {}
        for i in h['dated'] + [e for e in week_events if not any(c['d'] == e['d'] and c['s'] == e['s'] for c in h['dated'])]:
            by.setdefault(i['d'], []).append(i)
        for v in by.values():
            v.sort(key=lambda i: i['s'] or '99')
        head, sub = 'This week', f'{rng} · classes and events'
        body = '<div class="grid">' + ''.join(
            f'<div class="col"><h2>{DAYN[d.weekday()][:3]} {d.day}</h2>' + ''.join(
                f'<div class="cell{" ev" if i["k"] == "event" else ""}" style="--c:{col(i)}"><time>{fmt(i["s"]) or "Ask"}</time>{esc(i["t"])}{("<small>" + esc(i["p"]) + "</small>") if i["p"] else ""}</div>'
                for i in by.get(d.isoformat(), [])) + '</div>' for d in days) + '</div>'
    else:
        row = lambda i, right, blurb=False: (f'<tr><td class="tm">{tspan(i)}</td><td><i style="--c:{col(i)}"></i>{esc(i["t"])}{(" <small>· " + esc(i["p"]) + "</small>") if i["p"] else ""}'
                                             f'{("<em>" + esc(i["b"]) + "</em>") if blurb and i["b"] else ""}</td><td class="dy">{right}</td></tr>')
        parts = []
        few = len(h['weekly']) + len(h['dated']) + len(h['events']) <= 9
        if h['weekly']:
            parts.append(('Every week' if not h['old'] else 'Last posted week. New times come each week: scan the code', ''.join(row(i, daylabel(i['days'])) for i in h['weekly'])))
        if h['dated']:
            parts.append(('This week', ''.join(row(i, dstr(i['d'])) for i in h['dated'])))
        evs = h['events'] if (few or not (h['weekly'] or h['dated'])) else week_events
        if evs:
            parts.append(('Events', ''.join(row(i, dstr(i['d']), blurb=few) for i in evs)))
        head = 'Classes and events' if (h['weekly'] or h['dated']) else 'Coming up'
        sub = 'Weekly classes' + (' · events' if evs else '') if h['weekly'] and not h['old'] else rng if (h['weekly'] or h['dated']) else 'Events in the next weeks'
        body = ''.join(f'<h4>{esc(t)}</h4><table>{rows}</table>' for t, rows in parts)
    n = len(h['weekly']) + len(h['dated']) + len(h['events'])
    rs = (17 if n <= 8 else 15.5 if n <= 14 else 14 if n <= 20 else 13) * k
    fs = 74 if len(host) <= 14 else 62 if len(host) <= 20 else 52
    about = str((hosts.get(host) or {}).get('about') or '')
    tag = about.split('. ')[0].rstrip('.')[:90] if about else ''
    link = SITE + '?ref=qr-venue#h=' + slug(host)
    dom = re.sub(r'^https?://(www\.)?', '', site).split('/')[0] if site else ''
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{esc(host)}: poster</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Figtree:wght@400;600;700&family=Marcellus&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body style="--acc:{acc};--deep:{deep};--th:{th}px;--fs:{fs}px;--rs:{rs:.1f}px;--gs:{10.4 * k:.1f}px;--rp:{5 * k:.1f}px;--hm:{16 * k:.0f}px">
<div class="top{'' if ph else ' plain'}{' short' if ph and th <= 200 else ''}">{f'<img src="file://{os.path.join(folder, ph[0])}" alt="">' if ph else '<div class="arc"></div><div class="arc b"></div>'}
{f'<div class="site">{esc(dom)}</div>' if dom else ''}<div class="name"><h1>{esc(host)}</h1>{f'<p>{esc(tag)}</p>' if tag else ''}</div></div><div class="bar"></div>
<div class="mid"><div class="wk"><b>{esc(head)}</b><span>{esc(sub)}</span></div>{body}</div>
<div class="foot"><div class="qr" id="qr"></div><div><h3>Scan for today's schedule</h3><p>Times can change. The code opens our page with the current classes and events.</p>
<p><i>Escanea para ver las clases y eventos de hoy.</i></p><p class="qp"><b>Qué Pasa</b>{esc(FOOT)}</p></div></div>
<script>{qrjs}</script><script>(function(){{var q=qrcode(0,'M');q.addData({json.dumps(link)});q.make();document.getElementById('qr').innerHTML=q.createSvgTag({{cellSize:4,margin:0,scalable:true}})}})()</script>
</body></html>""", link


GCSS = """
.g .top{height:var(--th)}
.g .name{bottom:38px}
.g .name h1{font-size:var(--fs)}
.g .name p{font-size:23px;margin-top:12px;max-width:640px;line-height:1.3}
.gm{position:absolute;left:0;right:0;top:calc(var(--th) + 10px);bottom:74px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:0 60px}
.gm h2{margin:0 0 6px;font-family:Marcellus,Georgia,serif;font-weight:400;font-size:46px;line-height:1.08;color:var(--deep);text-wrap:balance}
.gm .es{margin:0 0 20px;font-size:21px;font-style:italic;color:#5c544a}
.gq{padding:18px;background:#fff;border-radius:26px;border:5px solid var(--acc)}
.gq svg{display:block;width:var(--qs);height:var(--qs)}
.kinds{display:flex;flex-wrap:wrap;gap:10px;justify-content:center;margin:20px 0 0}
.kinds span{padding:7px 18px;border-radius:99px;font-size:18px;font-weight:600;color:#fff;background:var(--c)}
.gm .how{margin:16px 0 0;font-size:18px;line-height:1.4;color:#4a4339;max-width:560px}
body[data-tall] .gm h2{font-size:38px}body[data-tall] .gm .es{margin-bottom:12px;font-size:18px}body[data-tall] .kinds{margin-top:12px}body[data-tall] .gm .how{margin-top:10px;font-size:16px}
.gf{position:absolute;left:0;right:0;bottom:0;height:74px;padding:0 48px 6px;display:flex;align-items:center;justify-content:center;gap:10px;background:var(--deep);color:#fff;font-size:16px}
.gf b{font-family:Marcellus,Georgia,serif;font-weight:400;font-size:24px}
"""
CHIP = {'yoga': '#7f8a44', 'dance': '#b8643a', 'music': '#a67a58', 'food': '#c0912f', 'cultural': '#4b7d84', 'healing': '#4f7a56', 'workshop': '#8a6a3a', 'performance': '#9a5a3a'}
ALSO = {'KEFI Collective': ('Gathering Garden', 'Home of KEFI Collective: yoga, acro, aerials, martial arts and ice baths', 'photos/gathering-garden.jpg')}  # same place, second name, its own photo
KIND = {'yoga': 'Yoga', 'dance': 'Dance', 'music': 'Music', 'food': 'Food', 'cultural': 'Community', 'healing': 'Healing', 'workshop': 'Workshops', 'performance': 'Shows'}


def generic(host, h, hosts, photos, folder, qrjs, site, title=None, tagline=None, photo=None):
    """A poster with no dates or times: the name, a photo, what kind of things happen there, and a large QR code."""
    esc = html.escape
    ph = [p for p in ([photo] if photo else photos.get(host) or []) if os.path.exists(os.path.join(folder, p))]
    acc, deep = palette(os.path.join(folder, ph[0])) if ph else SET.get(host, ('#c2552d', '#2f4a3f'))
    count = {}
    for i in list(h['weekly']) + h['dated'] + h['events']:
        if i['type'] in KIND:
            count[i['type']] = count.get(i['type'], 0) + 1
    kinds = [k for k, _ in sorted(count.items(), key=lambda x: -x[1])][:4]
    about = str((hosts.get(host) or {}).get('about') or '')
    tag = tagline or (about.split('. ')[0].rstrip('.')[:110] if about else '')
    shown = title or host
    fs = 86 if len(shown) <= 14 else 72 if len(shown) <= 20 else 60
    th = 400 if ph else 330
    tall = False
    if ph:  # an upright photo gets a taller picture area, so the people in it are not cut off
        with Image.open(os.path.join(folder, ph[0])) as pim:
            tall = pim.height > pim.width * 0.95
        if tall:
            th = 520
    link = SITE + '?ref=qr-venue#h=' + slug(host)
    dom = re.sub(r'^https?://(www\.)?', '', site).split('/')[0] if site else ''
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{esc(host)}: poster</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Figtree:wght@400;600;700&family=Marcellus&display=swap" rel="stylesheet">
<style>{CSS}{GCSS}</style></head><body class="g" style="--acc:{acc};--deep:{deep};--th:{th}px;--fs:{fs}px;--qs:{200 if tall else 250 if kinds else 280}px"{' data-tall="1"' if tall else ''}>
<div class="top{'' if ph else ' plain'}">{f'<img src="file://{os.path.join(folder, ph[0])}" alt="">' if ph else '<div class="arc"></div><div class="arc b"></div>'}
{f'<div class="site">{esc(dom)}</div>' if dom else ''}<div class="name"><h1>{esc(shown)}</h1>{f'<p>{esc(tag)}</p>' if tag else ''}</div></div><div class="bar"></div>
<div class="gm"><h2>What is on today?</h2><p class="es">¿Qué hay hoy?</p><div class="gq" id="qr"></div>
{('<div class="kinds">' + ''.join(f'<span style="--c:{CHIP[k]}">{KIND[k]}</span>' for k in kinds) + '</div>') if kinds else ''}
<p class="how">Scan the code with your phone camera to see our classes and events, always up to date.<br><i>Escanea el código para ver nuestras clases y eventos, siempre al día.</i></p></div>
<div class="gf"><b>Qué Pasa</b><span>{esc(FOOT)}</span></div>
<script>{qrjs}</script><script>(function(){{var q=qrcode(0,'M');q.addData({json.dumps(link)});q.make();document.getElementById('qr').innerHTML=q.createSvgTag({{cellSize:4,margin:0,scalable:true}})}})()</script>
</body></html>""", link


def main():
    folder, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    global PLACE, SITE, FOOT
    PLACE = load_card(folder)
    SITE = 'https://' + PLACE['domain'] + '/'
    FOOT = 'All events in ' + ' and '.join(t['name'] for t in PLACE['towns']) + ' · ' + PLACE['domain']
    only = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else None
    dated = '--schedule' in sys.argv  # print this week's classes and events on the poster; without it the poster carries no dates and never goes out of date
    forsite = '--site' in sys.argv  # name each file <venue page name>.pdf and write index.json, for the site's print folder
    if '--start' in sys.argv:
        start = datetime.date.fromisoformat(sys.argv[sys.argv.index('--start') + 1])
    else:
        start = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=PLACE['utc_offset_hours'])).date() + datetime.timedelta(days=1)
    days, items, hosts = gather(folder, start)
    photos = load(folder, 'photos.json', {})
    sites = {}
    fold = lambda x: re.sub(r'[^a-z0-9]+', ' ', slug(x))
    for v in load(folder, 'venues.json', {}).get('venues', []):
        if str(v.get('website') or '').startswith('https://'):
            sites[fold(re.sub(r'\s*\(.*?\)', '', v['name']))] = v['website']
    def site_of(host):
        f = fold(host)
        return next((u for n, u in sites.items() if n == f or n in f or f in n), '')
    with open(os.path.join(folder, 'lib', 'qr.js'), encoding='utf-8') as f:
        qrjs = f.read()
    os.makedirs(out, exist_ok=True)
    from playwright.sync_api import sync_playwright
    found = sorted(glob.glob('/opt/pw-browsers/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell'))
    px = os.environ.get('HTTPS_PROXY') or os.environ.get('https_proxy')
    count = lambda h: len(h['weekly']) + len(h['dated']) + len(h['events'])
    made, index = 0, {}
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=found[-1] if found else None, proxy={'server': px} if px else None)
        c = b.new_context(viewport={'width': 816, 'height': 1056}, device_scale_factor=3, ignore_https_errors=True)
        p = c.new_page()
        todo = [(h, None) for h in sorted(items, key=lambda h: -count(items[h]))]
        if not dated and not forsite:
            todo += [(h, ALSO[h]) for h, _ in list(todo) if h in ALSO]
        for host, other in todo:
            if (only and host != only) or (not only and count(items[host]) < 2):
                continue
            name = slug(host) if forsite else 'Poster ' + re.sub(r'[^A-Za-z0-9 ]+', '', unicodedata.normalize('NFD', other[0] if other else host).encode('ascii', 'ignore').decode()).strip()
            hp = os.path.join(out, name + '.html')
            has_photo = bool(photos.get(host))
            if not dated and not has_photo:
                continue  # a poster without a real photo of the place is not made
            if not dated:
                doc, link = generic(host, items[host], hosts, photos, folder, qrjs, site_of(host), *(other or ()))
                with open(hp, 'w', encoding='utf-8') as f:
                    f.write(doc)
                p.goto('file://' + hp, wait_until='networkidle'); p.wait_for_timeout(500)
                over = p.evaluate("(()=>{const m=document.querySelector('.gm');return Math.round(m.scrollHeight-m.clientHeight)})()")
            # the dated poster: try the roomy layout first, then a shorter picture and smaller type until everything fits above the QR code
            for th, k in ([(470 if has_photo else 360, 1.5), (420 if has_photo else 320, 1.3), (370 if has_photo else 280, 1.15), (320 if has_photo else 240, 1), (260 if has_photo else 200, 1), (220 if has_photo else 170, .93), (190 if has_photo else 150, .86), (160, .8), (140, .74)] if dated else []):
                doc, link = poster(host, days, items[host], hosts, photos, folder, qrjs, site_of(host), th, k)
                with open(hp, 'w', encoding='utf-8') as f:
                    f.write(doc)
                p.goto('file://' + hp, wait_until='networkidle'); p.wait_for_timeout(500)
                over = p.evaluate("(()=>{const m=document.querySelector('.mid').lastElementChild,f=document.querySelector('.foot');return Math.round(m.getBoundingClientRect().bottom+14-f.getBoundingClientRect().top)})()")
                if over <= 0:
                    break
            # The page is saved as one flat picture inside the PDF (288 dots per inch). Some phone PDF viewers draw a see-through
            # gradient over a photo in the wrong colour (pink); a flat picture looks the same everywhere and prints sharp.
            shot = os.path.join(out, name + '.png')
            p.screenshot(path=shot)
            flat = Image.open(shot).convert('RGB')
            flat.save(os.path.join(out, name + '.pdf'), 'PDF', resolution=flat.width / 8.5, quality=92)
            if forsite:
                os.remove(shot)
            os.remove(hp)
            made += 1
            index[slug(host)] = {'name': host, 'from': days[0].isoformat()}
            print(f"{'OK ' if over <= 0 else 'TOO LONG by ' + str(over) + 'px'} {host}: {count(items[host])} lines -> {name}.pdf  {link}")
        b.close()
    if forsite and not only:
        for f in os.listdir(out):  # a venue with nothing listed this week keeps no old poster
            if f.endswith('.pdf') and f[:-4] not in index:
                os.remove(os.path.join(out, f))
        with open(os.path.join(out, 'index.json'), 'w', encoding='utf-8') as f:
            json.dump(index, f, ensure_ascii=False, indent=1)
    print(made, 'posters')


if __name__ == '__main__':
    main()
