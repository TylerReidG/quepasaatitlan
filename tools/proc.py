import sys, os, re
from PIL import Image
raw, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
thumbs=[]
for name in sorted(os.listdir(raw)):
    safe = re.sub(r'[^A-Za-z0-9-]', '', name)
    try:
        im = Image.open(os.path.join(raw, name)); im.load()
        if im.format not in ('JPEG','PNG','WEBP'): raise ValueError(im.format)
        im = im.convert('RGB'); im.thumbnail((1000,1000))
        im.save(os.path.join(out, safe+'.jpg'), 'JPEG', quality=80)
        print(name, '->', safe+'.jpg', im.size, os.path.getsize(os.path.join(out, safe+'.jpg')))
        t=im.copy(); t.thumbnail((300,300)); thumbs.append(t)
    except Exception as e:
        print(name, 'SKIP', e)
W=5; H=(len(thumbs)+W-1)//W
sheet=Image.new('RGB',(W*300,H*300),'white')
for i,t in enumerate(thumbs): sheet.paste(t,((i%W)*300,(i//W)*300))
sheet.save(sys.argv[3],'JPEG',quality=70)
