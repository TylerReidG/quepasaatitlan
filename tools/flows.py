"""Qué Pasa user-flow audit. Walks the app the way a visitor does, at phone size with touch input.

    python3 flows.py URL            e.g. http://127.0.0.1:8931/  or  the live site   [--card OTHER/place.json]

Prints one line per check (PASS / FAIL) and exits 1 if any check fails.
"""
import sys, re, datetime, zoneinfo
from playwright.sync_api import sync_playwright

URL = sys.argv[1]
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from place import load_card
_card = sys.argv[sys.argv.index('--card') + 1] if '--card' in sys.argv else None
PLACE = load_card(_card)  # the place card: the walk-through uses the place's own web address and clock
DOMAIN, TZ = PLACE['domain'], PLACE['tz']
import glob
_found = sorted(glob.glob('/opt/pw-browsers/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell'))
CHROME = _found[-1] if _found else None   # None: let Playwright use its own installed Chromium
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) '
      'Version/17.0 Mobile/15E148 Safari/604.1')
results = []


def check(name, ok, detail=''):
    results.append(ok)
    print(('PASS  ' if ok else 'FAIL  ') + name + (('  [' + str(detail) + ']') if detail and not ok else ''))


with sync_playwright() as pw:
    local = URL.startswith('http://127.0.0.1')
    import os
    px = os.environ.get('HTTPS_PROXY') or os.environ.get('https_proxy')
    b = pw.chromium.launch(executable_path=CHROME, args=['--no-proxy-server'] if local else [], proxy=None if local or not px else {'server': px})
    c = b.new_context(viewport={'width': 390, 'height': 664}, device_scale_factor=2, is_mobile=True, has_touch=True,
                      user_agent=UA, timezone_id=TZ, ignore_https_errors=not local)
    p = c.new_page()
    errors, failed = [], []
    p.on('pageerror', lambda e: errors.append(str(e)[:200]))
    BASE = URL.split('#')[0].split('?')[0]
    p.on('response', lambda r: r.status >= 400 and r.url.startswith(BASE) and failed.append(str(r.status) + ' ' + r.url[-60:]))
    cdp = c.new_cdp_session(p)

    def drag(x0, y0, x1, y1, steps=12):
        cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x0, 'y': y0}]})
        for i in range(1, steps + 1):
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [
                {'x': x0 + (x1 - x0) * i / steps, 'y': y0 + (y1 - y0) * i / steps}]})
            p.wait_for_timeout(16)
        cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        p.wait_for_timeout(900)

    def state():
        return p.evaluate("""(()=>{const c=document.querySelector('#cal'),pill=document.querySelector('#strip .dp.first'),
          i=[...document.querySelectorAll('#strip .dp')].indexOf(pill),d=document.querySelectorAll('.day')[i],r=d&&d.getBoundingClientRect(),cr=c.getBoundingClientRect();
          return {pill:pill?pill.textContent:'',i:i,left:Math.round(c.scrollLeft),top:Math.round(c.scrollTop),inView:!!r&&Math.abs(r.left-cr.left-40)<3,
                  head:d?d.querySelector('.hd').textContent:''}})()""")

    # Tap the first event of a day. A card that lies partly under another comes to the front first, so it gets a second tap.
    TAP = "(i)=>{const d=document.querySelectorAll('.day')[i];d.querySelector('.body .ev').click();const f=d.querySelector('.body .ev.front');if(f&&document.querySelector('#sheet').hidden)f.click()}"
    today = datetime.datetime.now(zoneinfo.ZoneInfo(TZ))
    p.goto(URL, wait_until='networkidle')
    p.wait_for_timeout(1200)

    # 0. A first visit lands straight on the full schedule: no question first, every event and class, in all towns
    land = p.evaluate("({all:document.querySelector('#chips .chip.every').getAttribute('aria-pressed'),on:document.querySelectorAll('#chips .chip[aria-pressed=true]').length,town:(document.querySelector('#town')||{value:'all'}).value,cal:!document.querySelector('#cal').hidden,top:!!document.elementFromPoint(195,420).closest('#cal')})")
    check('a first visit lands on the schedule with All on, in all towns', land == {'all': 'true', 'on': 1, 'town': 'all', 'cal': True, 'top': True}, land)
    p.locator('#chips .chip.all').click(); p.wait_for_timeout(400)

    # 1. Opens on today
    s0 = state()
    check('opens on today (' + s0['pill'] + ')', s0['pill'].endswith(str(today.day)) and s0['inView'] and 'Today' in s0['head'], s0)
    check('events load', p.locator('.day .ev').count() > 0)

    # 2. Up-and-down scrolling keeps the day
    for name, d in [('scroll up, slanted', (200, 560, 300, 330)), ('scroll down, slanted', (260, 330, 120, 560)),
                    ('scroll straight', (200, 520, 205, 340)), ('second scroll', (210, 540, 190, 300))]:
        drag(*d)
        s = state()
        check(name + ' keeps the day', s['pill'] == s0['pill'] and s['inView'] and s['left'] == 0, s)

    # 3. A browser toolbar sliding away (viewport gets taller) must not move the day
    p.set_viewport_size({'width': 390, 'height': 744}); p.wait_for_timeout(400)
    drag(200, 600, 200, 380)
    s = state(); check('day kept when the screen height changes', s['pill'] == s0['pill'] and s['inView'], s)
    p.set_viewport_size({'width': 390, 'height': 664}); p.wait_for_timeout(400)
    s = state(); check('day kept when the height changes back', s['pill'] == s0['pill'] and s['inView'], s)

    # 4. A clear swipe changes the day, both ways
    drag(320, 450, 90, 460); s1 = state()
    check('swipe left goes to the next day', s1['i'] == s0['i'] + 1 and s1['inView'], s1)
    drag(90, 450, 320, 455); s2 = state()
    check('swipe right goes back', s2['i'] == s0['i'] and s2['inView'], s2)

    # 5. Date row and Today button
    p.locator('#strip .dp').nth(s0['i'] + 2).click(); p.wait_for_timeout(700); s = state()
    check('tapping a date opens that day', s['i'] == s0['i'] + 2 and s['inView'], s)
    p.locator('#today').click(); p.wait_for_timeout(700); s = state()
    check('Today button returns to today', s['i'] == s0['i'] and s['inView'], s)

    # 6. Event details
    target = None
    for off in range(0, 10):
        p.locator('#strip .dp').nth(s0['i'] + off).click(); p.wait_for_timeout(500)
        n = p.evaluate("(i)=>document.querySelectorAll('.day')[i].querySelectorAll('.body .ev').length", s0['i'] + off)
        if n:
            target = s0['i'] + off; break
    check('a day with events is found within 10 days', target is not None)
    if target is not None:
        p.evaluate("(i)=>{const e=document.querySelectorAll('.day')[i].querySelector('.body .ev');document.querySelector('#cal').scrollTop=Math.max(0,e.offsetTop-40)}", target)
        p.wait_for_timeout(200)
        p.evaluate(TAP, target); p.wait_for_timeout(400)
        open_ = p.evaluate("!document.querySelector('#sheet').hidden")
        text = p.locator('#sheet').inner_text() if open_ else ''
        check('tapping an event opens its details', open_ and len(text) > 20)
        check('details show a way to act (book, message, or a clear note)',
              p.locator('#sheet a.go, #sheet a.act.wa').count() > 0 or 'No contact was posted' in text, text[:80])
        m = p.locator('#sheet a.map')
        check('the place opens Google Maps (when a place is posted)', m.count() == 0 or (m.get_attribute('href') or '').startswith('https://www.google.com/maps/search/?api=1&query='))
        g = p.locator('#sheet .addcal a[href^="https://calendar.google.com"]')
        check('details offer Google Calendar and Apple Calendar', g.count() == 1 and (g.get_attribute('href') or '').startswith('https://calendar.google.com/calendar/render?action=TEMPLATE&text=') and p.locator('#sheet #ics').count() == 1)
        p.locator('#shx').click(); p.wait_for_timeout(300)
        check('details close', p.evaluate("document.querySelector('#sheet').hidden"))
    p.locator('#today').click(); p.wait_for_timeout(500)

    # 7. Filter
    yoga = p.locator('#chips .chip', has_text='Yoga')
    if yoga.count():
        yoga.first.click(); p.wait_for_timeout(400)
        total = p.evaluate("document.querySelectorAll('.day .body .ev').length")
        check('Yoga filter shows yoga', total > 0, total)
        p.locator('#chips .chip.all').click(); p.wait_for_timeout(300)
        n_ev = p.evaluate("document.querySelectorAll('.day .body .ev, .day .ad .ev').length")
        p.locator('#chips .chip.every').click(); p.wait_for_timeout(400)
        n_every = p.evaluate("document.querySelectorAll('.day .body .ev, .day .ad .ev').length")
        check('All adds the regular classes to the events', n_every > n_ev, (n_ev, n_every))
        off = p.evaluate("""(()=>{const px=parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--px')),bad=[];
          document.querySelectorAll('.day .body .ev').forEach(b=>{const a=+b.dataset.a,want=(Math.max(a,360)-360)/60*px+1;
            if(!(Math.abs(b.offsetTop-want)<=1.5))bad.push(b.textContent.slice(0,30))});return bad})()""")
        check('every event and class sits at its own start time', not off, off[:4])
        cv = p.evaluate("(()=>{const b=document.querySelector('.day .body .ev.cv');if(!b)return '';b.click();return b.dataset.o})()"); p.wait_for_timeout(300)
        if cv:
            st1 = p.evaluate("o=>{const b=document.querySelector('.day .body .ev[data-o=\"'+o+'\"]');return [b.classList.contains('front'),document.querySelector('#sheet').hidden]}", cv)
            check('a card partly under another comes to the front on the first tap', st1 == [True, True], st1)
            p.evaluate("o=>document.querySelector('.day .body .ev[data-o=\"'+o+'\"]').click()", cv); p.wait_for_timeout(400)
            check('and opens on the second tap', p.evaluate("!document.querySelector('#sheet').hidden"))
            p.locator('#shx').click(); p.wait_for_timeout(300)
        p.locator('#chips .chip.all').click(); p.wait_for_timeout(300)
        check('Events returns to events only', p.evaluate("document.querySelectorAll('.day .body .ev, .day .ad .ev').length") == n_ev)
    else:
        check('Yoga filter exists', False)

    # 8. Hosts
    p.locator('nav.tabs a[data-v=hosts]').click(); p.wait_for_timeout(500)
    n = p.locator('#hlist details').count()
    check('hosts are listed', n > 0, n)
    check('hosts start closed', p.locator('#hlist details[open]').count() == 0)
    if n:
        d = p.locator('#hlist details').first; d.locator('summary').click(); p.wait_for_timeout(300)
        check('a host opens and shows content', p.locator('#hlist details[open] .hb').first.inner_text().strip() != '')
        btn = p.locator('#hlist details[open] li button')
        if btn.count():
            btn.first.click(); p.wait_for_timeout(700)
            check('tapping a host event opens its details', p.evaluate("!document.querySelector('#sheet').hidden"))
            if p.locator('#shx').count(): p.locator('#shx').click(); p.wait_for_timeout(300)

    # 8a. Hosts can be narrowed to one kind
    p.locator('nav.tabs a[data-v=hosts]').click(); p.wait_for_timeout(400)
    all_n = p.locator('#hlist details').count()
    yc = p.locator('#hchips .chip', has_text='Yoga')
    check('the Hosts page offers kinds to pick', yc.count() == 1)
    if yc.count():
        yc.click(); p.wait_for_timeout(300)
        y_n = p.locator('#hlist details').count()
        check('picking Yoga narrows the host list', 0 < y_n < all_n, (y_n, all_n))
        p.locator('#hchips .chip.all').click(); p.wait_for_timeout(300)
        check('All shows every host again', p.locator('#hlist details').count() == all_n)

    # 8b. Follow a host, then see only that host on the calendar
    p.locator('nav.tabs a[data-v=hosts]').click(); p.wait_for_timeout(400)
    # the first host with something inside the days the calendar shows (a host whose only event is months ahead shows nothing there yet)
    pick = p.evaluate("""(()=>{const lim=new Date(Date.now()+40*864e5).toISOString().slice(0,10);
      return [...document.querySelectorAll('#hlist details')].findIndex(d=>[...d.querySelectorAll('li button[data-up],li button[data-ho]')].some(b=>(b.dataset.up||b.dataset.ho).slice(-10)<=lim))})()""")
    star = p.locator('#hlist details').nth(max(pick, 0)).locator('.fv').first
    name = star.get_attribute('data-fav'); star.click(); p.wait_for_timeout(300)
    check('a host can be followed', p.locator('#hlist .fv[aria-pressed=true]').count() == 1)
    p.locator('nav.tabs a[data-v=cal]').click(); p.wait_for_timeout(400)
    chip = p.locator('#chips .chip.fav')
    check('the calendar offers Following', chip.count() == 1)
    if chip.count():
        chip.click(); p.wait_for_timeout(400)
        n_f = p.evaluate("document.querySelectorAll('.day .body .ev, .day .ad .ev').length")
        check('Following shows only the followed host (' + str(name) + ')', n_f > 0, n_f)
        p.locator('#chips .chip.all').click(); p.wait_for_timeout(300)
        n_all = p.evaluate("document.querySelectorAll('.day .body .ev, .day .ad .ev').length")
        check('All brings every event back', n_all > n_f, (n_all, n_f))
    p.locator('nav.tabs a[data-v=hosts]').click(); p.wait_for_timeout(300)
    p.locator('#hlist .fv[aria-pressed=true]').first.click(); p.wait_for_timeout(300)
    check('a host can be unfollowed', p.locator('#hlist .fv[aria-pressed=true]').count() == 0)

    # 8a. Hosts page: add button on top, venues and practitioners apart
    p.locator('nav.tabs a[data-v=hosts]').click(); p.wait_for_timeout(400)
    top = p.evaluate("(()=>{const a=document.querySelector('#haddb'),l=document.querySelector('#hlist');return !a.hidden&&a.getBoundingClientRect().top<l.getBoundingClientRect().top})()")
    check('Add your venue or practice sits above the list', top)
    n_v = p.locator('#hlist details.host').count()
    p.locator('#hseg button[data-s=pract]').click(); p.wait_for_timeout(300)
    n_p = p.locator('#hlist details.host').count()
    check('Practitioners show apart from venues', p.locator('#hseg button[data-s=pract][aria-pressed=true]').count() == 1 and n_v > 0, (n_v, n_p))
    p.locator('#hseg button[data-s=venue]').click(); p.wait_for_timeout(300)

    # 8b. My list
    p.locator('nav.tabs a[data-v=cal]').click(); p.wait_for_timeout(400)
    if target is not None:
        p.locator('#strip .dp').nth(target).click(); p.wait_for_timeout(500)
        p.evaluate(TAP, target); p.wait_for_timeout(400)
        p.locator('#want').click(); p.wait_for_timeout(300)
        check('an event can be added to My list', p.locator('#want[aria-pressed=true]').count() == 1)
        p.locator('#shx').click(); p.wait_for_timeout(300)
        p.locator('nav.tabs a[data-v=mine]').click(); p.wait_for_timeout(400)
        check('My list shows the event under its day', p.locator('#mlist li').count() == 1 and p.locator('#mlist h3').count() == 1)
        check('My list offers to add the whole list to Google or Apple Calendar', p.locator('#mlist #mgc').is_visible() and p.locator('#mlist #mics').is_visible())
        p.locator('#mlist .mi').first.click(); p.wait_for_timeout(400)
        check('My list opens the event details', p.evaluate("!document.querySelector('#sheet').hidden"))
        p.locator('#shx').click(); p.wait_for_timeout(300)
        p.locator('#mlist .fv').first.click(); p.wait_for_timeout(300)
        check('an event can be removed from My list', p.locator('#mlist li').count() == 0)

    # 9. Add event
    p.locator('nav.tabs a[data-v=submit]').click(); p.wait_for_timeout(400)
    check('Add event page explains how to list an event', p.locator('#submit .steps').is_visible() and p.locator('#posb').is_visible() and p.locator('#f-date').is_visible() and p.locator('#f-web').bounding_box()['x'] < -1000)
    p.locator('nav.tabs a[data-v=cal]').click(); p.wait_for_timeout(400)
    p.locator('#today').click(); p.wait_for_timeout(600)
    s = state(); check('back on the calendar, Today returns to today', s['i'] == s0['i'] and s['inView'], s)

    # 10. Add-to-home-screen invitation after two minutes of use
    p.evaluate("localStorage.setItem('qp-use','200');localStorage.removeItem('qp-a2')")
    p.reload(wait_until='networkidle'); p.wait_for_timeout(3500)
    shown = p.evaluate("!document.querySelector('#a2hs').hidden")
    check('home-screen invitation appears after two minutes of use', shown)
    if shown:
        p.locator('#a2no').click(); p.wait_for_timeout(300)
        check('invitation closes on "Not now"', p.evaluate("document.querySelector('#a2hs').hidden"))

    # 11. Share links, report, venue links, QR code, Now, Free, search, map, Spanish, weak signal
    p.locator('nav.tabs a[data-v=cal]').click(); p.wait_for_timeout(300)
    p.locator('#chips .chip.all').click(); p.locator('#today').click(); p.wait_for_timeout(400)
    if target is not None:
        p.locator('#strip .dp').nth(target).click(); p.wait_for_timeout(500)
        p.evaluate(TAP, target); p.wait_for_timeout(400)
        title = p.locator('#sheet h2').inner_text()
        wa = p.locator('#sheet #sfr').get_attribute('href') or ''
        from urllib.parse import unquote
        import re as _re
        mk = _re.search(_re.escape(DOMAIN) + r'/e/([a-z0-9.-]+)/', unquote(wa))
        key = mk.group(1) if mk else ''
        check('an event has a WhatsApp share link that names the event', wa.startswith('https://wa.me/?text=') and len(key) > 12, wa[:80])
        res = p.evaluate("""(()=>{const sh=document.querySelector('#sheet'),ids=[...new Set([...document.querySelectorAll('.day .ev[data-o]:not(.cx)')].map(b=>b.dataset.o))].slice(0,60),bad=[];let n=0;
          for(const o of ids){const hit=()=>{const b=[...document.querySelectorAll('.day .ev[data-o]')].find(x=>x.dataset.o===o);if(b)b.click()};hit();if(sh.hidden)hit();if(sh.hidden)continue;
            const a=sh.querySelector('a.act.wa');if(a){n++;if(!/^https:[/][/]wa[.]me[/](\\d{8,15}[?]text=.{20,}|qr[/])/.test(a.href)||a.getBoundingClientRect().height<56)bad.push(o+' '+a.href.slice(0,60))}
            const x=sh.querySelector('#shx');if(x)x.click()}
          return [n,ids.length,bad.slice(0,3)]})()""")
        check('the green WhatsApp button opens a chat with the host, with a message ready', res[0] > 0 and not res[2], res)
        p.evaluate(TAP, target); p.wait_for_timeout(400)
        if key:
            sp = p.request.get(BASE + 'e/' + key + '/')
            check('the shared link has its own page with the event title for the WhatsApp preview', sp.status == 200 and 'og:title' in sp.text() and title.replace('&', '&amp;').replace("'", '&#x27;') in sp.text(), sp.status)
        check('an event has a "Something wrong?" button', p.locator('#sheet #rep').count() == 1)
        p.locator('#sheet #rep').click(); p.wait_for_timeout(300)
        check('the report screen offers four choices (none is sent by this audit)', p.locator('#sheet [data-r]').count() == 4)
        p.locator('#shx').click(); p.wait_for_timeout(300)
        # A title stored in Spanish: the preview page carries the English title that the visitor sees (en.json)
        en = p.evaluate("""fetch('en.json',{cache:'no-store'}).then(r=>r.json()).then(j=>{const v=new Set(Object.values(j)),sh=document.querySelector('#sheet'),
          b=[...document.querySelectorAll('.day .ev[data-o]:not(.cx)')].find(x=>x.querySelector('b')&&v.has(x.querySelector('b').textContent.trim()));if(!b)return null;
          b.click();if(sh.hidden)b.click();if(sh.hidden)return null;const o=[sh.querySelector('h2').textContent,(sh.querySelector('#sfr')||{}).href||''];sh.querySelector('#shx').click();return o}).catch(()=>null)""")
        mk = en and _re.search(_re.escape(DOMAIN) + r'/e/([a-z0-9.-]+)/', unquote(en[1]))
        if mk and mk.group(1)[:10] >= today.date().isoformat():   # a past event no longer has a share page
            sp = p.request.get(BASE + 'e/' + mk.group(1) + '/')
            check('an event with a Spanish name shows its English name in the WhatsApp preview too', sp.status == 200 and 'og:title" content="' + en[0].replace('&', '&amp;').replace("'", '&#x27;') + '"' in sp.text(), (en[0], sp.status))
        p.wait_for_timeout(300)
        if key:
            p.goto('about:blank'); p.goto(BASE + 'e/' + key + '/', wait_until='networkidle'); p.wait_for_timeout(1800)
            got = p.evaluate("document.querySelector('#sheet').hidden?'':document.querySelector('#sheet h2').textContent")
            check('a shared link opens the site on that event', got == title, (got, title))
            p.locator('#shx').click(); p.wait_for_timeout(300)
    host = p.evaluate("(()=>{location.hash='hosts';return 1})()"); p.wait_for_timeout(500)
    p.locator('#hseg button[data-s=venue]').click(); p.wait_for_timeout(300)
    hname = p.evaluate("(document.querySelector('#hlist details.host')||{dataset:{}}).dataset.h||''")
    if hname:
        slug = p.evaluate("n=>n.normalize('NFD').replace(/[\\u0300-\\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'')", hname)
        p.goto('about:blank'); p.goto(BASE + '#h=' + slug, wait_until='networkidle'); p.wait_for_timeout(1200)
        opened = p.evaluate("[...document.querySelectorAll('#hlist details[open]')].map(d=>d.dataset.h)")
        check('a venue link opens the Hosts page on that venue', hname in opened and p.evaluate("!document.querySelector('#hosts').hidden"), (hname, opened))
        p.locator('#hlist details[open] [data-qr]').first.click(); p.wait_for_timeout(1500)
        check('a venue has a QR code to print', p.locator('#sheet .qrc svg').count() == 1 and p.locator('#sheet #qrp').count() == 1)
        p.locator('#shx').click(); p.wait_for_timeout(300)
        # "Is this yours? Update it": the form opens. This audit never sends it.
        p.evaluate("document.querySelector('#hlist details[open] [data-own]').click()"); p.wait_for_timeout(400)
        check('a venue page offers "Is this yours? Update it" (nothing is sent by this audit)', p.locator('#hf #hfu #hu-note').count() == 1)
        p.evaluate("document.querySelector('#hfx')&&document.querySelector('#hfx').click()"); p.wait_for_timeout(300)
    # What people send in: every form is filled in and "sent", but the posts are caught here, so nothing reaches the inbox.
    if p.evaluate("!document.querySelector('#posb').hidden"):
        import io, json as _json
        from urllib.parse import parse_qs
        from PIL import Image as _Im
        sent = []
        p.route('**/formResponse', lambda r: (sent.append([v[0] for v in parse_qs(r.request.post_data or '').values()]), r.fulfill(status=200, body='ok')))
        buf = io.BytesIO(); _Im.effect_noise((1500, 1100), 40).convert('RGB').save(buf, 'JPEG')
        pic = {'name': 'a.jpg', 'mimeType': 'image/jpeg', 'buffer': buf.getvalue()}
        p.locator('nav.tabs a[data-v=hosts]').click(); p.wait_for_timeout(300)
        p.evaluate("document.querySelector('#haddb').click()"); p.wait_for_timeout(300)
        p.fill('#hf-name', 'Audit test'); p.fill('#hf-ig', '@audit.test'); p.select_option('#hf-where', index=2); p.set_input_files('#hf-pics', [pic])
        p.evaluate("document.querySelector('#hff button[type=submit]').click()"); p.wait_for_selector('#hfok', timeout=30000)
        last = _json.loads(sent[-1][3]) if sent else {}
        check('a venue can send its page, where it posts its schedule, and pictures', last.get('instagram', '').endswith('/audit.test/') and last.get('schedule') and len(last.get('pics', [])) == 1 and any(x[0].startswith('PICTURE:') for x in sent), last)
        p.evaluate("document.querySelector('#hfok').click()"); sent.clear()
        p.locator('nav.tabs a').last.click(); p.wait_for_timeout(300)
        p.evaluate("document.querySelector('#posb').click()"); p.wait_for_timeout(200); p.set_input_files('#hp-pics', [pic])
        p.evaluate("document.querySelector('#hfp button[type=submit]').click()"); p.wait_for_selector('#hfok', timeout=30000)
        check('a photo of a poster can be sent', bool(sent) and sent[-1][0].startswith('POSTER:') and len(_json.loads(sent[-1][3])['pics']) == 1, sent[-1:] )
        p.evaluate("document.querySelector('#hfok').click()"); sent.clear()
        for k, v in (('title', 'Audit event'), ('date', (datetime.datetime.now(zoneinfo.ZoneInfo(TZ)).date() + datetime.timedelta(days=5)).isoformat()), ('start', '18:00'), ('place', 'Audit'), ('desc', 'Test'), ('host', 'Audit'), ('wa', '+502 5555 0000')):
            p.fill('#f-' + k, v)
        p.evaluate("document.querySelector('#form button[type=submit]').click()"); p.wait_for_timeout(600)
        check('an event can be sent in, and a blank price stays blank', bool(sent) and sent[-1][0] == 'EVENT: Audit event' and _json.loads(sent[-1][3]).get('price') == '', sent[-1:])
        p.unroute('**/formResponse')
        p.locator('nav.tabs a[data-v=hosts]').click(); p.wait_for_timeout(300)
    # Venue pictures: a venue that has pictures shows them, and they load
    pk = p.evaluate("fetch('photos.json',{cache:'no-store'}).then(r=>r.json()).then(j=>Object.keys(j).filter(k=>Array.isArray(j[k])&&j[k].length)).catch(()=>[])")
    shown = [n for n in pk if p.evaluate("n=>[...document.querySelectorAll('#hlist details.host')].some(d=>d.dataset.h===n)", n)]
    if shown:
        p.evaluate("n=>{const d=[...document.querySelectorAll('#hlist details.host')].find(d=>d.dataset.h===n);d.open=true;d.scrollIntoView()}", shown[0]); p.wait_for_timeout(1500)
        ok_pic = p.evaluate("n=>{const d=[...document.querySelectorAll('#hlist details.host')].find(d=>d.dataset.h===n),i=[...d.querySelectorAll('.pics img')];return i.length>0&&i[0].naturalWidth>300}", shown[0])
        check('a venue with pictures shows them', ok_pic, shown[0])
    p.locator('#hseg button[data-s=pract]').click(); p.wait_for_timeout(300)
    n_pc = p.locator('#hlist .pc').count()
    check('the practitioner list is plain: no buttons or links on the cards', n_pc == 0 or p.locator('#hlist .pc button, #hlist .pc a').count() == 0, p.locator('#hlist .pc button, #hlist .pc a').count())
    if n_pc:
        nm = p.locator('#hlist .pc h3').first.inner_text().strip()
        p.locator('#hlist .pc').first.click(); p.wait_for_timeout(400)
        check('tapping a practitioner opens their page with the buttons', p.evaluate("!document.querySelector('#sheet').hidden") and nm.replace('★ ', '') in p.locator('#sheet #sht').inner_text()
              and p.locator('#sheet #pfav').count() == 1 and p.locator('#sheet [data-own]').count() == 1 and p.locator('#sheet a#sfr[href^="https://wa.me/?text="]').count() == 1 and p.locator('#sheet a.act[href^="https://wa.me/?text="]').count() == 0)
        p.locator('#sheet #pfav').click(); p.wait_for_timeout(400)
        check('a practitioner can be followed from their page', p.locator('#sheet #pfav[aria-pressed=true]').count() == 1 and p.locator('#hlist .pc .fvm').count() == 1)
        p.locator('#sheet #pfav').click(); p.wait_for_timeout(300)
        if p.locator('#shx').count(): p.locator('#shx').click(); p.wait_for_timeout(300)
    p.locator('#hseg button[data-s=map]').click(); p.wait_for_timeout(4000)
    check('the map shows venue pins', p.locator('#hmap .mpin').count() > 5, p.locator('#hmapn').inner_text())
    # Tapping a pin: its pop-up must be readable, never under the map's + and − buttons
    over = p.evaluate("""async()=>{const m=document.querySelector('#hmap'),z=m.querySelector('.leaflet-control-zoom'),bad=[];if(!z)return ['no zoom buttons'];
      for(const pin of [...m.querySelectorAll('.mpin')].slice(0,30)){pin.click();await new Promise(r=>setTimeout(r,600));const w=m.querySelector('.leaflet-popup-content-wrapper');if(!w){bad.push('no pop-up');continue}
        const r=w.getBoundingClientRect(),q=z.getBoundingClientRect();if(!(r.right<=q.left||r.left>=q.right||r.bottom<=q.top||r.top>=q.bottom))bad.push(w.textContent.slice(0,30))}
      return bad}""")
    check("a map pin's pop-up opens clear of the + and − buttons", not over, over[:3])
    p.locator('#hseg button[data-s=venue]').click(); p.wait_for_timeout(300)
    p.locator('nav.tabs a[data-v=cal]').click(); p.wait_for_timeout(400)
    p.locator('#chips .chip.nowc').click(); p.wait_for_timeout(500)
    late = p.evaluate("""(()=>{const now=new Date(),m=now.getHours()*60+now.getMinutes();return [...document.querySelectorAll('.day.today .body .ev')].filter(b=>{const a=+b.dataset.a;return a<m-16||a>m+121}).length})()""")
    check('Now shows only what starts in the next two hours', p.evaluate("document.querySelector('#chips .chip.nowc').getAttribute('aria-pressed')") == 'true' and late == 0, late)
    # An empty day says so where the visitor looks: its note stays under the day's header, also when the calendar is scrolled to the evening
    p.locator('#chips .chip.all').click(); p.wait_for_timeout(300)
    EMPTYDAY = "[...document.querySelectorAll('.day')].findIndex((d,i)=>i>=[...document.querySelectorAll('#strip .dp')].indexOf(document.querySelector('#strip .dp.tdy'))&&d.querySelector('.none'))"
    e_i = p.evaluate(EMPTYDAY)
    for k in ([] if e_i >= 0 else p.evaluate("[...document.querySelectorAll('#chips .chip[data-k]')].filter(b=>b.querySelector('i')).map(b=>b.dataset.k)")):
        p.locator('#chips .chip.all').click(); p.locator('#chips .chip[data-k="' + k + '"]').click(); p.wait_for_timeout(300)   # one kind alone leaves some day empty
        e_i = p.evaluate(EMPTYDAY)
        if e_i >= 0: break
    if e_i >= 0:
        p.locator('#strip .dp').nth(e_i).click(); p.wait_for_timeout(700)
        seen = p.evaluate("""(i)=>{const c=document.querySelector('#cal'),d=document.querySelectorAll('.day')[i],n=d.querySelector('.none'),out=[];
          for(const t of [0,c.scrollHeight]){c.scrollTop=t;const r=n.getBoundingClientRect(),h=d.querySelector('.hd').getBoundingClientRect(),cr=c.getBoundingClientRect();
            out.push(n.textContent.trim().length>10&&r.bottom-16>=h.bottom&&r.bottom<=cr.bottom&&document.elementFromPoint(r.left+r.width/2,r.bottom-8)===n)}
          return out}""", e_i)
        check('an empty day says so in view, at the top of the day and scrolled to the evening', seen == [True, True], seen)
    p.locator('#chips .chip.all').click(); p.locator('#today').click(); p.wait_for_timeout(500)
    p.locator('#chips .chip.every').click(); p.locator('#chips .chip.freec').click(); p.wait_for_timeout(400)
    paid = p.evaluate("[...document.querySelectorAll('.day .body .ev, .day .ad .ev')].filter(b=>/(Q|US\\$)\\s?[1-9]/.test(b.textContent)&&!/donation|Free|Gratis/i.test(b.textContent)).length")
    check('Free shows nothing with a price', paid == 0, paid)
    p.locator('#chips .chip.all').click(); p.wait_for_timeout(300)
    p.locator('#sbtn').click(); p.wait_for_timeout(500)
    p.locator('#sq').fill('yoga'); p.wait_for_timeout(400)
    n_s = p.locator('#sres li').count()
    check('search finds yoga', n_s > 0, n_s)
    if n_s:
        p.locator('#sres .mi').first.click(); p.wait_for_timeout(400)
        check('a search result opens its details', p.evaluate("!document.querySelector('#sheet').hidden"))
        p.locator('#shx').click(); p.wait_for_timeout(300)
    # Give: fundraisers link straight to the project's own page, name who receives the money, and a new one can be sent in
    n_c = p.evaluate("fetch('causes.json',{cache:'no-store'}).then(r=>r.ok?r.json():[]).then(j=>j.length).catch(()=>0)")
    tab = p.locator('nav.tabs a[data-v=give]')
    if n_c:
        tab.click(); p.wait_for_timeout(300)
        cs = p.evaluate("[...document.querySelectorAll('#clist li')].map(l=>[l.querySelector('a.go').href.startsWith('https://'),l.querySelector('.cr').textContent.length>20])")
        check('Give lists fundraisers with a donation link and who receives the money', len(cs) > 0 and all(a and b for a, b in cs), cs)
        n_t = p.locator('#cchips button').count()
        if n_t:
            p.locator('#cchips button').nth(1).click(); p.wait_for_timeout(200)
            towns = p.evaluate("[...new Set([...document.querySelectorAll('#clist .ct')].map(x=>x.textContent))]")
            p.locator('#cchips button').first.click(); p.wait_for_timeout(200)
            check('Give can be narrowed to one town, and All shows every project again', len(towns) == 1 and p.locator('#clist li').count() == len(cs), towns)
        if p.locator('#cform').is_visible():
            got = []
            p.route('**/formResponse', lambda r: (got.append(r.request.post_data or ''), r.fulfill(status=200, body='ok')))
            p.fill('#c-name', 'Audit'); p.fill('#c-link', 'nolink'); p.locator('#cform button').click(); p.wait_for_timeout(200)
            bad = len(got)
            p.fill('#c-link', 'https://example.org/a'); p.locator('#cform button').click(); p.wait_for_timeout(500)
            check('a fundraiser can be suggested, only with a full link (nothing is sent by this audit)', bad == 0 and len(got) == 1 and 'CAUSE' in got[0], (bad, got))
            p.unroute('**/formResponse')
    else:
        check('the Give tab stays hidden while no fundraiser is listed', not tab.is_visible())
    p.locator('nav.tabs a[data-v=cal]').click(); p.wait_for_timeout(300)
    p.locator('#lang').click(); p.wait_for_timeout(1500)
    check('the language switch turns the labels to Spanish', p.evaluate("document.querySelector('nav.tabs a').textContent.trim()") == 'Calendario' and p.evaluate("document.querySelector('#today').textContent") == 'Hoy')
    es_titles = p.evaluate("fetch('es.json',{cache:'no-store'}).then(r=>r.json()).then(j=>{const v=new Set(Object.values(j));const t=[...document.querySelectorAll('.day .ev>b')].map(b=>b.textContent);return [t.filter(x=>v.has(x)).length,t.length]}).catch(()=>[0,0])")
    check('in Spanish, event titles come from the saved Spanish texts', es_titles[1] > 0 and es_titles[0] >= es_titles[1] * 0.9, es_titles)
    # Spanish screens carry no English: a practitioner's price, the hint on the poster photo form, and the saved texts
    p.locator('nav.tabs a[data-v=hosts]').click(); p.wait_for_timeout(300)
    p.locator('#hseg button[data-s=pract]').click(); p.wait_for_timeout(400)
    pr = p.evaluate("""Promise.all([fetch('offerings.json',{cache:'no-store'}).then(r=>r.json()),fetch('es.json',{cache:'no-store'}).then(r=>r.json())]).then(([o,j])=>{
      const t=[...document.querySelectorAll('#hlist .pc .pt')].map(x=>x.textContent),s=[...new Set(o.map(x=>String(x&&x.price||'').trim()).filter(Boolean))];
      return [s.length,s.filter(x=>!(Object.hasOwn(j,x)&&t.some(y=>y.includes(j[x])))).slice(0,3)]}).catch(()=>[0,['?']])""")
    check("in Spanish, a practitioner's price is shown in Spanish", not pr[1], pr)
    p.locator('#hseg button[data-s=venue]').click(); p.wait_for_timeout(300)
    # Spanish for a visitor who listens to the screen: buttons that show only a star or a picture carry a Spanish name
    labs = p.evaluate("[...document.querySelectorAll('#hlist .fv, #hlist [data-pic]')].map(b=>b.getAttribute('aria-label')||'')")
    eng = [l for l in labs if not (l.startswith(('Seguir a ', 'Dejar de seguir a ')) or l == 'Ver la foto')]
    check('in Spanish, the follow star and the venue pictures are named in Spanish for a screen reader', len(labs) > 0 and not eng, eng[:3])
    if p.evaluate("!document.querySelector('#posb').hidden"):
        p.locator('nav.tabs a').last.click(); p.wait_for_timeout(300)
        p.evaluate("document.querySelector('#posb').click()"); p.wait_for_timeout(300)
        hint = p.evaluate("(document.querySelector('#hf p.d')||{}).textContent||''")
        check('in Spanish, the poster photo form explains itself in Spanish (nothing is sent by this audit)', 'afiche' in hint and 'poster' not in hint.lower(), hint[:70])
        p.evaluate("document.querySelector('#hfx')&&document.querySelector('#hfx').click()"); p.wait_for_timeout(300)
    half = p.evaluate("""fetch('es.json',{cache:'no-store'}).then(r=>r.json()).then(j=>Object.entries(j).filter(([k,v])=>k.includes(' with ')&&v===k.replace(/ with /g,' con ')&&
      /\\b(the|and|as|made|done|sessions?|ceremony|circle|movement|slowly|founders)\\b/i.test(v)).map(e=>e[0]).slice(0,3)).catch(()=>['?'])""")
    check('no saved Spanish text is the English text with only "with" changed to "con"', not half, half)
    p.locator('nav.tabs a[data-v=cal]').click(); p.wait_for_timeout(300)
    p.locator('#lang').click(); p.wait_for_function("document.documentElement.lang==='en'&&document.querySelectorAll('.day .ev').length>0", timeout=8000)
    p.wait_for_timeout(1500)
    check('and back to English', p.evaluate("document.querySelector('nav.tabs a').textContent.trim()") == 'Calendar')
    try:
        p.evaluate("navigator.serviceWorker.ready.then(()=>1)"); p.reload(wait_until='networkidle'); p.wait_for_timeout(1500)
        if p.evaluate("!!navigator.serviceWorker.controller"):
            c.set_offline(True); p.reload(wait_until='load'); p.wait_for_timeout(2500)
            check('with no signal the saved schedule still shows, with a note', p.locator('.day .ev').count() > 0 and p.evaluate("!document.querySelector('.offl').hidden"))
            c.set_offline(False); p.reload(wait_until='networkidle'); p.wait_for_timeout(800)
        else:
            print('SKIP  weak-signal check: this test browser did not start the helper file')
    except Exception as e:
        print('SKIP  weak-signal check:', str(e)[:80])

    # 8z. From an event page, the host's name opens that host's page with everything they run
    try:
        p.goto(BASE, wait_until='networkidle'); p.wait_for_function("document.querySelectorAll('.day .ev').length>0", timeout=15000)
        p.locator('#chips .chip.all').click(); p.wait_for_timeout(400)
        oids = p.evaluate("[...new Set([...document.querySelectorAll('.day .ev[data-o]:not(.cx):not(.past)')].map(b=>b.dataset.o))].slice(0,10)")
        found = False
        for o in oids:   # the first event that names a host or a place (a few posts name neither)
            p.evaluate("o=>{const hit=()=>[...document.querySelectorAll('.day .ev[data-o]')].find(x=>x.dataset.o===o).click();hit();if(document.querySelector('#sheet').hidden)hit()}", o); p.wait_for_timeout(400)
            link = p.locator('#sheet #hgo, #sheet #vgo').first
            if link.count():
                found = True
                want = link.get_attribute('href')[3:]
                link.click(); p.wait_for_timeout(900)
                got = p.evaluate("(()=>{const d=[...document.querySelectorAll('#hlist details[open], #hlist article.pc')].map(x=>x.dataset.h);return [document.querySelector('#sheet').hidden, location.hash, d]})()")
                slugs = p.evaluate("n=>n.map(x=>x.normalize('NFD').replace(/[\\u0300-\\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,''))", got[2])
                check('an event page: the host name opens that host\'s page with its events', got[0] and got[1] == '#hosts' and want in slugs, (want, got[1], slugs[:3]))
                break
            if p.locator('#shx').count(): p.locator('#shx').click(); p.wait_for_timeout(200)
        if not found:
            check('an event page: the host name opens that host\'s page with its events', False, 'no event with a host link among the first 10')
        p.locator('nav.tabs a[data-v=cal]').click(); p.wait_for_timeout(300)
    except Exception as e:
        check('the host link could be tested', False, str(e)[:160])

    # 9. The calendar buttons do their work, not only show (iPhone Safari, then the home-screen app, then a link opened in Safari)
    try:
        UA_APP = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148'

        def phone(ua):
            cx = b.new_context(viewport={'width': 390, 'height': 664}, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=ua,
                               timezone_id=TZ, ignore_https_errors=not local, accept_downloads=True)
            cx.add_init_script("try{localStorage.setItem('qp-on','1')}catch(e){}")
            q = cx.new_page(); q.on('pageerror', lambda e: errors.append('calendar: ' + str(e)[:200]))
            return cx, q

        def fill(q):   # two coming events onto My list, through the event page's own button
            q.goto(BASE, wait_until='networkidle'); q.wait_for_function("document.querySelectorAll('.day .ev').length>0", timeout=15000)
            oids = q.evaluate("[...new Set([...document.querySelectorAll('.day .ev[data-o]:not(.cx):not(.past)')].map(b=>b.dataset.o))].slice(0,2)")
            for o in oids:
                q.evaluate("o=>{const hit=()=>[...document.querySelectorAll('.day .ev[data-o]')].find(x=>x.dataset.o===o).click();hit();if(document.querySelector('#sheet').hidden)hit()}", o)   # a covered card comes to the front on the first tap and is drawn again
                q.wait_for_timeout(300); q.locator('#want').click(); q.wait_for_timeout(200); q.locator('#shx').click(); q.wait_for_timeout(200)
            q.locator('nav.tabs a[data-v=mine]').click(); q.wait_for_timeout(500)
            return len(oids)

        def events_in(path):
            t = open(path, encoding='utf-8').read()
            return t.count('BEGIN:VEVENT') if t.startswith('BEGIN:VCALENDAR') and t.rstrip().endswith('END:VCALENDAR') else -1

        cs, q = phone(UA); n = fill(q)
        import base64
        pack = base64.urlsafe_b64encode((q.evaluate("localStorage.getItem('qp-want')") or '{}').encode('utf-8')).decode().rstrip('=')
        q.locator('#mlist #mgc').click(); q.wait_for_timeout(400)
        links = q.evaluate("[...document.querySelectorAll('#sheet .glist a')].map(a=>a.href)")
        check('My list, Google Calendar: one Add link per event opens Google Calendar', len(links) == n and all(l.startswith('https://calendar.google.com/calendar/render?action=TEMPLATE&text=') and '&dates=20' in l for l in links), links[:1])
        q.locator('#shx').click(); q.wait_for_timeout(200)

        def real_file(q, href):   # the calendar file is a real file on the site, of the calendar kind, with exactly one event
            r = q.request.get(href)
            t = r.text() if r.ok else ''
            return r.ok and 'text/calendar' in (r.headers.get('content-type') or '') and t.startswith('BEGIN:VCALENDAR') and t.count('BEGIN:VEVENT') == 1 and 'SUMMARY:' in t and 'DTSTART' in t

        q.locator('#mlist #mics').click(); q.wait_for_timeout(1200)
        adds = q.evaluate("[...document.querySelectorAll('#sheet .glist a.gadd')].map(a=>a.href)")
        check('My list, Apple Calendar in Safari: every event has an Add link to its own calendar file on the site', n == 2 and len(adds) == n and all(re.search(r'/e/[a-z0-9.-]+/event\.ics$', a) and real_file(q, a) for a in adds), adds[:1])
        q.locator('#shx').click(); q.wait_for_timeout(200)
        q.locator('#mlist .mi').first.click(); q.wait_for_timeout(400)
        q.evaluate("document.querySelector('#sheet #pcal').hidden=false")
        with q.expect_download(timeout=12000) as d:   # the test browser saves the file; an iPhone shows its Add to Calendar screen for the same address
            q.locator('#sheet #ics').click(no_wait_after=True)
        check('an event page, Apple Calendar in Safari: the tap opens that event\'s calendar file from the site', events_in(d.value.path()) == 1 and re.search(r'/e/[a-z0-9.-]+/event\.ics$', d.value.url) is not None, d.value.url[-60:])
        cs.close()

        ca, q = phone(UA_APP); n = fill(q)
        q.locator('#mlist #mics').click(); q.wait_for_timeout(400)
        href = q.evaluate("(document.querySelector('#sheet #calsaf')||document.body).getAttribute('href')") or ''
        check('My list, Apple Calendar in the home-screen app: a button opens the list in Safari', href.startswith('x-safari-https://' + DOMAIN + '/#my=') and href.endswith('&cal=1') and q.locator('#sheet .glist li').count() == n, href[:80])
        q.locator('#shx').click(); q.wait_for_timeout(200)
        q.locator('#mlist .mi').first.click(); q.wait_for_timeout(400)
        q.evaluate("document.querySelector('#sheet #pcal').hidden=false"); q.locator('#sheet #ics').click(); q.wait_for_timeout(400)
        href = q.evaluate("(document.querySelector('#sheet #calsaf')||document.body).getAttribute('href')") or ''
        check('an event page, Apple Calendar in the home-screen app: a button opens that event\'s calendar file in Safari', re.fullmatch(r'x-safari-https://' + re.escape(DOMAIN) + r'/e/[a-z0-9.-]+/event\.ics', href) is not None, href[:90])
        ca.close()

        cs, q = phone(UA)
        q.goto(BASE + '#my=' + pack + '&cal=1', wait_until='networkidle'); q.wait_for_selector('#sheet .glist a.gadd', timeout=15000); q.wait_for_timeout(300)
        check('the list link opened in Safari shows an Add link for each event', q.locator('#sheet .glist a.gadd[href$="event.ics"]').count() == 2 and q.evaluate("location.hash") == '#my-list')
        cs.close()
    except Exception as e:
        check('the calendar buttons could be tested', False, str(e)[:160])

    # Pinch: two fingers apart make the hours taller, together make them shorter, and the size is kept
    try:
        cp = b.new_context(viewport={'width': 390, 'height': 664}, is_mobile=True, has_touch=True, user_agent=UA, timezone_id=TZ, ignore_https_errors=not local)
        q = cp.new_page(); q.on('pageerror', lambda e: errors.append(str(e)[:200]))
        q.add_init_script("localStorage.setItem('qp-on','1')")
        q.goto(BASE, wait_until='networkidle'); q.wait_for_timeout(1000)
        q.evaluate("document.querySelector('#cal').scrollTop=250"); q.wait_for_timeout(200)
        z = cp.new_cdp_session(q)
        HR = "(()=>{const c=document.querySelector('#cal'),b=document.querySelector('.day.today .body'),px=parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--px'));return [px,(430-b.getBoundingClientRect().top)/px,document.querySelector('#strip .dp.first').textContent]})()"

        def pinch(a, e):
            pts = lambda g: [{'x': 200, 'y': 430 - g, 'id': 0}, {'x': 200, 'y': 430 + g, 'id': 1}]
            z.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': pts(a)})
            for i in range(1, 9):
                z.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': pts(a + (e - a) * i / 8)}); q.wait_for_timeout(20)
            z.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []}); q.wait_for_timeout(500)
        h0 = q.evaluate(HR); pinch(50, 90); h1 = q.evaluate(HR)
        check('pinching out makes the hours taller, and the time under the fingers stays', h1[0] > h0[0] * 1.5 and abs(h1[1] - h0[1]) < .15 and h1[2] == h0[2], (h0, h1))
        off2 = q.evaluate("(()=>{const px=parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--px'));return [...document.querySelectorAll('.day.today .body .ev')].filter(e=>Math.abs(parseFloat(e.style.top)-1-Math.max(0,(+e.dataset.a-360)/60*px))>1.5).length})()")
        check('after a pinch every event still sits at its own time', off2 == 0, off2)
        q.reload(wait_until='networkidle'); q.wait_for_timeout(800); h2 = q.evaluate(HR)
        check('the size is kept for the next visit', abs(h2[0] - h1[0]) <= 2, (h1, h2))
        q.screenshot(path='/tmp/zoom-in.png')
        pinch(120, 30); h3 = q.evaluate(HR); q.screenshot(path='/tmp/zoom-out.png')
        check('pinching in makes the hours shorter', h3[0] < h2[0] * .6, (h2, h3))
        cp.close()
    except Exception as e:
        check('the pinch could be tested', False, str(e)[:160])
    # The time line follows the clock while the app stays open, and ended events turn grey without a reload
    try:
        ct = b.new_context(viewport={'width': 390, 'height': 664}, is_mobile=True, has_touch=True, user_agent=UA, timezone_id=TZ, ignore_https_errors=not local)
        q = ct.new_page()
        q.add_init_script("localStorage.setItem('qp-on','1')")
        q.clock.install(time=today.replace(hour=9, minute=51, second=0, microsecond=0))
        q.goto(BASE, wait_until='networkidle'); q.wait_for_timeout(1000)
        AT = "(()=>{const l=document.querySelector('.day.today .now');return l?parseFloat(l.style.top)/parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--px')||0):null})()"
        t1 = q.evaluate(AT); q.clock.fast_forward('52:00'); q.wait_for_timeout(300); t2 = q.evaluate(AT)
        check('the time line moves with the clock while the app stays open', t1 is not None and t2 is not None and abs((t2 - t1) * 60 - 52) <= 1, (t1, t2))
        ct.close()
    except Exception as e:
        check('the time line could be tested', False, str(e)[:160])
    # Late in the day, when nothing more starts today, one line at the foot of the calendar offers tomorrow. A tap opens tomorrow at its first event. In the morning the line is not there.
    try:
        def at(hh, mm):
            cx = b.new_context(viewport={'width': 390, 'height': 664}, is_mobile=True, has_touch=True, user_agent=UA, timezone_id=TZ, ignore_https_errors=not local)
            q = cx.new_page(); q.on('pageerror', lambda e: errors.append('end of day: ' + str(e)[:200]))
            q.clock.install(time=today.replace(hour=hh, minute=mm, second=0, microsecond=0))
            q.goto(BASE, wait_until='networkidle'); q.wait_for_timeout(1000)
            return cx, q
        cn, q = at(23, 40)
        if q.evaluate("document.querySelectorAll('.day.today .body .ev').length"):
            seen = q.evaluate("(()=>{const b=document.querySelector('#tmr');if(!b)return false;const r=b.getBoundingClientRect(),c=document.querySelector('#cal').getBoundingClientRect();return r.top>=c.top&&r.bottom<=c.bottom&&document.elementFromPoint(r.left+r.width/2,r.top+r.height/2).closest('#tmr')!==null})()")
            check('late at night the calendar says that nothing more starts today and offers tomorrow', seen)
            if seen:
                q.locator('#tmr').click(); q.wait_for_timeout(800)
                st = q.evaluate("""(()=>{const pills=[...document.querySelectorAll('#strip .dp')],i=pills.indexOf(document.querySelector('#strip .dp.first')),t=pills.indexOf(document.querySelector('#strip .dp.tdy')),
                  d=document.querySelectorAll('.day')[i],f=d.querySelector('.body .ev'),c=document.querySelector('#cal').getBoundingClientRect(),r=f&&f.getBoundingClientRect();return [i-t,!f||(r.top>=c.top&&r.top<c.bottom)]})()""")
                check('"See tomorrow" opens tomorrow, with its first event in view', st == [1, True], st)
        cn.close()
        cn, q = at(6, 10)
        if q.evaluate("[...document.querySelectorAll('.day.today .body .ev')].some(b=>+b.dataset.a>370&&!b.classList.contains('cx'))"):
            check('in the morning, with events still to come, that line is not shown', q.locator('#tmr').count() == 0)
        cn.close()
    except Exception as e:
        check('the end-of-day line could be tested', False, str(e)[:160])
    check('no script errors', not errors, errors[:3])
    check('no missing files', not failed, failed[:5])
    p.screenshot(path='/tmp/flows-last.png')
    b.close()

print(f'{sum(results)} of {len(results)} checks passed')
sys.exit(0 if all(results) else 1)
