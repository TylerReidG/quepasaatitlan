"""Builds the public site copy of Qué Pasa from the app folder: python3 -I site.py APP_DIR SITE_DIR"""
import sys, os, re, shutil, json
app, site = sys.argv[1], sys.argv[2]
os.makedirs(site + '/posters', exist_ok=True)
s = open(app + '/index.html', encoding='utf-8').read()
s, n = re.subn(r'<meta name="claude:search"[^>]*>\n', '', s); assert n == 1
head = ('<meta name="robots" content="noindex, nofollow">\n'
        '<meta name="description" content="All events in San Marcos La Laguna and Tzununá, Lake Atitlán, in one calendar.">\n'
        '<meta name="theme-color" content="#ead9bd">\n'
        '<link rel="manifest" href="manifest.webmanifest">\n'
        '<link rel="icon" href="icon-192.png">\n'
        '<link rel="apple-touch-icon" href="icon-180.png">\n'
        '<meta name="apple-mobile-web-app-title" content="Qué Pasa">\n')
a = '<link rel="preconnect" href="https://fonts.googleapis.com">'
assert s.count(a) == 1
s = s.replace(a, head + a + '\n<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>')
open(site + '/index.html', 'w', encoding='utf-8').write(s)
for f in ['events.json', 'events-web.json', 'blurbs.json', 'contacts.json', 'contacts-venues.json', 'posters.json', 'schedules.json', 'hostform.json', 'analytics.json', 'offerings.json', 'venues.json', 'venues.html', 'sw.js', 'pins.json', 'es.json', 'en.json', 'photos.json']:
    if os.path.exists(app + '/' + f): shutil.copyfile(app + '/' + f, site + '/' + f)
if os.path.isdir(app + '/photos'): shutil.copytree(app + '/photos', site + '/photos', dirs_exist_ok=True)
if os.path.isdir(app + '/print'): shutil.copytree(app + '/print', site + '/print', dirs_exist_ok=True)
if os.path.isdir(app + '/lib'): shutil.copytree(app + '/lib', site + '/lib', dirs_exist_ok=True)
for f in os.listdir(app + '/posters'):
    if re.fullmatch(r'[A-Za-z0-9-]+\.(jpg|png|webp)', f):
        shutil.copyfile(app + '/posters/' + f, site + '/posters/' + f)
json.dump({"name": "Qué Pasa San Marcos", "short_name": "Qué Pasa", "start_url": "./", "scope": "./", "display": "standalone",
           "background_color": "#f6f1e7", "theme_color": "#ead9bd",
           "icons": [{"src": "icon-192.png", "sizes": "192x192", "type": "image/png"}, {"src": "icon-512.png", "sizes": "512x512", "type": "image/png"}]},
          open(site + '/manifest.webmanifest', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
import subprocess
subprocess.run([sys.executable, '-I', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sharepages.py'), site], check=True)
