import json, re, os
P={"2026-12-18-0830-qi-gong-five-elements":"1dyN-YbKvPs8ajUyu6B1gx6RNTfr6ZO60",
"2026-12-19-1700-sunset-for-the-senses":"1aM_snbAkBFyYWDXp0WrtMieNnAfGKS1D",
"2026-12-18-1800-eloa-sunset-jam-karaoke-afterparty":"1CIZpli1Ysj9a6L2N4WZBdgTozxVHmZYd",
"2026-12-19-1000-free-riders-volcano-trail-ride":"1b7HA_3aTdqJvxEL5KMRUgu4l7rLoYrOH",
"2026-12-24-1500-rainbow-reiki-resonance":"1PKSmNbdV23u8PrFynpceyU--lO8atlIy",
"2026-12-24-1600-christmas-sunset-ecstatic-dance":"1SRV0mmAFy_LaBCSgjcZOMYxveJahj5ke",
"2027-01-16-realisation-silent-meditation-retreat":"1QTKkk4Lb6AXFJ_zynpeDHeXdTvMBCKui",
"2027-01-13-thai-massage-immersion":"1r7EQLSyh9W4FZ_67IoQAxgmdq0WeeUzz",
"2026-12-19-1830-film-night-la-belle-verte":"1hojFxut-Wr4In11jsDJaNJvnoHzgNjCd",
"2026-12-20-1600-winter-solstice-breath-sound":"1Zu0dX4-nVyrPGUSp4pKQ7TFvmnIbfo3U",
"2027-01-09-1400-paint-and-sip":"1--jOfk9Om5YZLX8s4zHnNltXO4FCm2G9",
"2026-12-19-1800-cantares":"1wr568HnXj9PRlijc1GYc8Y4n-_tu-bmi"}
for k in ["2026-12-18-0900-morning-yoga-flow","2026-12-18-1015-strength-flex-conditioning","2026-12-18-1400-aerial-for-all","2026-12-18-1530-acro-for-all","2026-12-18-1400-tribe-day-open-air-jam","2026-12-18-1600-tribal-fire"]: P[k]="1ezsxti8g2eEkobgQQI50ZRzCgxaqsx87"
for k in ["2026-12-19-1930-aerial-performance-animalia","2026-12-19-2030-aerial-performance-animalia","2026-12-19-2130-fire-performance-cantares","2026-12-21-secret-solstice","2026-12-25-starry-mountain-christmas-tribe-day","2026-12-26-vaqueria-popular-horse-show","2026-12-31-1700-rebirth-nye-mini-festival"]: P[k]="1VbIt-ntSY6x5ATrGLQoLVOqd3sxqdlz8"
d='/home/claude/que-pasa'
ev=json.load(open(d+'/events.json'))
n=0
for e in ev:
    pid=P.get(e['event_id'],'')
    f='posters/'+re.sub(r'[^A-Za-z0-9-]','',pid)+'.jpg' if pid else ''
    e['poster']=f if f and os.path.exists(d+'/'+f) else ''
    n+=bool(e['poster'])
open(d+'/events.json','w').write('[\n'+',\n'.join(json.dumps(e,ensure_ascii=False) for e in ev)+'\n]\n')
print(len(ev),n,len(P))
print(json.dumps([{"as":"events.json","path":d+"/events.json"}]+[{"as":"posters/"+f,"path":d+"/posters/"+f} for f in sorted(os.listdir(d+'/posters'))]))
