# Qué Pasa

Community events calendar for San Marcos La Laguna and Tzununá, Lake Atitlán.
Live at https://quepasaatitlan.com (GitHub Pages serves the branch `gh-pages`; `main` holds the same commit; the custom
domain is in `CNAME`). Personal project. Printed posters in town carry the address as a QR code, so the domain must stay connected.

**This repository is the master copy of the app and of its data.** Whoever changes something, changes it here and saves
with `python3 -I tools/save.py "<who>" "<what changed>"`, which checks the data, fills the Spanish texts, rebuilds the
share pages, records the run in `status.json` and pushes `main` and `gh-pages` together.

## One app, many places

The app and the tools are the same for every Qué Pasa place. Everything that belongs to one place is in its **place card**, `place.json`:
towns (with full names and map positions), web address, region, time zone and hours from UTC, money sign, the WhatsApp group's name,
the line under the name in both languages, phrase rules that name a local venue, and under `ops` the settings the scheduled runs use.

- `tools/place.py` copies the card into `index.html` (the line `const PLACE=...`, the title and description, and the texts between
  `<!--P:key-->` and `<!--/P-->`) and writes `manifest.webmanifest`. `python3 -I tools/place.py --check` fails when the app does not match
  the card, or when a town's name, the web address, the region or the time zone is written in the app outside those spots.
- In the app use `PLACE`, `TOWNS`, `townFull()`, `SYM`; in a tool use `load_card()` from `tools/place.py`. Never write a place's words into shared files.
- A second place is built by copying the app and tools, giving it its own `place.json` and data files, and running `tools/place.py`.
  `tools/flows.py URL --card path/to/place.json` walks through that place's site.
- `places.json` lists every place. This repository is the first place and the master copy. The scheduled runner works through all places, one after the other.
- `tasks/` is shared too. Its files use words such as TOWNS and SITE for the card's values (explained in `tasks/runner.md`). Only `tasks/local.md` differs per place.
- `tools/sync.py <master clone> <other clone>` brings the shared files into another place; `tools/save.py ... --shared <master clone>` saves them there and refuses any file that is not exactly the master's.
- The header drawing (three peaks over water) is the same for every place.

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

## What people send in

The site's forms (add a venue, add an event, a photo of a poster, update my page, report a fault) all post to one Google Form, set in `hostform.json`, which files
rows in the tab `hosts` of the inbox sheet. Pictures are made small in the browser and sent as rows of base64 text (`PICTURE: ...`). `tools/inbox.py` reads the
downloaded sheet and puts the pictures back together. Events and poster photos are handled by the web scan; updates, reports and new places by the daily review.
Pictures from hosts are never published by a scheduled run: Tyler approves them in his chat.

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
`inbox.py` what people sent in, with pictures · `render.py` page text and picture of a page that plain fetching cannot read · `site.py` builds this folder from a working copy of the app.
