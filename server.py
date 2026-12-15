"""Local prototype. Live website parsers require validation on a networked machine."""
import copy, json, re, time, threading, os
from build import render
from fatima import collect_fatima
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse, parse_qs
from contextlib import suppress
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import requests
from bs4 import BeautifulSoup
ROOT=Path(__file__).parent
KST=ZoneInfo('Asia/Seoul')
SEED=json.loads((ROOT/'seed.json').read_text(encoding='utf-8'))
CACHE=Path(os.environ.get('DERMA_CACHE',str(ROOT/'cache.json')))
lock=threading.Lock(); running=threading.Lock(); last_attempt=0.0
try: store=json.loads(CACHE.read_text(encoding='utf-8'))
except (OSError,ValueError): store={'checked':'미수집','hospitals':copy.deepcopy(SEED)}

def now(): return datetime.now(KST)
def monday(): return (now().date()-timedelta(days=now().weekday()))
def compact(s): return re.sub(r'\s+','',s)
def get(url):
    r=requests.get(url,headers={'User-Agent':'DermaSchedulePersonal/0.1 (public outpatient timetable)'},timeout=15)
    r.raise_for_status()
    return BeautifulSoup(r.content,'html.parser')
def cell(c):
    # Only explicit status text or accessible image labels. Unknown nonempty symbols remain unknown.
    txt=compact(' '.join([c.get_text(' ',strip=True)]+[i.get('alt','')+' '+i.get('title','') for i in c.select('img')]))
    if '휴진' in txt: return 'X'
    if '칠곡경북대학교병원진료' in txt:return 'D'
    if '경북대학교병원진료' in txt:return 'O'
    if any(x in txt for x in ('특수진료','클리닉','전문센터','선택진료')):return 'C'
    if any(x in txt for x in ('진료과','외래진료','외래','예약가능','오전진료','오후진료')) or txt=='진료':return 'D'
    if not txt and not c.select_one('img,svg') and not c.get('class'):return '-'
    if not txt and not c.select_one('img,svg') and not re.search('on|clinic|schedule|reserve|off',str(c.get('class',[])),re.I):return '-'
    return '?'
def cells(row): return row.find_all(['td','th'],recursive=False)
def phase(c):
    v=compact(c.get_text(' ',strip=True))
    if v in ('오전오전','오후오후'):v=v[:2]
    if not v: v=compact(' '.join(i.get('alt','') for i in c.select('img')))
    return {'오전':'am','오후':'pm'}.get(v)
def clean_name(s):
    s=compact(s);s=re.sub(r'^([가-힣]{2,4})\1(?:의료진상세보기)?$',r'\1',s);s=re.sub(r'(의료진상세보기|상세보기|의료진진료일정|교수|선생님|사진|이미지)$','',s)
    m=re.match(r'^([가-힣]{2,4})(?:\(|$)',s)
    return m.group(1) if m else None

def tables(soup):
    for t in soup.find_all('table'):
        headers=compact(' '.join(x.get_text(' ',strip=True) for x in t.find_all('th')))
        if not all(x in headers for x in ('월','화','수','목','금')):continue
        if not any(phase(c) for r in t.find_all('tr') for c in cells(r)):continue
        yield t,6 if '토' in headers else 5

def read_table(t, n, fixed=None):
    result={}; name=fixed
    for r in t.find_all('tr'):
        cs=cells(r); idx=next((i for i,c in enumerate(cs) if phase(c)),None)
        if idx is None or len(cs)<idx+1+n: continue
        # Rowspans leave the first column absent on afternoon rows. Use prior name only then.
        if not fixed and idx:
            candidate=clean_name(cs[0].get_text(' ',strip=True))
            if candidate:name=candidate
        if not name:continue
        record=result.setdefault(name,{'name':name,'am':['?']*6,'pm':['?']*6})
        record[phase(cs[idx])]=[cell(c) for c in cs[idx+1:idx+1+n]]+['?']*(6-n)
    return list(result.values())
def week_from(soup,table=None):
    # Require explicit full period, or exact six day headers for the current week.
    txt=soup.get_text(' ',strip=True)
    m=re.search(r'(20\d\d)[.\-/]\s*(\d{1,2})[.\-/]\s*(\d{1,2})\s*[~～–]\s*(20\d\d)[.\-/]\s*(\d{1,2})[.\-/]\s*(\d{1,2})',txt)
    if m:
        a,b,c,d,e,f=map(int,m.groups());start=datetime(a,b,c).date();end=datetime(d,e,f).date()
        if start.weekday()==0 and end-start==timedelta(days=5):return start.isoformat()
    if table:
        heads=' '.join(x.get_text(' ',strip=True) for x in table.find_all('th'))
        expected=[monday()+timedelta(days=i) for i in range(6)]
        if all(re.search(rf'{day}\s*{d.month}\s*[./-]\s*0?{d.day}(?!\d)',heads) for day,d in zip('월화수목금토',expected)):return monday().isoformat()
    return None

def preceding_name(t,known):
    cap=t.find('caption');
    if cap:
        for n in known:
            if n in compact(cap.get_text(' ',strip=True)):return n
        m=re.search(r'([가-힣]{2,4})\s*(?:의료진\s*진료일정|교수)',cap.get_text(' ',strip=True))
        if m:return m.group(1)
    # Only accept explicitly labelled name in nearest preceding element.
    for el in t.find_all_previous(['a','h2','h3','h4','h5','strong','img'],limit=22):
        s=compact(el.get('alt','') if el.name=='img' else el.get_text(' ',strip=True))
        for n in known:
            if re.match(re.escape(n)+r'(?:교수|의료진|선생님|이미지|사진|\(|$)',s):return n
        m=re.fullmatch(r'([가-힣]{2,4})교수',s)
        if m:return m.group(1)
    return None

def collect(h):
    old=copy.deepcopy(h);known=[r['name'] for r in h['rows']];hid=h['id'];url=h['url']
    try:
        if hid=='fatima':
            rows=collect_fatima(h,get,monday())
            return dict(h,rows=rows,week=monday().isoformat(),updated=now().strftime('%Y-%m-%d %H:%M KST'),state='parsed',note='날짜가 일치하고 명시된 상태만 반영. 금요일 오후 순번 및 토요일은 담당자 확인 필요. ?는 판독 불가.')
        if hid=='hallym':url='https://kangnam.hallym.or.kr/ptm312.asp?today='+monday().isoformat()
        soup=get(url); ts=list(tables(soup));rows=[];week=None
        if hid=='hallym':
            week=week_from(soup)
            if not week:raise ValueError('주차 확인 실패')
            for tr in soup.select('tr'):
                cs=cells(tr)
                vals=[c.get_text(' ',strip=True) for c in cs]
                for name in known:
                    if name not in vals:continue
                    i=vals.index(name)
                    if len(vals)<i+4:continue
                    a,b=vals[i+2:i+4]
                    if not all(re.fullmatch(r'[월화수목금토,\s]*',v) for v in (a,b)):continue
                    rows.append(dict(name=name,am=['D' if d in a else '-' for d in '월화수목금토'],pm=['D' if d in b else '-' for d in '월화수목금토']))
        elif hid in ('ajou','dcmc'):
            for t,n in ts:
                cand=read_table(t,n)
                if len(cand)>=2 and set(known)&{r['name'] for r in cand}:
                    rows=[r for r in cand if r['name']!='일반진료'];week=week_from(soup,t);break
            if not week:raise ValueError('주차 확인 실패')
        elif hid in ('knuch','cau'):
            for t,n in ts:
                name=preceding_name(t,known)
                if name and (hid!='cau' or week_from(soup,t)==monday().isoformat()):rows.extend(read_table(t,n,name))
            if hid=='cau':
                weeks={week_from(soup,t) for t,n in ts}
                if monday().isoformat() not in weeks:raise ValueError('주차 확인 실패')
                week=monday().isoformat()
        elif hid=='yumc':
            profiles={
             '최종수':'https://yumc.ac.kr/medical/profile.do?clncDeptCde=DM&clubid=NIM935NI&did=76&dr=JSCH',
             '신동훈':'https://yumc.ac.kr/medical/profile.do?clncDeptCde=DM&clubid=NIM935NI&did=78&dr=SDM',
             '김준군':'https://yumc.ac.kr/medical/profile.do?clncDeptCde=DM&clubid=NIM935NI&did=738&dr=2A000392'}
            # Use department-specific link discovery when it exposes actual profile links.
            for a in soup.select('a[href*="profile.do"]'):
                name=clean_name(a.get_text(' ',strip=True));href=a['href']
                if name and 'clubid=NIM935NI' in href:
                    from urllib.parse import urljoin
                    profiles[name]=urljoin(url,href)
            for name,link in profiles.items():
                try:
                    sub=get(link)
                    for t,n in tables(sub):
                        rr=read_table(t,n,name)
                        if rr: rows.extend(rr);break
                except Exception:continue
        # Reject all-unknown and unexpected names; preserve existing unknown doctors on incomplete extraction.
        valid={r['name']:r for r in rows if any(c in 'DCXO' for c in r['am']+r['pm'])}
        if not valid or not (set(known)<=set(valid)):raise ValueError('시간표 해석 불가')
        if week and week!=monday().isoformat():raise ValueError('현재 주차 불일치')
        # Do not treat omitted doctors as retired, or reuse their prior dates.
        for name in known:
            if name not in valid:valid[name]={'name':name,'am':['?']*6,'pm':['?']*6}
        return dict(h,url=url,rows=list(valid.values()),week=week,updated=now().strftime('%Y-%m-%d %H:%M KST'),state='parsed',note='자동 파싱 초안 (원문 대조 필요). '+('주차 일치.' if week else '정규표만 확인; 실제 휴진 미확인.'))
    except Exception as e:
        old['state']='error';old['note']=re.sub(r' 자동수집 오류:.*','',old.get('note',''))+' 자동수집 오류: '+type(e).__name__;old['attempted']=now().strftime('%Y-%m-%d %H:%M KST')
        return old

def refresh():
    global store,last_attempt
    running.acquire()
    try:
        if time.monotonic()-last_attempt<30 and last_attempt:return
        with lock: before=copy.deepcopy(store['hospitals'])
        with ThreadPoolExecutor(max_workers=3) as pool: results=list(pool.map(collect,before))
        new={'checked':now().strftime('%Y-%m-%d %H:%M KST'),'hospitals':results}
        with lock:
            store=new
            last_attempt=time.monotonic()
            with suppress(OSError):
                CACHE.parent.mkdir(parents=True,exist_ok=True)
                tmp=CACHE.with_suffix('.tmp');tmp.write_text(json.dumps(new,ensure_ascii=False),encoding='utf-8');tmp.replace(CACHE)
    finally:running.release()
def periodic():
    while True:
        refresh();time.sleep(3600)
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        p=urlparse(self.path)
        if p.path=='/health':
            body=b'ok';typ='text/plain'
        elif p.path in ('/manifest.webmanifest','/icon.png'):
            body=(ROOT/p.path[1:]).read_bytes();typ='application/manifest+json' if p.path.endswith('webmanifest') else 'image/png'
        elif p.path=='/api/schedules':
            if parse_qs(p.query).get('refresh')==['1']:refresh()
            with lock: body=json.dumps(store,ensure_ascii=False).encode()
            typ='application/json; charset=utf-8'
        elif p.path in ('/','/index.html'):
            # A cached page opens quickly; JS triggers a new collection, and the
            # no-JS refresh link requests a synchronous update.
            if parse_qs(p.query).get('refresh')==['1']:refresh()
            with lock: snapshot=copy.deepcopy(store)
            body=render(snapshot['hospitals'],monday().isoformat(),snapshot['checked'],live=True,autoload=parse_qs(p.query).get('refresh')!=['1']).encode('utf-8');typ='text/html; charset=utf-8'
        else:self.send_error(404);return
        self.send_response(200);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(body)
if __name__=='__main__':
    port=int(os.environ.get('PORT','8000')); print(f'http://localhost:{port}',flush=True)
    if os.environ.get('DERMA_PERIODIC','1')=='1':threading.Thread(target=periodic,daemon=True).start()
    ThreadingHTTPServer((os.environ.get('HOST','0.0.0.0'),port),Handler).serve_forever()
