#!/usr/bin/env python3
"""DOM 스텁으로 index.html 스크립트의 초기 실행(init)을 검사한다.

브라우저 없이도 renderAll() 경로에서 나는 런타임 오류를 잡기 위한 스모크 테스트.
실행: python3 projects/edu-dashboard/tests/smoke.py
"""
import json
import pathlib
import re
import sys

import quickjs

ROOT = pathlib.Path(__file__).resolve().parents[1]
html = (ROOT / "index.html").read_text(encoding="utf-8")
m = re.search(r"<script>\n(.*?)\n</script>", html, re.S)
script = m.group(1)

STUB = r"""
var __handlers = {};
function El(tag){
  this.tagName = tag || 'div';
  this.id = '';
  this.innerHTML = '';
  this.textContent = '';
  this.value = '';
  this.checked = false;
  this.disabled = false;
  this.hidden = false;
  this.className = '';
  this.type = 'text';
  this.style = {};
  this.files = null;
  this.children = [];
  this.classList = { add:function(){}, remove:function(){}, toggle:function(){}, contains:function(){ return false; } };
}
El.prototype.addEventListener = function(t, f){ this.__h = this.__h || {}; this.__h[t] = f; };
El.prototype.appendChild = function(c){ this.children.push(c); return c; };
El.prototype.removeChild = function(){};
El.prototype.remove = function(){};
El.prototype.setAttribute = function(k,v){ this[k] = v; };
El.prototype.getAttribute = function(k){ return this[k] === undefined ? null : this[k]; };
El.prototype.querySelector = function(){ return new El('div'); };
El.prototype.querySelectorAll = function(){ return []; };
El.prototype.closest = function(){ return null; };
El.prototype.focus = function(){};
El.prototype.click = function(){ window.__lastClick = this; };
El.prototype.scrollIntoView = function(){};
El.prototype.getContext = function(){ return { fillRect:function(){}, drawImage:function(){}, fillStyle:'' }; };
El.prototype.toDataURL = function(){ return 'data:image/jpeg;base64,AAA'; };

var __els = {};
var document = {
  readyState: 'loading',
  hidden: false,
  body: new El('body'),
  documentElement: new El('html'),
  addEventListener: function(t, f){ __handlers[t] = f; },
  createElement: function(t){ return new El(t); },
  getElementById: function(id){ if (!__els[id]) __els[id] = new El('div'); return __els[id]; },
  querySelector: function(sel){ if (!__els[sel]) __els[sel] = new El('div'); return __els[sel]; },
  querySelectorAll: function(){ return []; }
};
var __store = {};
var window = {
  addEventListener: function(){},
  setInterval: function(){ return 0; },
  setTimeout: function(){ return 0; },
  clearTimeout: function(){},
  confirm: function(){ return true; },
  location: { search: '', href: 'https://example.github.io/ikdc/' },
  localStorage: {
    getItem: function(k){ return __store[k] === undefined ? null : __store[k]; },
    setItem: function(k, v){ __store[k] = String(v); },
    removeItem: function(k){ delete __store[k]; }
  }
};
var localStorage = window.localStorage;
var location = window.location;
/* sessionStorage · fetch 스텁 (부서 비밀번호 인증 흐름 검사용) */
var __session = {};
window.sessionStorage = {
  getItem: function(k){ return __session[k] === undefined ? null : __session[k]; },
  setItem: function(k, v){ __session[k] = String(v); },
  removeItem: function(k){ delete __session[k]; }
};
var sessionStorage = window.sessionStorage;
window.__fetchHandler = function(){ return { ok: false, error: '부서 비밀번호가 올바르지 않습니다.' }; };
var fetch = function(url, opts){
  if (opts && opts.method === 'POST') window.__lastPost = opts.body;
  var body = window.__fetchHandler(url, opts);
  return Promise.resolve({ ok: true, status: 200, text: function(){ return Promise.resolve(JSON.stringify(body)); } });
};
window.fetch = fetch;
/* 파일 내려받기 스텁 (HTML 보고서·CSV 경로 검사용) */
var Blob = function(parts, opts){ this.parts = parts; this.type = opts && opts.type; window.__lastBlob = this; };
var URL = {
  createObjectURL: function(b){ window.__lastBlob = b; return 'blob:test';
  },
  revokeObjectURL: function(){}
};
window.URL = URL;
if (typeof URLSearchParams === 'undefined') {
  var URLSearchParams = function(s){ this.s = s || ''; };
  URLSearchParams.prototype.get = function(){ return null; };
}
"""

fail = False
scenarios = [
    ("예시 데이터", ""),
    ("저장된 데이터", "window.localStorage.setItem('edu-dashboard.rows.v1', JSON.stringify([{id:'s1',date:'2026-03-04',program:'테스트 프로그램',venue:'대학당',region:'계룡시',target:'성인',count:12,satisfaction:4.5,nps:20,basis:false}]));"),
    ("저장된 방문객", "window.localStorage.setItem('edu-dashboard.visitors.v2', JSON.stringify([{id:'v1',date:'2026-12-19',visitors:500,exhibit1:120,exhibit2:90,note:'테스트 방문객'}]));"),
    ("공식 기간 내 직접 입력", "window.localStorage.setItem('edu-dashboard.visitors.v2', JSON.stringify([{id:'v1',date:'2026-02-03',visitors:500,exhibit1:120,exhibit2:90,note:'공식 기간 내 입력'}]));"),
]
for label, preset in scenarios:
    ctx = quickjs.Context()
    ctx.eval(STUB)
    if preset:
        ctx.eval(preset)
    try:
        ctx.eval("new Function(" + json.dumps(script) + ").call(window);")
        ctx.eval("__handlers['DOMContentLoaded']();")
        # 렌더 결과가 실제로 채워졌는지 확인
        summary = ctx.eval("document.querySelector('#summary').innerHTML.length")
        industry = ctx.eval("document.querySelector('#yearCompareTable').innerHTML.length")
        tabs = ctx.eval("document.querySelector('#tabList').innerHTML.length")
        vcards = ctx.eval("document.querySelector('#visitorCards').innerHTML")
        vchart = ctx.eval("document.querySelector('#visitorChart').innerHTML.length")
        vmonth = ctx.eval("document.querySelector('#visitorMonthlyTable').innerHTML.length")
        vyears = ctx.eval("document.querySelector('#visitorYearTable').innerHTML.length")
        vyears_html = ctx.eval("document.querySelector('#visitorYearTable').innerHTML")
        vlist = ctx.eval("document.querySelector('#visitorList').innerHTML.length")
        vybar = ctx.eval("document.querySelector('#visitorYearBar').innerHTML")
        cmp_table = ctx.eval("document.querySelector('#compareTable').innerHTML")
        cmp_gauges = ctx.eval("document.querySelector('#compareGoalDonuts').innerHTML")
        cmp_bars = ctx.eval("document.querySelector('#compareChangeBars').innerHTML")
        pdonut = ctx.eval("document.querySelector('#programDonut').innerHTML")
        tdonut = ctx.eval("document.querySelector('#targetDonut').innerHTML")
        vdonut = ctx.eval("document.querySelector('#visitorDonut').innerHTML")
        mtable = ctx.eval("document.querySelector('#monthlyTable').innerHTML")
        print(f"  ✓ {label}: init·renderAll 정상 (summary {summary}자, 연도비교 {industry}자, 탭 {tabs}자, "
              f"방문객 카드 {len(vcards)}자/차트 {vchart}자/월표 {vmonth}자/연도표 {vyears}자/목록 {vlist}자)")
        print(f"    · 전년비교 표 {len(cmp_table)}자 · 달성률 게이지 {len(cmp_gauges)}자 · 증감 막대 {len(cmp_bars)}자")
        print(f"    · 프로그램 도넛 {len(pdonut)}자 · 대상 도넛 {len(tdonut)}자 · 방문객 도넛 {len(vdonut)}자")
        if not (summary and industry and tabs and vcards and vchart and vmonth and vyears and vlist and vybar):
            print("    ! 일부 영역이 비어 있습니다.")
            fail = True
        if not (cmp_table and cmp_gauges and cmp_bars and pdonut and tdonut and vdonut and mtable):
            print("    ! 가시화 영역(전년비교·도넛)이 비어 있습니다.")
            fail = True
        if not all(x not in cmp_table + pdonut + tdonut + vdonut + mtable for x in ["NaN", "undefined", "[object"]):
            print("    ! 가시화 영역에 잘못된 값이 섞였습니다.")
            fail = True
        if "누적 인원" not in mtable or "인원 비중" not in mtable:
            print("    ! 월별 상세 표에 누적·비중 열이 없습니다.")
            fail = True
        if label == "저장된 방문객":
            if "152,100" not in vcards or "210" not in vcards:
                print(f"    ! 저장된 방문객 집계가 반영되지 않았습니다: {vcards}")
                fail = True
            else:
                print("  ✓ 저장된 방문객: 공식+무인계측 151,600 + 직접 입력 500(12-19) = 152,100명 · 전시 합계 210명이 카드에 반영")
        if label == "공식 기간 내 직접 입력":
            if "151,600" in vcards and "152,100" not in vcards:
                print("  ✓ 공식 기간(2026-02-03) 내 직접 입력 500명은 공식 집계에 포함된 기간이라 중복 합산하지 않음 — 151,600명 유지")
            else:
                print(f"    ! 공식 기간 내 직접 입력이 중복 합산되었거나 누락되었습니다: {vcards[:240]}")
                fail = True
        if label == "예시 데이터":
            vmeta = ctx.eval("document.querySelector('#visitorMeta').innerHTML")
            pcards = ctx.eval("document.querySelector('#peoplecountCards').innerHTML")
            pcm = ctx.eval("document.querySelector('#peoplecountMeta').innerHTML")
            pcchart = ctx.eval("document.querySelector('#peoplecountChart').innerHTML.length")
            if "2026년" not in vmeta or "2026-12-18" not in vmeta:
                print(f"    ! 예시 방문객 기준 연도·최신 입력일이 표시되지 않았습니다: {vmeta}")
                fail = True
            elif "2026년" not in vyears_html or "무인계측" not in vyears_html:
                print("    ! 연도별 방문객 비교에 2026년 무인계측 행이 없습니다.")
                fail = True
            else:
                print("  ✓ 예시 방문객: 2026년 기준·최신 입력일 2026-12-18 · 공식 1~11월 + 무인계측 12월 18일")
            official_bits = ["151,600", "142,141", "9,459", "공식 연간 집계 2026년(1~11월)"]
            if not all(b in vcards for b in official_bits):
                print(f"    ! 방문객 카드에 공식 1~11월 + 무인계측 12월(151,600)이 표시되지 않았습니다: {vcards[:240]}")
                fail = True
            elif not all(b in vyears_html for b in ["33,650", "117,461", "165,500", "191,412", "151,600"]):
                print("    ! 연도별 방문객 비교에 2022~2026 실제 수치가 모두 없습니다.")
                fail = True
            else:
                print("  ✓ 연도별 방문객 비교: 2022년 33,650 · 2023년 117,461 · 2024년 165,500 · 2025년 191,412 · 2026년 151,600")
            if not ("452" in pcards and "599" in pcards and "2,614" in pcards and "9,459" in pcards and "12,961" in pcards and "22,420" in pcards and pcchart):
                print(f"    ! 무인계측 카드(오늘·전일·금주·금월·전월·합계)가 맞지 않습니다: {pcards[:240]}")
                fail = True
            elif not ("유교문화진흥원" in pcm and "2026-11-01" in pcm and "48일" in pcm):
                print(f"    ! 무인계측 메타가 맞지 않습니다: {pcm}")
                fail = True
            else:
                print("  ✓ 무인계측 패널: 오늘 452 · 전일 599 · 금주 2,614 · 금월 9,459 · 전월 12,961 · 합계 22,420 · 최근 14일 차트")
            if "전시 외" in vdonut:
                print(f"    ! 전시 구분이 없는데 도넛을 그렸습니다: {vdonut[:80]}")
                fail = True
    except Exception as e:  # noqa: BLE001
        print(f"  ✗ {label}: {e}")
        fail = True

print("\n[방문객 입력·저장]")
ctx2 = quickjs.Context()
ctx2.eval(STUB)
try:
    ctx2.eval("new Function(" + json.dumps(script) + ").call(window);")
    ctx2.eval("__handlers['DOMContentLoaded']();")
    # 빈 값 검증
    ctx2.eval("document.querySelector('#vDate').value='2026-12-16'; document.querySelector('#vVisitors').value=''; document.querySelector('#visitorForm').__h.submit({preventDefault:function(){}});")
    err = ctx2.eval("document.querySelector('#vError')")
    shown = ctx2.eval("document.querySelector('#vError').hidden") is False
    msg = ctx2.eval("document.querySelector('#vError').textContent")
    print(f"  {'✓' if shown and '기관방문객' in msg else '✗'} 빈 기관방문객 수는 저장 거부: {msg}")
    fail = fail or not (shown and "기관방문객" in msg)

    # 정상 저장 (데모 모드 → localStorage + 화면 반영)
    ctx2.eval("""
      document.querySelector('#vDate').value = '2026-12-16';
      document.querySelector('#vVisitors').value = '1000';
      document.querySelector('#vEx1').value = '100';
      document.querySelector('#vEx2').value = '50';
      document.querySelector('#vNote').value = '저장 테스트';
      document.querySelector('#visitorForm').__h.submit({preventDefault:function(){}});
    """)
    stored = json.loads(ctx2.eval("window.localStorage.getItem('edu-dashboard.visitors.v2')"))
    saved = [v for v in stored if v['date'] == '2026-12-16']
    cards = ctx2.eval("document.querySelector('#visitorCards').innerHTML")
    if saved and saved[0]['exhibitTotal'] == 150 and "151,805" in cards:
        print(f"  ✓ 방문객 저장: localStorage 직접 입력 {len(stored)}건 · 전시합계 150명 · 기관방문객 151,805명(무인계측 12-16 값 795 대체)")
    else:
        print(f"  ✗ 방문객 저장 실패: {saved} / 카드 {cards[:200]}")
        fail = True
except Exception as e:  # noqa: BLE001
    print(f"  ✗ 방문객 입력: {e}")
    fail = True

print("\n[무인계측 방문객 갱신 (데모 모드)]")
ctx2b = quickjs.Context()
ctx2b.eval(STUB)

def pump2(c):
    while c.execute_pending_job():
        pass

try:
    ctx2b.eval("new Function(" + json.dumps(script) + ").call(window);")
    ctx2b.eval("__handlers['DOMContentLoaded']();")
    # 오늘 날짜 하루 추가/single save
    ctx2b.eval("document.querySelector('#btnPeoplecountSync').__h.click({});")
    opened_pc = ctx2b.eval("document.getElementById('pcModal').hidden") is False
    ctx2b.eval("document.querySelector('#pcDate').value='2026-12-19'; document.querySelector('#pcValue').value='300'; document.querySelector('#btnPcSaveDay').__h.click({});")
    pump2(ctx2b)
    pcards = str(ctx2b.eval("document.querySelector('#peoplecountCards').innerHTML"))
    vcards = str(ctx2b.eval("document.querySelector('#visitorCards').innerHTML"))
    closed_pc = ctx2b.eval("document.getElementById('pcModal').hidden") is True
    ok1 = opened_pc and closed_pc and "300" in pcards and "22,720" in pcards and "151,900" in vcards
    print(f"  {'✓' if ok1 else '✗'} 무인계측 하루 저장: 2026-12-19 300명 → 무인계측 합계 22,720명 · 방문객 카드 151,900명 반영")
    fail = fail or not ok1

    # 여러 날 붙여넣기 (같은 날짜 덮어쓰기)
    ctx2b.eval("document.querySelector('#btnPeoplecountSync').__h.click({});")
    ctx2b.eval("document.querySelector('#pcPaste').value='2026-12-18,500\\n2026-12-17\\t600\\n잘못된 줄'; document.querySelector('#btnPcPasteSave').__h.click({});")
    pump2(ctx2b)
    pcards2 = str(ctx2b.eval("document.querySelector('#peoplecountCards').innerHTML"))
    stored_pc = json.loads(ctx2b.eval("window.localStorage.getItem('edu-dashboard.peoplecount.v1')"))
    ok2 = "22,769" in pcards2 and "500" in pcards2 and len(stored_pc) == 3 and "151,949" in str(ctx2b.eval("document.querySelector('#visitorCards').innerHTML"))
    print(f"  {'✓' if ok2 else '✗'} 무인계측 붙여넣기: 12-17=600·12-18=500·12-19=300 → 무인계측 합계 22,769명 · 방문객 카드 151,949명, 로컬 {len(stored_pc)}일")
    fail = fail or not ok2

    # 빈 값 검증
    ctx2b.eval("document.querySelector('#btnPeoplecountSync').__h.click({});")
    ctx2b.eval("document.querySelector('#pcDate').value='2026-12-20'; document.querySelector('#pcValue').value=''; document.querySelector('#btnPcSaveDay').__h.click({});")
    pc_err = str(ctx2b.eval("document.querySelector('#pcError').textContent"))
    shown_pc = ctx2b.eval("document.querySelector('#pcError').hidden") is False
    ok3 = shown_pc and "방문객수" in pc_err
    print(f"  {'✓' if ok3 else '✗'} 무인계측 빈 값 거부: {pc_err}")
    fail = fail or not ok3
except Exception as e:  # noqa: BLE001
    print(f"  ✗ 무인계측 갱신: {e}")
    fail = True

print("\n[부서 공용 비밀번호 인증]")
def pump(c):
    while c.execute_pending_job():
        pass

ctx3 = quickjs.Context()
ctx3.eval(STUB)
ctx3.eval("""
window.localStorage.setItem('edu-dashboard.api', 'https://script.google.com/macros/s/AKfycbTEST/exec');
var __allow = false;
window.__fetchHandler = function(url){
  if (!__allow || String(url).indexOf('passcode=2027ikcc') < 0) {
    return { ok: false, error: '부서 비밀번호가 올바르지 않습니다.' };
  }
  return { ok: true,
    rows: [{id:'a1', date:'2026-03-04', program:'테스트 프로그램', venue:'대학당', region:'계룡시', target:'성인', count:7, satisfaction:4.4, nps:10}],
    targets: {},
    visitors: [{id:'pv1', date:'2026-12-19', visitors:300, exhibit1:80, exhibit2:60, note:'시트'}],
    peoplecount: [{date:'2026-12-18', visitors:500, note:'시트 무인계측'}] };
};
""")
try:
    ctx3.eval("new Function(" + json.dumps(script) + ").call(window);")
    ctx3.eval("__handlers['DOMContentLoaded']();")
    pump(ctx3)
    opened = ctx3.eval("document.getElementById('authModal').hidden") is False
    badge = ctx3.eval("document.querySelector('#modeBadge').textContent")
    print(f"  {'✓' if opened and '🔒' in badge else '✗'} 비밀번호 없이 접속 → 🔒 인증 모달 (배지: {badge})")
    fail = fail or not (opened and "🔒" in badge)

    # 틀린 비밀번호
    ctx3.eval("document.querySelector('#aPass').value='wrong-pass'; document.querySelector('#authForm').__h.submit({preventDefault:function(){}});")
    pump(ctx3)
    err_shown = ctx3.eval("document.querySelector('#aError').hidden") is False
    err_msg = ctx3.eval("document.querySelector('#aError').textContent")
    still_open = ctx3.eval("document.getElementById('authModal').hidden") is False
    print(f"  {'✓' if err_shown and still_open and '비밀번호' in err_msg else '✗'} 틀린 비밀번호는 거부: {err_msg}")
    fail = fail or not (err_shown and still_open and "비밀번호" in err_msg)

    # 맞는 비밀번호 → 실데이터 로드 + 세션 보관
    ctx3.eval("__allow = true;")
    ctx3.eval("document.querySelector('#aPass').value='2027ikcc'; document.querySelector('#aRemember').checked=false; document.querySelector('#authForm').__h.submit({preventDefault:function(){}});")
    pump(ctx3)
    closed = ctx3.eval("document.getElementById('authModal').hidden") is True
    summary = ctx3.eval("document.querySelector('#summary').innerHTML")
    vcards = ctx3.eval("document.querySelector('#visitorCards').innerHTML")
    sess = ctx3.eval("window.sessionStorage.getItem('edu-dashboard.pass.session')")
    remembered = ctx3.eval("window.localStorage.getItem('edu-dashboard.pass.remember')")
    ok_load = closed and "7" in summary and "151,948" in vcards and "140" in vcards and sess == "2027ikcc"
    print(f"  {'✓' if ok_load else '✗'} 맞는 비밀번호 → 인증·로드 (모달 닫힘 {closed}, 세션 {sess}, 기억 {remembered})")
    if not ok_load:
        print(f"    ! summary={summary[:120]} / vcards={vcards[:120]}")
    fail = fail or not ok_load
    if remembered is not None:
        print("    ! '이 기기에 기억'을 끘는데도 localStorage에 남았습니다.")
        fail = True

    # 인증 후에는 폴링·저장 요청에 passcode가 붙는다
    ctx3.eval("document.querySelector('#vDate').value='2026-12-16'; document.querySelector('#vVisitors').value='400'; document.querySelector('#vEx1').value='50'; document.querySelector('#vEx2').value='40'; document.querySelector('#visitorForm').__h.submit({preventDefault:function(){}});")
    pump(ctx3)
    posts = ctx3.eval("window.__lastPost || ''")
    ok_post = '"action":"addVisitor"' in str(posts) and '"passcode":"2027ikcc"' in str(posts)
    print(f"  {'✓' if ok_post else '✗'} 저장 요청에 action·passcode 포함: {str(posts)[:110]}")
    fail = fail or not ok_post

    # '이 기기에 기억' → localStorage 보관
    ctx3.eval("document.querySelector('#aPass').value='2027ikcc'; document.querySelector('#aRemember').checked=true; document.querySelector('#authForm').__h.submit({preventDefault:function(){}});")
    pump(ctx3)
    kept = ctx3.eval("window.localStorage.getItem('edu-dashboard.pass.remember')")
    print(f"  {'✓' if kept == '2027ikcc' else '✗'} '이 기기에 기억' 선택 → localStorage 보관 ({kept})")
    fail = fail or kept != "2027ikcc"
except Exception as e:  # noqa: BLE001
    print(f"  ✗ 부서 인증: {e}")
    fail = True

print("\n[HTML 현황 보고서 내보내기]")
ctx4 = quickjs.Context()
ctx4.eval(STUB)
try:
    ctx4.eval("new Function(" + json.dumps(script) + ").call(window);")
    ctx4.eval("__handlers['DOMContentLoaded']();")
    ctx4.eval("document.querySelector('#exportScope').value='filtered';")
    ctx4.eval("document.querySelector('#btnReport').__h.click({});")
    name = str(ctx4.eval("window.__lastClick ? window.__lastClick.download : ''"))
    mime = str(ctx4.eval("window.__lastBlob ? window.__lastBlob.type : ''"))
    doc = str(ctx4.eval("window.__lastBlob && window.__lastBlob.parts ? window.__lastBlob.parts[0] : ''"))
    name_ok = name.startswith("교육프로그램_실적_보고서_2026년_") and name.endswith(".html")
    print(f"  {'✓' if name_ok else '✗'} 파일명·형식: {name} ({mime})")
    fail = fail or not name_ok or "text/html" not in mime
    body_ok = doc.startswith("<!DOCTYPE html>") and doc.rstrip().endswith("</html>")
    print(f"  {'✓' if body_ok else '✗'} 단일 HTML 문서 생성({len(doc)}자)")
    fail = fail or not body_ok
    parts_ok = all(x in doc for x in ["1. 핵심 요약", "2. 전년·목표 대비 성과", "4. 프로그램별 실적", "8. 방문객 현황", "10. 실적 목록 (19건)", "<svg", "@media print"])
    print(f"  {'✓' if parts_ok else '✗'} 절·표·SVG 차트·인쇄 스타일 포함 (실적 19건)")
    fail = fail or not parts_ok
    no_ext = ('src="http' not in doc and 'href="http' not in doc and "<link" not in doc)
    print(f"  {'✓' if no_ext else '✗'} 외부 리소스 없이 단독 실행(오프라인 공유 가능)")
    fail = fail or not no_ext

    # 화면 필터(지역) → 보고서도 그 범위만
    ctx4.eval("document.querySelector('#filterRegion').__h.change({target:{value:'천안시'}});")
    ctx4.eval("document.querySelector('#btnReport').__h.click({});")
    doc_f = str(ctx4.eval("window.__lastBlob.parts[0]"))
    f_ok = "10. 실적 목록 (2건)" in doc_f
    print(f"  {'✓' if f_ok else '✗'} 현재 화면(천안시) 보고서 = 2건")
    fail = fail or not f_ok

    # 전체 데이터 → 필터 해제된 해당 연도 전체
    ctx4.eval("document.querySelector('#exportScope').value='all';")
    ctx4.eval("document.querySelector('#btnReport').__h.click({});")
    doc_all = str(ctx4.eval("window.__lastBlob.parts[0]"))
    a_ok = "10. 실적 목록 (19건)" in doc_all and "필터 해제" in doc_all
    print(f"  {'✓' if a_ok else '✗'} 전체 데이터 보고서 = 해당 연도 19건·필터 해제 표기")
    fail = fail or not a_ok

    # 미리보기 버튼 (팝업 불가 환경 → 파일로 대체)
    ctx4.eval("document.querySelector('#btnReportPreview').__h.click({});")
    doc_prev = str(ctx4.eval("window.__lastBlob.parts[0]"))
    prev_ok = doc_prev.startswith("<!DOCTYPE html>")
    print(f"  {'✓' if prev_ok else '✗'} 미리보기 버튼도 동작(팝업 불가 시 내려받기로 대체)")
    fail = fail or not prev_ok
except Exception as e:  # noqa: BLE001
    print(f"  ✗ HTML 보고서: {e}")
    fail = True

print("\n[그래프 형태 전환 (방문객·교육·통합)]")
ctx5 = quickjs.Context()
ctx5.eval(STUB)
try:
    ctx5.eval("new Function(" + json.dumps(script) + ").call(window);")
    ctx5.eval("__handlers['DOMContentLoaded']();")

    def click_seg(sel, attr, value):
        ctx5.eval(
            "document.querySelector('%s').__h.click({target:{closest:function(){return {getAttribute:function(k){return '%s';}};}}});"
            % (sel, value)
        )

    def chart_of(sel):
        return str(ctx5.eval("document.querySelector('%s').innerHTML" % sel))

    shapes = {}
    for mode in ["bar", "line", "cum", "donut"]:
        click_seg("#visitorMode", "data-vmode", mode)
        html_v = chart_of("#visitorChart")
        shapes[mode] = html_v
        good = "<svg" in html_v and "NaN" not in html_v and "undefined" not in html_v
        extra = ("donut-legend" in html_v) if mode == "donut" else ("<path" in html_v if mode in ("line", "cum") else "<rect" in html_v)
        print(f"  {'✓' if good and extra else '✗'} 방문객 {mode} 그래프 ({len(html_v)}자)")
        fail = fail or not (good and extra)

    click_seg("#visitorMode", "data-vmode", "bar")
    click_seg("#visitorRange", "data-vrange", "year")
    hy = chart_of("#visitorChart")
    print(f"  {'✓' if '2026년' in hy else '✗'} 연도별 방문객 그래프 (2026년)")
    fail = fail or not ("2026년" in hy)

    click_seg("#visitorMode", "data-vmode", "line")
    click_seg("#visitorRange", "data-vrange", "overlay")
    ho = chart_of("#visitorChart")
    print(f"  {'✓' if ho.count('<path') >= 1 and '2026년' in ho else '✗'} 연도 겹쳐보기(해마다 선 {ho.count('<path')}개)")
    fail = fail or ho.count("<path") < 1 or "2026년" not in ho

    click_seg("#visitorMode", "data-vmode", "line")
    for form in ["line", "cum", "donut", "bar"]:
        click_seg("#chartForm", "data-cform", form)
        hm = chart_of("#monthlyChart")
        okm = "<svg" in hm and "NaN" not in hm
        extra = "donut-legend" in hm if form == "donut" else ("<path" in hm if form in ("line", "cum") else "<rect" in hm)
        print(f"  {'✓' if okm and extra else '✗'} 교육 월별 {form} 그래프 ({len(hm)}자) — {ctx5.eval("document.querySelector('#monthlyTitle').textContent")}")
        fail = fail or not (okm and extra)

    hc = chart_of("#crossChart")
    cem = chart_of("#crossMeta")
    print(f"  {'✓' if hc and '교육 참여인원' in hc and '기관방문객' in hc else '✗'} 교육·방문객 함께 보기 (막대+선, {len(hc)}자)")
    fail = fail or not (hc and "교육 참여인원" in hc and "기관방문객" in hc)
    if "NaN" in hc or "NaN" in cem:
        print("    ! 통합 그래프에 NaN")
        fail = True
    for form in ["line", "cum", "bar"]:
        click_seg("#crossForm", "data-cform", form)
        if not chart_of("#crossChart"):
            print(f"    ! 통합 그래프 {form} 비어 있음")
            fail = True
except Exception as e:  # noqa: BLE001
    print(f"  ✗ 그래프 형태 전환: {e}")
    fail = True

print("\n[보고용 HTML PPT 내보내기 (KST)]")
from datetime import datetime, timedelta, timezone as _tz

kst = datetime.now(_tz.utc) + timedelta(hours=9)
ctx6 = quickjs.Context()
ctx6.eval(STUB)
try:
    ctx6.eval("new Function(" + json.dumps(script) + ").call(window);")
    ctx6.eval("__handlers['DOMContentLoaded']();")
    ctx6.eval("document.querySelector('#btnDeck').__h.click({});")
    name = str(ctx6.eval("window.__lastClick ? window.__lastClick.download : ''"))
    mime = str(ctx6.eval("window.__lastBlob ? window.__lastBlob.type : ''"))
    doc = str(ctx6.eval("window.__lastBlob && window.__lastBlob.parts ? window.__lastBlob.parts[0] : ''"))
    name_ok = name.startswith("교육프로그램_보고용_PPT_2026년_") and name.endswith(".html")
    stamp_ok = kst.strftime("%Y%m%d") in name
    print(f"  {'✓' if name_ok and stamp_ok else '✗'} 파일명(한국 날짜)·형식: {name} ({mime})")
    fail = fail or not (name_ok and stamp_ok) or "text/html" not in mime
    body_ok = doc.startswith("<!DOCTYPE html>") and doc.rstrip().endswith("</html>")
    slides_ok = doc.count('class="slide') == 7
    print(f"  {'✓' if body_ok and slides_ok else '✗'} 단일 HTML · 16:9 슬라이드 7장({len(doc)}자)")
    fail = fail or not (body_ok and slides_ok)
    parts_ok = all(x in doc for x in ["핵심 요약", "전년 · 목표 대비 성과", "교육 · 방문객 추이", "프로그램 · 대상별 현황",
                                      "충남 15개 시군 · 시설 가동률", "종합 시사점", "ArrowRight", "requestFullscreen", "@media print", "<svg"])
    print(f"  {'✓' if parts_ok else '✗'} 7장 구성·키보드·전체화면·인쇄·차트 포함")
    fail = fail or not parts_ok
    no_ext = ('src="http' not in doc and "<link" not in doc)
    print(f"  {'✓' if no_ext else '✗'} 외부 리소스 없이 단독 실행(오프라인 공유 가능)")
    fail = fail or not no_ext

    ctx6.eval("document.querySelector('#btnDeckRow').__h.click({});")
    name2 = str(ctx6.eval("window.__lastClick.download"))
    print(f"  {'✓' if name2.startswith('교육프로그램_보고용_PPT_') else '✗'} 내보내기 영역 버튼도 동작: {name2}")
    fail = fail or not name2.startswith("교육프로그램_보고용_PPT_")

    # 미리보기(팝업 불가 환경 → 파일로 대체)
    ctx6.eval("document.querySelector('#btnDeckPreview').__h.click({});")
    prev_doc = str(ctx6.eval("window.__lastBlob.parts[0]"))
    prev_ok = prev_doc.startswith("<!DOCTYPE html>") and prev_doc.count('class="slide') == 7
    print(f"  {'✓' if prev_ok else '✗'} PPT 미리보기 버튼도 동작(팝업 불가 시 내려받기로 대체)")
    fail = fail or not prev_ok

    ctx6.eval("document.querySelector('#btnJson').__h.click({});")
    import json as _json
    payload = _json.loads(str(ctx6.eval("window.__lastBlob.parts[0]")))
    exp = payload.get("exportedAt", "")
    json_ok = exp.endswith("+09:00") and exp.startswith(kst.strftime("%Y-%m-%d"))
    print(f"  {'✓' if json_ok else '✗'} JSON 백업 exportedAt도 KST: {exp}")
    fail = fail or not json_ok
except Exception as e:  # noqa: BLE001
    print(f"  ✗ HTML PPT: {e}")
    fail = True

print("\n스모크 테스트 실패" if fail else "\n스모크 테스트 통과")
sys.exit(1 if fail else 0)
