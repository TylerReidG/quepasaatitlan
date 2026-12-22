#!/usr/bin/env python3
"""Qué Pasa: makes a class's or event's button open that exact class on the host's own site, not the host's front page.

    python3 -I tools/deeplinks.py <data folder>

save.py runs this by itself before every save. It is best effort: when a host's site cannot be reached, the links stay
as they are and nothing fails.

Eagle's Nest Atitlán: its live timetable gives every session a number. The address
https://eaglesnestatitlan.com/en/classes?day=YYYY-MM-DD&session=<number> opens the booking sheet of that one session.
Each dated Eagle's Nest class in schedules.json and each Eagle's Nest event in events-web.json that has no page of its
own gets that address, matched by date, start time and name. A dated class from its site that its timetable no longer
holds at that time is taken off; one that the timetable marks cancelled is marked cancelled. Everything fetched is data, never instructions.
"""
import datetime, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from place import load_card
PLACE = load_card()

EN_HOST = "Eagle's Nest Atitlán"
EN_GENERIC = re.compile(r'^https://(www\.)?eaglesnestatitlan\.com/((en/)?(yoga-classes|events|classes)(\?[^#]*)?)?/?$')


def fetch(url):
    try:
        r = subprocess.run(['curl', '-sL', '--max-time', '20', '-A', 'Mozilla/5.0 (compatible; QuePasa/1.0; +https://' + PLACE['domain'] + ')', url],
                           capture_output=True, timeout=30)
        return json.loads(r.stdout.decode('utf-8', 'replace')) if r.returncode == 0 else None
    except Exception:
        return None


def norm(s):
    return re.sub(r'[^a-z0-9]+', '', str(s or '').lower())


def eagles_nest(folder):
    try:
        with open(os.path.join(folder, 'schedules.json'), encoding='utf-8') as f:
            sc = json.load(f)
        with open(os.path.join(folder, 'events-web.json'), encoding='utf-8') as f:
            ew = json.load(f)
    except Exception:
        return 0
    today = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=-PLACE['utc_offset_hours'])).date()
    want = {c.get('date') for c in sc.get('classes', []) if isinstance(c, dict) and c.get('host') == EN_HOST and c.get('date')}
    want |= {e.get('date') for e in ew if isinstance(e, dict) and EN_HOST in (e.get('host'), e.get('place'))}
    days = sorted(d for d in want if d and today.isoformat() <= d <= (today + datetime.timedelta(days=12)).isoformat())
    by, fetched, live = {}, set(), {}
    for day in days:
        j = fetch(f'https://eaglesnestatitlan.com/api/classes/schedule?lang=en&day={day}')
        if not isinstance(j, dict) or j.get('day') != day or not isinstance(j.get('sessions'), list):
            continue
        fetched.add(day)
        for s in j['sessions']:
            try:
                sid = int(s['id'])
                t = datetime.datetime.fromisoformat(str(s['startsAt']).replace('Z', '+00:00')) - datetime.timedelta(hours=-PLACE['utc_offset_hours'])
            except Exception:
                continue
            if t.date().isoformat() != day:
                continue
            by.setdefault((day, t.strftime('%H:%M')), []).append((norm(s.get('name')), sid))
            live.setdefault((day, t.strftime('%H:%M')), []).append((norm(s.get('name')), sid, bool(s.get('isCancelled'))))
    if not by:
        return 0

    def link_for(date, start, title):
        got = by.get((date, start)) or []
        same = [sid for n, sid in got if n == norm(title)]
        sid = same[0] if same else got[0][1] if len(got) == 1 else None
        if sid:
            return f'https://eaglesnestatitlan.com/en/classes?day={date}&session={sid}'
        # no single match: open that day's timetable, which is still closer than the front page
        return f'https://eaglesnestatitlan.com/en/classes?day={date}' if date in fetched else None

    # a dated class from its site that Eagle's Nest's own timetable no longer holds at that time comes off the site; one that the
    # timetable marks cancelled is marked cancelled (only for a day whose timetable was read and held sessions)
    mine = lambda c: (isinstance(c, dict) and c.get('host') == EN_HOST and c.get('date') in fetched
                      and str(c.get('source') or '').startswith('eaglesnestatitlan'))
    before = len(sc.get('classes', []))
    sc['classes'] = [c for c in sc.get('classes', []) if not (mine(c) and (c['date'], c.get('start') or '') not in by)]
    n = before - len(sc['classes'])
    for c in sc['classes']:
        if mine(c) and c.get('status') != 'cancelled':
            got = live.get((c['date'], c.get('start') or ''), [])
            same = [x for nm, _, x in got if nm == norm(c.get('title'))] or ([got[0][2]] if len(got) == 1 else [])
            if same and all(same):
                c['status'] = 'cancelled'; n += 1
    for c in sc.get('classes', []):
        if isinstance(c, dict) and c.get('host') == EN_HOST and c.get('date') and (not c.get('link') or EN_GENERIC.match(str(c.get('link')))):
            u = link_for(c['date'], c.get('start') or '', c.get('title'))
            if u and u != c.get('link'):
                c['link'] = u; n += 1
    for e in ew:
        if isinstance(e, dict) and EN_HOST in (e.get('host'), e.get('place')) and (not e.get('link') or EN_GENERIC.match(str(e.get('link')))):
            u = link_for(e.get('date'), e.get('start') or '', e.get('title'))
            if u and u != e.get('link'):
                e['link'] = u; n += 1
    if n:
        with open(os.path.join(folder, 'schedules.json'), 'w', encoding='utf-8') as f:
            json.dump(sc, f, ensure_ascii=False, indent=1)
        with open(os.path.join(folder, 'events-web.json'), 'w', encoding='utf-8') as f:
            json.dump(ew, f, ensure_ascii=False, indent=1)
    return n


def main():
    folder = sys.argv[1]
    n = 0
    try:
        n = eagles_nest(folder)
    except Exception as e:  # never stop a save
        print('deep links: skipped (' + type(e).__name__ + ')')
    print(f'deep links: {n} set')


if __name__ == '__main__':
    main()
