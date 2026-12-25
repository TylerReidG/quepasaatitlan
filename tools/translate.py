#!/usr/bin/env python3
"""Qué Pasa: keeps the saved Spanish (es.json) and English (en.json) texts complete.

    python3 -I translate.py <data folder> [--check]

Every text a visitor reads (titles, short lines, descriptions, host notes, offerings) is stored once in the data
files, in English when it is a plain description and in the host's own words when it is a name. es.json maps each
stored text to its Spanish; en.json maps a text that was stored in Spanish to its English. The app only looks texts
up, so switching language needs no work on the phone.

This tool fills es.json for texts built from the fixed phrases below ("With Ana. Main Platform. ..."), and prints
every text that still has no Spanish, one per line after "MISSING es|". Whoever adds events writes those by hand
into es.json. With --check it changes nothing and exits 1 when something is missing.
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from place import load_card
PLACE = load_card(next((a for a in sys.argv[1:] if not a.startswith('--')), None))
SYM, CUR = PLACE['currency']['symbol'], r'\b' + PLACE['currency']['find']

RULES = [  # the same fixed phrases the hosts' timetables are written with
    (r'^With ', 'Con '), (r' with ', ' con '), (r'\bBook on their page\.', 'Reserva en su página.'),
    (r'\bGuests staying there join free\.', 'Gratis para quienes se hospedan ahí.'), (r'\bMain Platform\b', 'Plataforma principal'),
    (r'^Sauna session$', 'Sesión de sauna'), (r'^Sauna\. ', 'Sauna. '), (r'^Rooftop class\b', 'Clase en la azotea'), (r'\bCash only\.', 'Solo efectivo.'),
    (r'\bRooftop shala\. Drop in, no reservation needed\.', 'Shala en la azotea. Llega sin reservar.'),
    (r'\b75 minutes of class, then 30 minutes of open mat\.', '75 minutos de clase y luego 30 minutos de práctica libre.'),
    (CUR + r'(\d+) to ' + CUR + r'(\d+)\b', SYM.replace('\\', '\\\\') + r'\1 a ' + SYM.replace('\\', '\\\\') + r'\2'),
    (r'^(Con [^.]*?) and ', r'\1 y '), (r'^(Con [^.]*?) & ', r'\1 y '), (r'\bFrom their weekly schedule on Instagram\.', 'De su horario semanal en Instagram.'),
    (r'\. Free\. ', '. Gratis. '),
] + [(p[0], p[2]) for p in PLACE.get('phrases', [])]  # the phrases that name a venue of this place come from its card
# a text is "built from fixed phrases" when nothing English is left after the rules and the names are taken out
LEFT = re.compile(r'\b(the|with|and|of|for|to|at|on|in|is|are|by|from|class|free|only|their|your|no|ask|bring|book|open|join|each|every|day|night|morning)\b', re.I)


def texts(folder):
    def load(name, default):
        try:
            with open(os.path.join(folder, name), encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return default
    out, titles = [], []
    ev = load('events.json', []) + load('events-web.json', [])
    bl = load('blurbs.json', {})
    for e in ev if isinstance(ev, list) else []:
        if not isinstance(e, dict):
            continue
        titles.append(e.get('title'))
        out += [e.get('description'), e.get('blurb'), e.get('changed'), bl.get(str(e.get('event_id', '')))]
    sc = load('schedules.json', {})
    for c in sc.get('classes', []) if isinstance(sc, dict) else []:
        if isinstance(c, dict):
            titles.append(c.get('title'))
            out += [c.get('description'), c.get('blurb'), c.get('changed')]
    for h in (sc.get('hosts', {}) if isinstance(sc, dict) else {}).values():
        if isinstance(h, dict):
            out.append(h.get('about'))
    for o in load('offerings.json', []):
        if isinstance(o, dict):
            out += [o.get('title'), o.get('about'), o.get('price')]
    for c in load('causes.json', []):
        if isinstance(c, dict):
            out.append(c.get('about'))
    clean = lambda xs: sorted({str(x).strip() for x in xs if isinstance(x, str) and x.strip()})
    return clean(out), clean(titles)


def by_rule(s):
    o = s
    for a, b in RULES:
        o = re.sub(a, b, o)
    if o == s or o == s.replace(' with ', ' con '):  # the word "with" alone does not make a text Spanish: a person translates it
        return None
    rest = o
    for _, b in RULES:
        rest = rest.replace(re.sub(r'\\\d', '', b), ' ')
    rest = re.sub(r'(Con|y|a) [A-ZÀ-Ý][\wÀ-ÿ\'’]*( [A-ZÀ-Ý][\wÀ-ÿ\'’]*)*', '', rest)  # teachers' names
    # a plain lowercase word that no fixed phrase produced is English that is left over
    return None if LEFT.search(rest) or re.search(r"(?<![\w$@.'’-])[a-zà-ÿ]{3,}", rest) else o


def main():
    folder = sys.argv[1]
    check = '--check' in sys.argv
    path = os.path.join(folder, 'es.json')
    try:
        with open(path, encoding='utf-8') as f:
            es = json.load(f)
    except Exception:
        es = {}
    try:
        with open(os.path.join(folder, 'en.json'), encoding='utf-8') as f:
            en = json.load(f)
    except Exception:
        en = {}
    body, titles = texts(folder)
    added, missing = 0, []
    for s in body + titles:
        if s in es or s in en:  # a text stored in Spanish has its English in en.json and needs no Spanish
            continue
        o = by_rule(s)
        if o:
            es[s] = o
            added += 1
        else:
            missing.append(s)
    if added and not check:
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(dict(sorted(es.items())), f, ensure_ascii=False, indent=0)
    for s in missing:
        print('MISSING es|' + s)
    print(f'{len(body) + len(titles)} texts, {added} filled from fixed phrases, {len(missing)} still without Spanish')
    sys.exit(1 if check and (missing or added) else 0)


if __name__ == '__main__':
    main()
