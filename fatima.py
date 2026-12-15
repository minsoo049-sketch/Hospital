"""Conservative date-based Fatima collector. Never treats a loading image as a clinic."""
from datetime import timedelta, date
import re
from bs4 import BeautifulSoup

def status(cell):
    text=' '.join([cell.get_text(' ',strip=True),cell.get('title',''),cell.get('aria-label','')]+[str(i.get(k,'')) for i in cell.select('img, [title], [aria-label]') for k in ('alt','title','aria-label')])
    text=re.sub(r'\s+','',text)
    if '휴진' in text:return 'X'
    if '특수진료' in text or '클리닉' in text:return 'C'
    if '진료없음' in text or '진료일정없음' in text:return '-'
    if text in ('진료','외래진료','예약가능','오전진료','오후진료') or '정상진료' in text:return 'D'
    # Icon/colour meaning must be verified against the hospital legend; do not guess.
    return '?'

def direct_cells(tr):return tr.find_all(['th','td'],recursive=False)

def full_date(cell):
    s=' '.join([cell.get_text(' ',strip=True),str(cell.get('data-date','')),str(cell.get('title','')),str(cell.get('aria-label',''))])
    for m in re.finditer(r'(?<!\d)(20\d{2})\s*[./년-]\s*(\d{1,2})\s*[./월-]\s*(\d{1,2})(?!\d)',s):
        try:return date(*map(int,m.groups()))
        except ValueError:pass
    return None

def parse_month(soup,start):
    wanted=[start+timedelta(days=i) for i in range(6)]
    result={'am':['?']*6,'pm':['?']*6}
    for table in soup.find_all('table'):
        if table.select_one('img[src*=loading], img[src*=spinner]'):continue
        rows=table.find_all('tr'); header=None
        for tr in rows:
            cs=direct_cells(tr); ds=[full_date(c) for c in cs]
            if sum(d is not None for d in ds)>=5:
                header=(cs,ds);break
        if not header:continue
        h,ds=header
        if len(set(d for d in ds if d))!=sum(d is not None for d in ds):continue
        for tr in rows:
            cs=direct_cells(tr)
            if not cs:continue
            p={'오전':'am','오후':'pm'}.get(cs[0].get_text(strip=True))
            if not p:continue
            # Only unambiguous one cell per date, with a leading row label.
            if any(int(c.get('colspan',1))!=1 or int(c.get('rowspan',1))!=1 for c in cs+h):continue
            dates=[d for d in ds if d]
            if len(cs)==len(h) and ds[0] is None: pairs=zip(ds[1:],cs[1:])
            elif len(cs)==len(dates)+1 and all(ds):pairs=zip(dates,cs[1:])
            else:continue
            for d,c in pairs:
                if d in wanted:
                    value=status(c)
                    if value!='?':result[p][wanted.index(d)]=value
    return result

def rendered(url):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        try:
            page=browser.new_page(locale='ko-KR',timezone_id='Asia/Seoul')
            page.goto(url,wait_until='domcontentloaded',timeout=20000)
            try:page.wait_for_load_state('networkidle',timeout=7000)
            except Exception:pass
            return BeautifulSoup(page.content(),'html.parser')
        finally:browser.close()

def collect_fatima(h,get,start):
    rows=[]
    for old in h['rows']:
        row=dict(old); result={'am':['?']*6,'pm':['?']*6}
        try:
            result=parse_month(get(old['url']),start)
            if '?' in result['am']+result['pm']:
                browser_result=parse_month(rendered(old['url']),start)
                for phase in ('am','pm'):
                    result[phase]=[b if b!='?' else a for a,b in zip(result[phase],browser_result[phase])]
        except Exception:pass
        row.update(result);rows.append(row)
    if not any(x in ('D','X','C','-') for r in rows for x in r['am']+r['pm']):
        raise ValueError('파티마 날짜별 진료 기호 미확인')
    # General Friday rotation does not establish the individual scheduled doctor.
    for r in rows:
        if r['pm'][4]=='?':r['pm'][4]='T'
        for p in ('am','pm'):
            if r[p][5]=='?':r[p][5]='R'
    return rows
