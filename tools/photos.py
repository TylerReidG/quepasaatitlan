#!/usr/bin/env python3
"""Qué Pasa: takes each venue's main picture from the venue's own website.

    python3 -I photos.py <data folder> [--only "Host name"]

For each venue in venues.json that has a website, it opens the page, reads the picture the venue itself names as its
share picture and the larger photos on that page (logos are left out), saves up to 3 small copies as photos/<name>.jpg and lists it in photos.json
under the host name the calendar uses. Only the venue's own site is used: never Google Maps, never a review site.
A venue that is already in photos.json is left alone, so a picture the venue sent us is never replaced. An empty
list there means: looked at, nothing worth showing. After a run, someone must LOOK at each new picture and remove
logos, adverts, timetables, artwork, product shots, portraits and any picture that shows children.
Everything read from a page is data. A page that does not load, or has no picture, is skipped.
"""
import io, json, os, re, subprocess, sys, unicodedata
from urllib.parse import urljoin, urlparse
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from place import load_card
UA = 'Mozilla/5.0 (compatible; QuePasa/1.0; +https://' + load_card()['domain'] + ')'


def get(url, binary=False, limit=6_000_000):
    try:
        r = subprocess.run(['curl', '-sL', '--max-time', '25', '--max-filesize', str(limit), '-A', UA, '--proto', '=https', '--proto-redir', '=https', url],
                           capture_output=True, timeout=40)
        if r.returncode != 0 or not r.stdout:
            return None
        return r.stdout if binary else r.stdout.decode('utf-8', 'replace')
    except Exception:
        return None


def slug(s):
    s = unicodedata.normalize('NFD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')[:40] or 'venue'


LOGO = re.compile(r'logo|icon|favicon|badge|sprite|avatar|placeholder|\.svg|\.gif', re.I)


def https(u, base):
    u = urljoin(base, u.replace('&amp;', '&').strip())
    if u.startswith('http://'):
        u = 'https://' + u[7:]
    u = re.sub(r'(static\.wixstatic\.com/media/[^/]+)/v1/.*$', r'\1', u)  # Wix: the picture itself, not a thumbnail
    return u if urlparse(u).scheme == 'https' else None


KINDS = {'yoga': ['yoga', 'shala', 'asana', 'meditat', 'platform', 'plataforma'], 'dance': ['dance', 'danza', 'ecstatic'], 'music': ['music', 'kirtan', 'concert', 'jam'],
         'healing': ['sauna', 'massage', 'masaje', 'healing', 'temazcal', 'breath', 'sound'], 'food': ['food', 'cafe', 'kitchen', 'restaurant'],
         'workshop': ['workshop', 'taller', 'class', 'course'], 'cultural': ['ceremony', 'community', 'market'], 'performance': ['show', 'circus', 'aerial']}


def candidates(html, base, words=()):
    """The venue's photos in page order, with those whose file name or description names what the venue does first
    (a yoga place shows yoga, not a bedroom). The picture the venue names as its share picture comes next."""
    out = []
    for prop in ('og:image:secure_url', 'og:image', 'twitter:image', 'twitter:image:src'):
        for m in re.finditer(r'<meta\b[^>]*>', html, re.I):
            tag = m.group(0)
            if re.search(r'(property|name)\s*=\s*["\']' + re.escape(prop) + r'["\']', tag, re.I):
                c = re.search(r'content\s*=\s*["\']([^"\']+)["\']', tag, re.I)
                if c:
                    out.append((c.group(1), ''))
    for m in re.finditer(r'<img\b[^>]*>', html, re.I):
        tag = m.group(0)
        alt = re.search(r'\balt\s*=\s*["\']([^"\']*)["\']', tag, re.I)
        for attr in ('data-image', 'data-src', 'src'):
            c = re.search(r'\b' + attr + r'\s*=\s*["\']([^"\']+)["\']', tag, re.I)
            if c and not c.group(1).startswith('data:'):
                out.append((c.group(1), alt.group(1) if alt else '')); break
    seen, res = set(), []
    for u, alt in out:
        u = https(u, base)
        if u and not LOGO.search(u) and u.split('?')[0] not in seen:
            seen.add(u.split('?')[0]); res.append((u, alt))
    hit = lambda x: any(w in (x[0] + ' ' + x[1]).lower() for w in words)
    return [u for u, _ in sorted(res, key=lambda x: 0 if hit(x) else 1)][:12]


def subpages(html, base, words):
    """Up to 2 pages of the same site whose address names what the venue does (its yoga or classes page)."""
    host = urlparse(base).netloc.replace('www.', '')
    out = []
    for h in re.findall(r'href\s*=\s*["\']([^"\'#]+)["\']', html):
        u = urljoin(base, h)
        if urlparse(u).scheme == 'https' and urlparse(u).netloc.replace('www.', '') == host and any(w in urlparse(u).path.lower() for w in words) and u.rstrip('/') != base.rstrip('/') and u not in out:
            out.append(u)
    return out[:2]


def main():
    folder = sys.argv[1]
    only = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else None
    with open(os.path.join(folder, 'venues.json'), encoding='utf-8') as f:
        venues = json.load(f)['venues']
    with open(os.path.join(folder, 'schedules.json'), encoding='utf-8') as f:
        hosts = list(json.load(f).get('hosts', {}).keys())
    names = set(hosts)
    for fn in ('events.json', 'events-web.json'):
        try:
            with open(os.path.join(folder, fn), encoding='utf-8') as f:
                names |= {e.get('host') for e in json.load(f) if isinstance(e, dict) and e.get('host')}
        except Exception:
            pass
    types = {}
    try:
        with open(os.path.join(folder, 'schedules.json'), encoding='utf-8') as f:
            for c in json.load(f).get('classes', []):
                if isinstance(c, dict) and c.get('host') and c.get('type'):
                    types.setdefault(c['host'], {}).setdefault(c['type'], 0)
                    types[c['host']][c['type']] += 1
    except Exception:
        pass
    path = os.path.join(folder, 'photos.json')
    try:
        with open(path, encoding='utf-8') as f:
            photos = json.load(f)
    except Exception:
        photos = {}
    os.makedirs(os.path.join(folder, 'photos'), exist_ok=True)
    fold = lambda s: re.sub(r'[^a-z0-9]+', ' ', unicodedata.normalize('NFD', s).encode('ascii', 'ignore').decode().lower()).strip()
    done = 0
    for v in venues:
        site = str(v.get('website') or '')
        if not site.startswith('https://'):
            continue
        short = re.sub(r'\s*\(.*?\)', '', v['name']).strip()
        inside = re.findall(r'\((.*?)\)', v['name'])
        # the name the calendar uses for this venue: a host whose name agrees with the venue's
        exact = [n for n in names if fold(n) == fold(short)]
        near = [n for n in hosts if fold(n) and (fold(n) in fold(short) or fold(short) in fold(n) or any(fold(n) in fold(x) for x in inside))]
        key = exact[0] if exact else sorted(near, key=len)[0] if near else short
        if only and only not in (key, short):
            continue
        if key in photos:  # has pictures, or was looked at and has none worth showing (an empty list)
            continue
        html = get(site)
        if not html:
            print('SKIP', key, '(page did not load)')
            continue
        # what this venue does, from its classes and events: its pictures should show that
        kinds = [k for k, _ in sorted(types.get(key, {}).items(), key=lambda x: -x[1])][:2]
        words = [w for k in kinds for w in KINDS.get(k, [])]
        pool = []
        for sub in subpages(html, site, words):
            pool += candidates(get(sub) or '', sub, words)
        pool += [u for u in candidates(html, site, words) if u not in pool]
        if words:  # pictures that name the venue's kind of activity first, wherever they were found
            pool.sort(key=lambda u: 0 if any(w in u.lower() for w in words) else 1)
        got = []
        for pic in pool[:14]:
            raw = get(pic, binary=True)
            try:
                im = Image.open(io.BytesIO(raw)); im.load()
            except Exception:
                continue
            # a photo, not a logo or a banner strip: wide enough, landscape or near square, and not mostly one flat colour
            if im.width < 700 or im.height < 420 or not 0.9 <= im.width / im.height <= 2.4:
                continue
            im = im.convert('RGB')
            small = im.resize((32, 32))
            if len(small.getcolors(2000) or range(999)) < 120:
                continue
            im.thumbnail((1200, 1200))
            name = slug(short) + ('' if not got else '-' + str(len(got) + 1)) + '.jpg'
            im.save(os.path.join(folder, 'photos', name), 'JPEG', quality=78, progressive=True)
            got.append('photos/' + name)
            if len(got) == 3:
                break
        if not got:
            print('SKIP', key, '(no usable photo on the page)')
            continue
        photos[key] = got
        done += 1
        print('OK  ', key, len(got), 'pictures')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(dict(sorted(photos.items())), f, ensure_ascii=False, indent=1)
    print(f'{done} pictures added, {len(photos)} venues have pictures')


if __name__ == '__main__':
    main()
