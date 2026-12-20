# Qué Pasa

Community events calendar for San Marcos La Laguna and Tzununá, Lake Atitlán.
Live at https://quepasaatitlan.com (GitHub Pages, custom domain in `CNAME`). Personal project.

- `index.html` is the whole app. It loads the data files beside it.
- `events.json` comes from the WhatsApp inbox sheet. `events-web.json` comes from venue pages and flyers.
- `posters.json`, `blurbs.json`, `contacts.json` and `contacts-venues.json` add a poster, a short description and a contact to an event, by event id.
- `posters/` holds the event posters.

The data files are kept up to date by Claude scheduled tasks in the cloud, which push here directly.
Printed posters in town carry the address as a QR code, so the domain must stay connected.
