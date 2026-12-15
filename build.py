import json,html
from pathlib import Path
from datetime import date,timedelta
ROOT=Path(__file__).parent
E=lambda s:html.escape(str(s),quote=True)
DAYS='월화수목금토일'
LABEL={'D':'진료','C':'특수','X':'휴진','O':'본원','?':'?','-':'—','R':'문의','T':'순번'}
def render(hospitals,week,checked='2026-12-14 공식 웹 조회',live=False,autoload=False):
    start=date.fromisoformat(week); dates=[start+timedelta(days=i) for i in range(7)]
    def status(h,r,phase,i):
        if h.get('week') and h['week']!=week:return '?'
        a=r[phase];return a[i] if i<len(a) else '?'
    def tag(v,phase):
        if v=='-':return '<span class="empty">—</span>'
        return f'<span class="tag s{ord(v)}">{phase} {LABEL[v]}</span>'
    def note(h):
        typ='날짜별 공개표' if h.get('week')==week else '정규표 · 휴진 별도 확인' if not h.get('week') and h['id']!='fatima' else '해당 주 자료 확인 필요'
        if h['id']=='fatima' and h.get('week')!=week:typ='금요일 순번제 확인 · 개별 시간 미확인'
        if h.get('state')=='error':typ+=' · 갱신 실패(저장 자료, 방문 전 재확인)'
        elif h.get('state')=='parsed':typ+=' · 자동 해석, 원문 대조 필요'
        else:typ+=' · 초기 저장본'
        return f'<div class="meta"><b>{E(typ)}</b> · {E(h.get("note",""))}<br>자료 시점: {E(h.get("updated","미확인"))} · 최근 시도: {E(h.get("attempted",h.get("updated","미확인")))}<br><a href="{E(h["url"])}" target="_blank" rel="noopener">공식 시간표 ↗</a></div>'
    def doctor(r):
        n=E(r["name"])
        return f'<a href="{E(r["url"])}" target="_blank" rel="noopener">{n} ↗</a>' if r.get("url") else n
    def section(h):
        rows=[]
        for r in h['rows']:
            cells=''.join('<td>'+tag(status(h,r,'am',i),'오전')+tag(status(h,r,'pm',i),'오후')+'</td>' for i in range(7))
            rows.append(f'<tr><th scope="row">{doctor(r)}</th>{cells}</tr>')
        heads=''.join(f'<th>{d}<small>{dt.month}/{dt.day}</small></th>' for d,dt in zip(DAYS,dates))
        return f'<article id="h-{E(h["id"])}"><h2>{E(h["name"])}</h2>{note(h)}<div class="scroll"><table><thead><tr><th>교수</th>{heads}</tr></thead><tbody>{"".join(rows)}</tbody></table></div></article>'
    def daily(i):
        groups=[]
        for h in hospitals:
            rows=[]
            for r in h['rows']:
                am,pm=[status(h,r,p,i) for p in ('am','pm')]
                if am==pm=='-':continue
                rows.append(f'<tr><th>{doctor(r)}</th><td>{tag(am,"오전")}</td><td>{tag(pm,"오후")}</td></tr>')
            if rows:groups.append(f'<h3>{E(h["name"])}</h3>{note(h)}<table class="daily"><thead><tr><th>교수</th><th>오전</th><th>오후</th></tr></thead><tbody>{"".join(rows)}</tbody></table>')
        return f'<article id="d-{i}"><h2>{dates[i].month}/{dates[i].day} ({DAYS[i]})</h2>{"".join(groups) or "<p>공개된 진료 일정 없음</p>"}</article>'
    hs=''.join(f'<a class="hospital-link" href="#h-{E(h["id"])}">{E(h["name"])}</a>' for h in hospitals)
    ds=''.join(f'<a class="day-link" href="#d-{i}">{d} {dates[i].day}</a>' for i,d in enumerate(DAYS))
    refresh='<a id="refresh" class="refresh" href="/?refresh=1">↻ 병원 홈페이지 새로고침</a><span id="refresh-state" role="status"></span>' if live else '<span class="offline">저장된 자료 보기 · 실시간 갱신은 서버 실행 필요</span>'
    pwa='<link rel="manifest" href="/manifest.webmanifest"><link rel="apple-touch-icon" href="/icon.png"><meta name="theme-color" content="#153c42">' if live else ''
    script="""<script>const r=document.getElementById('refresh');const state=document.getElementById('refresh-state');function update(){r.setAttribute('aria-disabled','true');r.style.pointerEvents='none';state.textContent=' 공식 사이트 조회 중…';location.replace('/?refresh=1'+location.hash);}r.addEventListener('click',e=>{e.preventDefault();update()});AUTO</script>""".replace('AUTO','if(location.search!=="?refresh=1")update();' if autoload else '') if live else ''
    return f'''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>더마 스케줄</title>{pwa}<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f1f5f5;color:#183638;font:14px -apple-system,BlinkMacSystemFont,sans-serif}}header{{background:#153c42;color:white;padding:20px 14px}}h1{{font-size:25px;margin:5px 0}}header p{{margin:8px 0}}main{{max-width:1050px;margin:auto;padding:10px}}nav{{display:flex;gap:6px;flex-wrap:wrap;margin:10px 0}}nav a,.refresh{{display:inline-block;padding:9px 12px;border:1px solid #b9d1cf;background:white;border-radius:9px;text-decoration:none;color:#155c56;font-weight:650}}article{{background:white;border:1px solid #dae6e4;border-radius:12px;margin:12px 0;padding:10px;scroll-margin-top:12px}}h2{{font-size:19px;margin:5px 0 8px}}h3{{font-size:15px;margin:15px 0 6px}}.meta{{font-size:12px;color:#546b69;line-height:1.65;margin:0 0 9px}}a{{color:#14675e}}.scroll{{overflow-x:auto}}table{{width:100%;border-collapse:collapse;min-width:520px;font-size:12px;table-layout:fixed}}table.daily{{min-width:0}}th,td{{padding:5px 2px;text-align:center;border-bottom:1px solid #e5ebeb;vertical-align:middle}}th{{background:#edf4f3}}th:first-child{{width:67px;position:sticky;left:0;background:#f7faf9;z-index:1}}th small{{display:block;font-weight:400;color:#536b69}}td .tag,td .empty{{display:block;margin:2px auto;min-height:16px}}.tag{{font-size:11px;white-space:nowrap;padding:3px 2px;border-radius:5px;font-weight:650}}.s68{{background:#d7efe3;color:#145b3b}}.s67{{background:#dfebfc;color:#23558a}}.s88{{background:#ffe0e2;color:#a32030}}.s79{{background:#ece3f9;color:#603e8b}}.s84{{background:#e2e8ff;color:#3446a0}}.s63,.s82{{color:#94651a;background:#fff3d7}}.empty{{color:#b3bdbd;font-size:11px}}.legend{{font-size:12px;line-height:1.8}}.offline{{font-size:12px;color:#d1e7e5}}.top{{font-size:12px;display:inline-block;margin-top:10px}}details{{margin:12px 0}}summary{{cursor:pointer;font-weight:bold;padding:10px;background:white;border-radius:8px}}.info{{font-size:12px;line-height:1.6;background:#e7efee;padding:10px;border-radius:8px}}.selected{{background:#153c42!important;color:white!important}}#refresh-state{{display:block;margin-top:8px}}.back{{display:block;text-align:right;margin:5px 0}}
</style></head><body><header id="top"><small>DERMA SCHEDULE</small><h1>피부과 진료시간표</h1><p>{start:%Y.%m.%d} – {dates[-1]:%m.%d} · {len(hospitals)}개 병원 · {sum(len(h['rows']) for h in hospitals)}명</p><p class="offline">마지막 조회 시도: {E(checked)}</p>{refresh}</header><main><nav><a href="#weekly">주간 전체</a><a href="#hospital">병원별</a><a href="#day">요일별</a></nav><div class="info">교수 1명당 1행. 각 요일 칸에 오전·오후를 함께 표시합니다. <b>—</b>는 공개표에 진료 표시 없음(휴진 아님), <b>?</b>는 판독 또는 주차 확인 불가입니다. 일요일 등 공개표 미수록 날짜는 ?로 표시합니다. 정규표는 실제 휴진을 보장하지 않습니다.</div><p class="legend"><span class="tag s68">진료</span> <span class="tag s67">특수</span> <span class="tag s88">휴진</span> <span class="tag s79">본원</span> <span class="tag s84">순번(개인 미확정)</span> <span class="tag s82">문의 / ?</span></p><h2 id="hospital">병원별</h2><nav>{hs}</nav><h2 id="day">요일별</h2><nav>{ds}</nav><h2 id="weekly">주간 전체</h2>{''.join(section(h)+'<a class="back" href="#top">↑ 처음으로</a>' for h in hospitals)}<h2>요일별 전체 병원</h2>{''.join(daily(i)+'<a class="back" href="#top">↑ 처음으로</a>' for i in range(7))}</main><script>
function view(){{const hash=location.hash;const all=document.querySelectorAll('article');let select=hash.startsWith('#h-')||hash.startsWith('#d-');all.forEach(a=>a.hidden=select?('#'+a.id!==hash):hash==='#weekly'||!hash?a.id.startsWith('d-'):hash==='#day'?a.id.startsWith('h-'):false);document.querySelectorAll('nav a').forEach(a=>a.classList.toggle('selected',a.getAttribute('href')===hash));}}
window.addEventListener('hashchange',view);view();
</script>{script}</body></html>'''
if __name__=='__main__':
    h=json.loads((ROOT/'seed.json').read_text());(ROOT/'index.html').write_text(render(h,'2026-12-14'),encoding='utf8')
