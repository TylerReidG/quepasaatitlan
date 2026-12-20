import os,glob,sys,json
from playwright.sync_api import sync_playwright
chrome=sorted(glob.glob('/opt/pw-browsers/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell'))[-1]
px=os.environ.get('HTTPS_PROXY') or os.environ.get('https_proxy')
url,out=sys.argv[1],sys.argv[2]
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=chrome,proxy={'server':px} if px else None)
    c=b.new_context(viewport={'width':1280,'height':2200},ignore_https_errors=True,locale='en-US',timezone_id='America/Guatemala',user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36')
    p=c.new_page(); reqs=[]
    p.on('response',lambda r: reqs.append((r.status,r.url[:160])) if any(k in r.url for k in ('schedule','calendar','booking','class','mindbody','momence','acuity','bookeo','wix','events','api')) and r.request.resource_type in('xhr','fetch','document') else None)
    try: p.goto(url,wait_until='domcontentloaded',timeout=45000)
    except Exception as e: print('goto:',type(e).__name__)
    p.wait_for_timeout(9000)
    try:
        p.evaluate("window.scrollTo(0,document.body.scrollHeight)"); p.wait_for_timeout(3000)
    except Exception: pass
    txt=p.evaluate("document.body?document.body.innerText:''")
    frames=[(f.url[:140]) for f in p.frames if f.url and f.url!=p.url]
    ftxt=''
    for f in p.frames:
        if f!=p.main_frame:
            try: ftxt+='\n\n[FRAME '+f.url[:120]+']\n'+f.evaluate("document.body?document.body.innerText:''")
            except Exception: pass
    open(out+'.txt','w').write(txt+ftxt)
    p.screenshot(path=out+'.png',full_page=True)
    print('title:',p.title()); print('chars:',len(txt),'frame chars:',len(ftxt)); print('frames:',frames[:8]); print('requests:',reqs[:14]); b.close()
