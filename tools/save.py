#!/usr/bin/env python3
"""Qué Pasa: the one command that checks, builds and saves a change to the site.

    python3 -I tools/save.py "<task name>" "<one line: what changed>" [--code] [--dry]
    python3 -I tools/save.py "shared update" "<one line>" --shared <clone of the first place>

Run it in a clone of the site's repository after editing the data files in the clone's root folder. It:
  1. checks that every data file is valid and has not shrunk by accident, that every event is in a town on the place card
     (place.json), and that the app still matches the card (tools/place.py --check);
  2. checks that only files this kind of run may touch were changed (data, posters, photos, share pages, print files;
     with --code also index.html, sw.js, venues.html, tools/ and ideas.md; place.json and tasks/ only from the chat with Tyler);
  3. sets deep links (tools/deeplinks.py: a class's button opens that exact class on the host's site) and fills the saved Spanish texts (tools/translate.py). If a text still has no Spanish it stops with exit code 2 and
     lists the texts: add each one to es.json (or, for a text that is itself Spanish, its English to en.json), then run again;
  4. rebuilds the share pages (tools/sharepages.py);
  5. records the run in status.json, commits, and pushes the same commit to main and gh-pages (GitHub Pages serves gh-pages).
It never force-pushes. If the branch moved, it rebases once. If that does not work it stops with exit code 3: clone again
and apply the change to the fresh files. The last line it prints is "SAVED <commit>" or "NOT SAVED: <why>".
"""
import datetime, json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, 'tools')
sys.path.insert(0, TOOLS)
sys.dont_write_bytecode = True
from place import load_card
PLACE = load_card(ROOT)
TOWNS = [t['name'] for t in PLACE['towns']]
DATA_OK = re.compile(r'^(events|events-web|blurbs|contacts|contacts-venues|schedules|sources|offerings|venues|posters|es|en|photos|pins|causes|status)\.json$'
                     r'|^posters/[A-Za-z0-9-]+\.(jpg|png|webp)$|^photos/[A-Za-z0-9-]+\.(jpg|png|webp)$|^people/[A-Za-z0-9-]+\.(jpg|png|webp)$'
                     r'|^e/|^404\.html$|^print/[a-z0-9-]+\.pdf$|^print/index\.json$')
CODE_OK = re.compile(r'^(index\.html|sw\.js|venues\.html|ideas\.md|README\.md)$|^tools/[A-Za-z0-9_.-]+\.py$')


def git(*a, check=True):
    r = subprocess.run(['git', '-C', ROOT, *a], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError('git ' + ' '.join(a[:3]) + ': ' + (r.stderr or r.stdout).strip()[:400])
    return r


def stop(code, why):
    print('NOT SAVED: ' + why)
    sys.exit(code)


def load(name):
    with open(os.path.join(ROOT, name), encoding='utf-8') as f:
        return json.load(f)


def head(name):
    r = git('show', 'HEAD:' + name, check=False)
    try:
        return json.loads(r.stdout) if r.returncode == 0 else None
    except Exception:
        return None


def check_data():
    shapes = {'events.json': list, 'events-web.json': list, 'offerings.json': list, 'blurbs.json': dict, 'contacts.json': dict,
              'contacts-venues.json': dict, 'schedules.json': dict, 'venues.json': dict, 'posters.json': dict, 'es.json': dict,
              'en.json': dict, 'causes.json': list, 'photos.json': dict, 'sources.json': dict}
    got = {}
    for name, kind in shapes.items():
        if not os.path.exists(os.path.join(ROOT, name)):
            if name in ('sources.json', 'en.json', 'causes.json'):
                continue
            stop(1, name + ' is missing')
        try:
            got[name] = load(name)
        except Exception as e:
            stop(1, f'{name} is not valid JSON ({e})')
        if not isinstance(got[name], kind):
            stop(1, f'{name} must be a JSON {"array" if kind is list else "object"}')
    sc, ve = got['schedules.json'], got['venues.json']
    if not isinstance(sc.get('classes'), list) or not isinstance(sc.get('hosts'), dict):
        stop(1, 'schedules.json must have "classes" (array) and "hosts" (object)')
    if not isinstance(ve.get('venues'), list):
        stop(1, 'venues.json must have "venues" (array)')
    # nothing may shrink by accident: a run that loses a third of a file has gone wrong
    def size(name, j):
        return len(j['classes']) if name == 'schedules.json' else len(j['venues']) if name == 'venues.json' else len(j)
    for name in ('events.json', 'events-web.json', 'schedules.json', 'venues.json', 'es.json', 'offerings.json'):
        old = head(name)
        if old is None:
            continue
        try:
            a, b = size(name, old), size(name, got[name])
        except Exception:
            continue
        floor = a if name == 'venues.json' else a * 0.6 if name in ('events.json', 'events-web.json', 'schedules.json') else a * 0.8
        if a >= 5 and b < floor:
            stop(1, f'{name} went from {a} to {b} entries. That looks like lost data, so nothing was saved. If it is right, save in two smaller steps.')
    if len(got['events.json']) < 1 and head('events.json'):
        stop(1, 'events.json holds no event')
    # a fundraiser shows only with a real page, a named receiver and the day its page was last looked at; Tyler approves each new one
    old = {str(c.get('id')): (c.get('url'), c.get('receiver')) for c in head('causes.json') or [] if isinstance(c, dict)}
    for c in got.get('causes.json', []):
        if not isinstance(c, dict) or not all(str(c.get(k, '')).strip() for k in ('id', 'name', 'about', 'receiver')) or not re.fullmatch(r'https://[^\s"<>]+', str(c.get('url', ''))) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(c.get('checked', ''))):
            stop(1, 'a fundraiser in causes.json needs id, name, about, receiver, an https url and a checked date: ' + json.dumps(c, ensure_ascii=False)[:160])
        if old.get(str(c['id'])) != (c['url'], c['receiver']) and sys.argv[1] != 'Claude in chat':
            stop(4, 'only Tyler approves a new fundraiser or a new donation link: take out ' + str(c['name'])[:60] + ' and name it in the report')
    towns = set(TOWNS) | {''}
    bad = [str(e.get('title'))[:40] for e in got['events.json'] + got['events-web.json'] if isinstance(e, dict) and str(e.get('town', '')) not in towns]
    bad += [str(c.get('title'))[:40] for c in sc['classes'] if isinstance(c, dict) and str(c.get('town', '')) not in TOWNS]
    if bad:
        stop(1, 'only ' + ' and '.join(TOWNS) + ' belong on the calendar; fix or remove: ' + '; '.join(bad[:6]))
    for e in got['events.json'] + got['events-web.json']:
        if not isinstance(e, dict) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(e.get('date', ''))) or not str(e.get('title', '')).strip():
            stop(1, 'an event has no title or no YYYY-MM-DD date: ' + json.dumps(e, ensure_ascii=False)[:160])


def changed_paths():
    out = git('status', '--porcelain', '-uall').stdout.splitlines()
    return [l[3:].split(' -> ')[-1].strip('"') for l in out if l.strip()]


def main():
    av, master = sys.argv[1:], None
    if '--shared' in av:
        i = av.index('--shared')
        master = os.path.abspath(av[i + 1]) if len(av) > i + 1 else stop(1, 'give the clone of the first place after --shared')
        del av[i:i + 2]
    args = [a for a in av if not a.startswith('--')]
    if len(args) < 2:
        stop(1, 'give the task name and a one-line note')
    task, note = args[0][:60], ' '.join(args[1].split())[:300]
    code, dry = '--code' in sys.argv, '--dry' in sys.argv
    check_data()
    r = subprocess.run([sys.executable, '-I', os.path.join(TOOLS, 'place.py'), ROOT, '--check'], capture_output=True, text=True)
    if r.returncode != 0:
        stop(1, (r.stdout or r.stderr).strip()[-400:])
    # buttons open the exact class on the host's site where the host offers that (best effort, never stops a save)
    try:
        d = subprocess.run([sys.executable, '-I', os.path.join(TOOLS, 'deeplinks.py'), ROOT], capture_output=True, text=True, timeout=240)
        print((d.stdout or '').strip().splitlines()[-1] if d.stdout.strip() else 'deep links: no answer')
    except Exception:
        print('deep links: skipped')
    r = subprocess.run([sys.executable, '-I', os.path.join(TOOLS, 'translate.py'), ROOT], capture_output=True, text=True)
    missing = [l[len('MISSING es|'):] for l in r.stdout.splitlines() if l.startswith('MISSING es|')]
    if missing:
        print('These texts have no saved Spanish yet. Add each to es.json as "text": "Spanish text" (keep names of people, places and')
        print('brands; a title that is a plain description is translated). A text that is itself Spanish goes in en.json with its English.')
        for m in missing[:80]:
            print('MISSING es|' + m)
        stop(2, f'{len(missing)} texts need Spanish; add them and run this again')
    check_data()
    r = subprocess.run([sys.executable, '-I', os.path.join(TOOLS, 'sharepages.py'), ROOT], capture_output=True, text=True)
    if r.returncode != 0:
        stop(1, 'the share pages could not be built: ' + (r.stderr or r.stdout).strip()[-300:])
    paths = changed_paths()
    # tasks/ holds Tyler's saved instructions for the scheduled tasks: only the chat with Tyler may change them, never a scheduled run
    wrong = [p for p in paths if not (DATA_OK.search(p) or (code and CODE_OK.search(p)) or (code and task == 'Claude in chat' and re.search(r'^tasks/[a-z-]+\.md$|^places?\.json$|^CNAME$|^hostform\.json$|^analytics\.json$|^manifest\.webmanifest$|^tools/README\.md$|^\.gitignore$', p)))]
    if wrong and master:
        # shared files may come in only when they are exactly those of the first place, with this place's card written in
        import sync
        if git('remote', 'get-url', 'origin').stdout.strip() == subprocess.run(['git', '-C', master, 'remote', 'get-url', 'origin'], capture_output=True, text=True).stdout.strip():
            stop(4, '--shared needs the clone of another place')
        _, differ, gone = sync.differences(master, ROOT)
        ok = set(sync.shared(master)) - set(differ) | {'manifest.webmanifest'}
        wrong = [p for p in wrong if p not in ok and not (not os.path.exists(os.path.join(ROOT, p)) and p.split('/')[0] in sync.FOLDERS and p not in sync.OWN and p not in sync.shared(master))]
    if wrong:
        stop(4, 'this run may not change: ' + ', '.join(wrong[:8]) + '. Put those files back (git checkout -- <file>, or delete a new file) and run again.')
    real = [p for p in paths if p != 'status.json' and not p.startswith('e/') and p != '404.html']
    try:
        status = load('status.json')
    except Exception:
        status = {}
    runs = status.setdefault('runs', {})
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    runs[task] = {'at': now.isoformat().replace('+00:00', 'Z'), 'changed': len(real), 'note': note}
    with open(os.path.join(ROOT, 'status.json'), 'w', encoding='utf-8') as f:
        json.dump(status, f, ensure_ascii=False, indent=1)
    if dry:
        print(f'checked: {len(real)} changed files, nothing pushed (--dry)')
        return
    try:
        git('add', '-A')
        local = (now + datetime.timedelta(hours=PLACE['utc_offset_hours'])).strftime('%d %b %H:%M')
        git('-c', 'user.name=Claude', '-c', 'user.email=noreply@anthropic.com', 'commit', '-q', '-m', f'{task}, {local}: {note}'[:200])
        for attempt in (1, 2):
            a = git('-c', 'push.negotiate=true', 'push', '-q', 'origin', 'HEAD:main', check=False)
            if a.returncode == 0:
                break
            if attempt == 2:
                raise RuntimeError('push to main was refused: ' + (a.stderr or a.stdout).strip()[:300])
            git('fetch', '-q', '--depth=50', 'origin', 'main')
            rb = git('-c', 'user.name=Claude', '-c', 'user.email=noreply@anthropic.com', 'rebase', 'origin/main', check=False)
            if rb.returncode != 0:
                git('rebase', '--abort', check=False)
                stop(3, 'another run saved at the same time and the two changes touch the same lines. Clone the repository again and apply your change to the fresh files.')
        b = git('push', '-q', 'origin', 'HEAD:gh-pages', check=False)
        if b.returncode != 0:
            git('fetch', '-q', '--depth=50', 'origin', 'gh-pages', check=False)
            b = git('push', '-q', 'origin', 'HEAD:gh-pages', check=False)
            if b.returncode != 0:
                raise RuntimeError('saved on main, but the push to gh-pages (the live site) was refused: ' + (b.stderr or b.stdout).strip()[:300])
    except RuntimeError as e:
        stop(3, str(e))
    print('SAVED ' + git('rev-parse', '--short', 'HEAD').stdout.strip() + f' ({len(real)} files changed)')


if __name__ == '__main__':
    main()
