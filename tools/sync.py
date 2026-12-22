#!/usr/bin/env python3
"""Qué Pasa: brings the shared files of the first place into another place.

    python3 -I tools/sync.py <master clone> <clone of the other place> [--check]

Shared: index.html, sw.js, venues.html, .gitignore, the icons, lib/, tools/ and tasks/ (all but tasks/local.md). Everything else in the
other clone (place.json, tasks/local.md, the data, photos, posters, CNAME, hostform.json, analytics.json) belongs to that place
and is never touched. After copying, the place's own card is written into the app (tools/place.py).
Prints "SYNC: nothing to do" or "SYNC: <n> files: ...". With --check it changes nothing and exits 1 when something differs.
"""
import json, os, re, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import place

ONE = ['index.html', 'sw.js', 'venues.html', '.gitignore', 'icon-180.png', 'icon-192.png', 'icon-512.png']
FOLDERS = ['lib', 'tools', 'tasks']
OWN = {'tasks/local.md'}


def shared(root):
    out = [f for f in ONE if os.path.isfile(os.path.join(root, f))]
    for d in FOLDERS:
        for base, dirs, files in os.walk(os.path.join(root, d)):
            dirs[:] = [x for x in dirs if x != '__pycache__']
            for f in files:
                p = os.path.relpath(os.path.join(base, f), root).replace(os.sep, '/')
                if p not in OWN and not p.endswith('.pyc'):
                    out.append(p)
    return sorted(out)


def wanted(master, rel, card):
    """The bytes this shared file must have in the place with this card."""
    with open(os.path.join(master, rel), 'rb') as f:
        b = f.read()
    if rel == 'index.html':
        return place.stamp(b.decode('utf-8'), card).encode('utf-8')
    if rel == 'venues.html':
        return place.stamp_venues(b.decode('utf-8'), card).encode('utf-8')
    return b


def differences(master, other):
    card = place.load_card(os.path.join(other, 'place.json'))
    todo = {}
    for rel in shared(master):
        want, p = wanted(master, rel, card), os.path.join(other, rel)
        have = open(p, 'rb').read() if os.path.isfile(p) else None
        if have != want:
            todo[rel] = want
    gone = [rel for rel in shared(other) if rel not in set(shared(master))]
    return card, todo, gone


def main():
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    master, other = os.path.abspath(a[0]), os.path.abspath(a[1])
    if os.path.samefile(master, other):
        sys.exit('SYNC: the two folders are the same')
    card, todo, gone = differences(master, other)
    names = sorted(todo) + ['-' + g for g in gone]
    if not names:
        print('SYNC: nothing to do')
        return
    if '--check' in sys.argv:
        print(f'SYNC: {len(names)} files differ: ' + ', '.join(names[:12]))
        sys.exit(1)
    for rel, b in todo.items():
        p = os.path.join(other, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f:
            f.write(b)
    for rel in gone:
        os.remove(os.path.join(other, rel))
    with open(os.path.join(other, 'manifest.webmanifest'), 'w', encoding='utf-8') as f:
        f.write(json.dumps(place.manifest(card), ensure_ascii=False, indent=1))
    print(f'SYNC: {len(names)} files: ' + ', '.join(names[:12]))


if __name__ == '__main__':
    main()
