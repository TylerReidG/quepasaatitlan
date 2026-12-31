# Qué Pasa: ideas and small defects

The weekly improvement run keeps this list. One line per idea: the date it was added, the idea, why it helps a visitor
or a host, and how big it is (small, medium, large). Tyler can write "no" in front of a line to veto it, or "yes" to
ask for it sooner. The run builds at most one small idea a week, and only one that has been on this list for 7 days
or more without a "no". Medium and large ideas wait for Tyler.

## Open

- 2026-12-20 | A venue can type its weekly schedule into "Add your venue" when it has no page of its own | helps venues that do not advertise online, such as La Cambalacha | medium
- 2026-12-20 | Show a venue's monthly visit count on its page | hosts see that the calendar sends them people; needs the counter's public setting | small
- 2026-12-20 | Map pins for the 8 venues that OpenStreetMap does not know | visitors find the place | small
- 2026-12-20 | Switch language without reloading the page | the switch feels instant on slow phones too | medium
- 2026-12-20 | Spanish text on the share preview pages when the sharer uses Spanish | Spanish speakers see the preview in their language | small
- 2026-12-23 | A plain list view for a busy day, next to the timetable view | with "All" on, 20 or more classes share an afternoon on a phone, so cards lie on top of each other and names are cut | medium
- 2026-12-23 | Show three days side by side on a wide screen | a visitor on a laptop sees more of the week; most of the screen is empty now | medium
- 2026-12-23 | Defect: the venue pictures tool can take one venue for a new one when its name is written with and without an accent (Atitlan Eco Retreat this week) and then writes over that venue's picture; the picture was put back by hand | a venue keeps the picture that was chosen for it | small
- 2026-12-30 | Defect: the walk-through check "home-screen invitation appears after two minutes of use" fails on the live site (twice on 30 December), and passes on a local copy. The invitation itself works: on the live site it showed 4 times out of 4 by hand. The check sets the use counter and reloads the page; on the slower live site the open page writes its own lower count over it before the reload. The check needs a small change (set the counter in a way the open page cannot write over), and a scheduled run may not change a check | the daily audit shows a real fault, not a fault of the test | small
- 2026-12-30 | On the Hosts page, list the venues with regular classes first and the hosts of a single event after them | the list now opens with names of people who run one event, so a visitor who looks for a place to practise scrolls far to find it | medium
- 2026-12-30 | On the page of an event that is over, show one line "This event has ended" (for a weekly class, with its next date) | a visitor who opens an old shared link sees at once that it is over | small
- 2026-12-30 | On a phone, show the place's line under the name (which towns the calendar covers) at the first visit; it shows on wide screens only | a visitor who scans a poster's QR code sees at once which towns are covered | small

## Done

- 2026-12-20 | A poster per venue with its name, photo and QR code, and no dates on it | venues can print their own and it never goes out of date
- 2026-12-30 | Late at night, when nothing more starts today, one line "Nothing more starts today. See tomorrow" at the foot of the calendar opens the next day at its first event | a visitor who opens the site at night sees an empty evening and may think nothing is listed
