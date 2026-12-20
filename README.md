# Qué Pasa

Community events calendar for San Marcos La Laguna and Tzununá, Lake Atitlán.
Live at https://quepasaatitlan.com (GitHub Pages serves the branch `gh-pages`; `main` holds the same commit; the custom
domain is in `CNAME`). Personal project. Printed posters in town carry the address as a QR code, so the domain must stay connected.

**This repository is the master copy of the app and of its data.** Whoever changes something, changes it here and saves
with `python3 -I tools/save.py "<who>" "<what changed>"`, which checks the data, fills the Spanish texts, rebuilds the
share pages, records the run in `status.json` and pushes `main` and `gh-pages` together.

## The app

- `index.html` is the whole app. `sw.js` keeps the last schedule on the phone for weak signal. `venues.html` is the master list of venues as a page.
- `lib/` holds the QR code and map libraries. `e/<key>/` holds one small page per event, so a shared link shows the event's name in WhatsApp (built by `tools/sharepages.py`).

## The data (root folder)

- `events.json`: events from the WhatsApp group and Instagram, copied from the Google Sheet "Qué Pasa inbox", tab `events`.
- `events-web.json`: events found on venues' own pages and on flyers.
- `schedules.json`: regular classes per venue (`classes`) and a note per venue (`hosts`).
- `offerings.json`: practitioners and services with no fixed dates.
- `venues.json`: the master list of venues, with where each one posts its schedule and whether it is in the app.
- `es.json`: the Spanish of every stored text. `en.json`: the English of a text that was stored in Spanish. The app only looks texts up.
- `photos.json` and `photos/`: up to 3 pictures per venue, from the venue's own page. `posters.json`, `posters/`: event posters.
- `blurbs.json`, `contacts.json`, `contacts-venues.json`: a short line and a contact per event id. `pins.json`: map pins. `sources.json`: pages hosts sent in.
- `print/`: one poster (PDF) per venue with this week's schedule, made new each week by `tools/venueposter.py`.
- `status.json`: when each scheduled run last saved and what it changed. `ideas.md`: the list of ideas and small defects.

## Who keeps it current

Claude scheduled tasks in the cloud, each working in a fresh clone and saving with `tools/save.py`:

| Task | When (Guatemala) | What it does |
| --- | --- | --- |
| Qué Pasa events sync | 7:37 and 14:37 | Sheet tab `events` to `events.json`, with posters |
| Qué Pasa web scan | 6:13, 13:13, 19:13 | Venue pages to `events-web.json` and `schedules.json`; practitioners; link check |
| Qué Pasa daily review | 11:17 | Clears stale and out-of-area entries, takes in Instagram classes, checks visitor reports and host update requests, checks venues, checks that the other runs saved |
| Qué Pasa site audit | 15:26 | Walks through the live site (`tools/flows.py`) and checks every outside link; reports only |
| Qué Pasa weekly improvement | Wednesday night | Fixes failed checks and small defects, builds one small idea from `ideas.md`, makes the venue posters and venue pictures |

Grok (another assistant) reads the WhatsApp events group and the venues' Instagram pages and writes the Google Sheet. Nothing here writes to that sheet.

## Tools

`flows.py` walk-through test of the site at phone size · `linkcheck.py` outside links · `translate.py` Spanish texts ·
`sharepages.py` share pages · `photos.py` venue pictures · `venueposter.py` venue posters · `poster.py` one event poster ·
`render.py` page text and picture of a page that plain fetching cannot read · `site.py` builds this folder from a working copy of the app.
