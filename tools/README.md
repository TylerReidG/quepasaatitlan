# Tools

- `flows.py`: the visitor walk-through audit. `python3 tools/flows.py https://quepasaatitlan.com/` opens the site at phone size with touch input
  and checks the first screen, today's view, scrolling, swipes, event details, filters, Hosts, Add event and the home-screen invitation.
  It prints PASS or FAIL per check and exits 1 if any check fails. Needs Python Playwright with Chromium.
- `site.py`: builds the site copy from the app folder (adds the icons' links, the manifest and `noindex`).

Run the audit before every change to `index.html`, and after it is live.
