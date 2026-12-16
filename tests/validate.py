#!/usr/bin/env python3
"""교육프로그램 실적 대시보드 검증 스크립트.

1) index.html 내 <script> 구문 검사 (QuickJS)
2) CORE 블록을 QuickJS에서 실행해 집계·가동률·CSV 로직 검증
3) Code.gs 구문 검사
4) HTML에 JS가 참조하는 id가 실제로 있는지 확인

실행: python3 projects/edu-dashboard/tests/validate.py
"""
import json
import pathlib
import re
import sys

import quickjs

ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML = ROOT / "index.html"
GS = ROOT / "apps-script" / "Code.gs"

fails = []
checks = 0


def ok(name, cond, detail=""):
    global checks
    checks += 1
    if cond:
        print(f"  ✓ {name}")
    else:
        print(f"  ✗ {name} {detail}")
        fails.append(name)


def section(title):
    print(f"\n[{title}]")


html = HTML.read_text(encoding="utf-8")

# ── 1. 스크립트 추출 ─────────────────────────────────────────
m = re.search(r"<script>\n(.*?)\n</script>", html, re.S)
if not m:
    print("script 태그를 찾지 못했습니다.")
    sys.exit(1)
script = m.group(1)

section("구문 검사")
ctx = quickjs.Context()
try:
    ctx.eval("new Function(" + json.dumps(script) + ");")
    ok("index.html <script> 구문 오류 0건", True)
except Exception as e:  # noqa: BLE001
    ok("index.html <script> 구문 오류 0건", False, str(e))
    print("\n구문 오류로 이후 검증을 진행할 수 없습니다.")
    sys.exit(1)

if GS.exists():
    try:
        ctx.eval("new Function(" + json.dumps(GS.read_text(encoding="utf-8")) + ");")
        ok("apps-script/Code.gs 구문 오류 0건", True)
    except Exception as e:  # noqa: BLE001
        ok("apps-script/Code.gs 구문 오류 0건", False, str(e))
else:
    ok("apps-script/Code.gs 존재", False)

# ── 2. CORE 블록 실행 ────────────────────────────────────────
core = re.search(r"/\* ==== CORE_START ==== \*/(.*?)/\* ==== CORE_END ==== \*/", script, re.S)
demo = re.search(r"/\* DEMO_START \*/(.*?)/\* DEMO_END \*/", script, re.S)
if not core or not demo:
    print("CORE/DEMO 블록을 찾지 못했습니다.")
    sys.exit(1)

code = core.group(1) + "\n" + demo.group(1) + """
var ROWS = normalizeRows(DEMO_RAW);
var R2026 = filterRows(ROWS, {year:'2026'});
var S = summarize(R2026);
var MONTHS = monthStats(R2026);
var REGIONS26 = regionStats(R2026);
var PROGS = groupStats(R2026, 'program');
var TARGETS26 = groupStats(R2026, 'target');
var CSV = toCSV(ROWS);
var CAL26 = availableCalendar(2026);
var CAL26MID = availableCalendar(2026, '2026-06-15');
var CAL25 = availableCalendar(2025);
var FAC = facilityStats(ROWS, 2026, '2026-12-10');
var TGT = {'2026': {all:{count:30, persons:1300}, programs:{'청소년 인문학당':{count:6, persons:320}}}};
var VIS = normalizeVisitors(DEMO_VISITORS_RAW);
var V2026 = filterVisitors(VIS, {year:'2026'});
var VS = visitorSummary(V2026);
var VM = visitorMonthly(V2026);
var VCSV = toVisitorCSV(VIS);
var VY25 = visitorYearStats(VIS, '2025');
"""
ctx.eval(code)


def js(expr):
    return ctx.eval(expr)


section("데이터 정규화")
ok("예시 데이터 21건", js("ROWS.length") == 21, js("ROWS.length"))
ok("2026년 19건", js("R2026.length") == 19, js("R2026.length"))
ok("숙박 3건 인식", js("ROWS.filter(function(r){return r.stayNights>0}).length") == 3)
ok("1박2일 → 1박", js("detectStayNights({program:'가족캠프 1박2일'})") == 1)
ok("2박3일 → 2박", js("detectStayNights({program:'숙박 2박3일'})") == 2)
ok("숙박 표기 없음 → 0박", js("detectStayNights({program:'충효예 인성교육'})") == 0)
ok("장소 정규화(어울마루)", js("normalizeVenue('어울마루 3층')") == "어울마루")
ok("장소 정규화(외부)", js("normalizeVenue('찾아가는 교육')") == "찾아가는 교육(외부)")
ok("만족도 100점→5점 환산", js("normalizeRow({satisfaction:92.5}).satisfaction") == 4.63,
   js("normalizeRow({satisfaction:92.5}).satisfaction"))
ok("만족도 반올림 4.625→4.63", js("round2(4.625)") == 4.63)
ok("NPS 범위 제한", js("normalizeRow({nps:150}).nps") == 100)

section("기본 집계")
persons26 = js("R2026.reduce(function(a,r){return a+r.count},0)")
ok("총 횟수 19회", js("S.count") == 19)
ok("총 인원 합계", js("S.persons") == persons26, f"{js('S.persons')} vs {persons26}")
ok("15개 시군 중 14개 실시", js("S.regionsCovered") == 14, js("S.regionsCovered"))
ok("계룡시 0건(빈 지역 표시)", js("regionStats(R2026).filter(function(r){return r.name==='계룡시'})[0].count") == 0)
ok("만족도 평균 = 응답 평균(2자리)", js("S.sat") == js("Math.round(R2026.filter(function(r){return r.satisfaction!==null}).reduce(function(a,r){return a+r.satisfaction},0)/R2026.filter(function(r){return r.satisfaction!==null}).length*100)/100"))
ok("만족도 표시 2자리", re.fullmatch(r"\d\.\d{2}", js("fmtSat(S.sat)") or "") is not None, js("fmtSat(S.sat)"))
ok("NPS 평균 계산", js("S.nps") is not None and js("S.npsN") == 16, f"{js('S.nps')} / {js('S.npsN')}")
ok("NPS 표시 부호", js("fmtNps(-12.5)") == "-12.50" and js("fmtNps(45.454)") == "+45.45")

section("월별 집계")
ok("월 횟수 합 = 전체 횟수", js("MONTHS.reduce(function(a,m){return a+m.count},0)") == js("S.count"))
ok("월 인원 합 = 전체 인원", js("MONTHS.reduce(function(a,m){return a+m.persons},0)") == js("S.persons"))
ok("12개월 모두 데이터", js("MONTHS.filter(function(m){return m.count>0}).length") == 12)

section("시군·프로그램·대상 집계")
ok("시군 인원 합 = 전체 인원", js("REGIONS26.reduce(function(a,r){return a+r.persons},0)") == js("S.persons"))
ok("시군 횟수 합 = 전체 횟수", js("REGIONS26.reduce(function(a,r){return a+r.count},0)") == js("S.count"))
ratio_sum = js("Math.round(PROGS.reduce(function(a,g){return a+g.ratio},0)*10)/10")
ok("프로그램 비율 합 100%", abs(ratio_sum - 100) <= 0.3, ratio_sum)
ok("프로그램 8종", js("PROGS.length") == 8, js("PROGS.length"))
ok("대상 인원 합 = 전체 인원", js("TARGETS26.reduce(function(a,g){return a+g.persons},0)") == js("S.persons"))
ok("프로그램 만족도·NPS 노출", js("PROGS[0].sat") is not None and js("PROGS[0].nps") is not None)

section("목표 달성률")
ok("목표 달성률 19/30 = 63.33%", js("achieveRate(19,30)") == 63.33, js("achieveRate(19,30)"))
ok("목표 0이면 null", js("achieveRate(3,0)") is None)
ok("프로그램 목표 조회", js("targetFor(TGT,'2026','청소년 인문학당').count") == 6)
ok("전체 목표 조회", js("targetFor(TGT,'2026',null).persons") == 1300)

section("CSV")
ok("UTF-8 BOM 포함", js("CSV.charCodeAt(0)") == 0xFEFF)
header = js("CSV.split('\\r\\n')[0]")
ok("헤더에 장소·NPS 포함", "장소" in header and "NPS" in header and "숙박박수" in header, header)
ok("데이터 행 21개", js("CSV.split('\\r\\n').filter(function(l){return l.trim()}).length") == 22,
   js("CSV.split('\\r\\n').filter(function(l){return l.trim()}).length"))
ok("만족도 2자리 표기", re.search(r",4\.62,", js("CSV")) is not None)
ok("NPS 2자리 표기", ",43.75," in js("CSV") or ",43.75" in js("CSV"))
csv_esc = js('''toCSV([{id:'x',program:'a,b',note:'"q"',region:'천안시',target:'성인',count:1,satisfaction:null,nps:null,scanUrl:'',updated:'',venue:'',date:'2026-01-01'}])''')
ok("쉼표·따옴표 이스케이프", '"a,b"' in csv_esc and '""q""' in csv_esc, csv_esc)

section("가용 일수 (월·신정·설·추석 제외)")
ok("2026년 전체 365일", js("CAL26.total") == 365)
ok("2026년 월요일 52일", js("CAL26.mondays") == 52)
ok("2026년 가용 310일", js("CAL26.available") == 310, js("CAL26.available"))
ok("2026-01-01~06-15 전체 166일", js("CAL26MID.total") == 166, js("CAL26MID.total"))
ok("2026-01-01~06-15 가용 140일", js("CAL26MID.available") == 140, js("CAL26MID.available"))
ok("2025년 추석이 월요일 → 중복 제외", js("CAL25.mondays") == 52 and js("CAL25.available") == 311,
   f"{js('CAL25.mondays')}/{js('CAL25.available')}")
ok("2026 설날 당일 제외", js("CAL26.days['2026-02-17']") is None)
ok("2026 추석 당일 제외", js("CAL26.days['2026-09-25']") is None)
ok("2026 월요일 제외", js("CAL26.days['2026-03-02']") is None)
ok("2026 평일 포함", js("CAL26.days['2026-03-03']") == 1)
ok("연도별 명절 매핑 2027", js("availableCalendar(2027).days['2027-02-07']") is None)
ok("연도별 명절 매핑 2028", js("availableCalendar(2028).days['2028-10-03']") is None)
ok("2022 개원 반영: 시작일 2022-10-01", js("availableCalendar(2022).start") == "2022-10-01")
ok("2022 전체 가용일 = 92일 중 월 13일 제외 79일", js("availableCalendar(2022).total") == 92 and js("availableCalendar(2022).available") == 79,
   f"{js('availableCalendar(2022).total')}/{js('availableCalendar(2022).available')}")
ok("2022-10-31 기준 가용 26일", js("availableCalendar(2022,'2022-10-31').available") == 26,
   js("availableCalendar(2022,'2022-10-31').available"))
ok("2024 설·추석 제외", js("availableCalendar(2024).days['2024-02-10']") is None and js("availableCalendar(2024).days['2024-09-17']") is None)
ok("2023 설·추석 제외", js("availableCalendar(2023).days['2023-01-22']") is None and js("availableCalendar(2023).days['2023-09-29']") is None)

section("시설 가동률 (기준일 2026-12-10)")
names = [js(f"FAC[{i}].name") for i in range(4)]
used = {js(f"FAC[{i}].name"): js(f"FAC[{i}].used") for i in range(4)}
rates = {js(f"FAC[{i}].name"): js(f"FAC[{i}].rate") for i in range(4)}
ok("4개 시설 집계", names == ["어울마루", "대학당", "청연실", "한옥연수원"], names)
ok("어울마루 사용 6일", used["어울마루"] == 6, used)
ok("대학당 사용 3일", used["대학당"] == 3, used)
ok("청연실 사용 3일", used["청연실"] == 3, used)
ok("한옥연수원 사용 3일(기준일까지) + 기준일 이후 1일", used["한옥연수원"] == 3 and js("FAC[3].outside") == 1,
   f"{used['한옥연수원']} / outside {js('FAC[3].outside')}")
ok("가동률 = 사용/가용(2자리)", rates["어울마루"] == round(6 / 292 * 100, 2), rates)
ok("연간 전체 기준 병기(310일 분모)", js("FAC[0].annualRate") == round(6 / 310 * 100, 2), js("FAC[0].annualRate"))
ok("가용일 = 기준일(12-10)까지 292일", js("FAC[3].available") == 292, js("FAC[3].available"))

section("기준일")
ok("maxDateOf 2026 → 2026-12-10", js("maxDateOf(ROWS,'2026')") == "2026-12-10", js("maxDateOf(ROWS,'2026')"))
ok("maxDateOf 2025 → 2025-11-20", js("maxDateOf(ROWS,'2025')") == "2025-11-20")
ok("연도 목록 내림차순", js("JSON.stringify(yearsOf(ROWS))") == '["2026","2025"]')

section("필터")
ok("지역 필터(천안시) 2건", js("filterRows(ROWS,{region:'천안시'}).length") == 2)
ok("대상 필터(어르신) 5건", js("filterRows(ROWS,{target:'어르신'}).length") == 5)
ok("검색 필터", js("filterRows(ROWS,{q:'캠프'}).length") == 2)
ok("연도+지역 결합", js("filterRows(ROWS,{year:'2025',region:'서산시'}).length") == 1)

# ── 방문객 ─────────────────────────────────────────────
section("방문객 데이터 정규화")
ok("예시 방문객 62건 (2023~2026)", js("VIS.length") == 62, js("VIS.length"))
ok("전시합계 = 1층+2층 (전건)",
   js("VIS.every(function(v){return v.exhibitTotal === v.exhibit1 + v.exhibit2})"))
ok("방문객 수 쉼표 문자열 해석",
   js("normalizeVisitor({date:'2026-01-05',visitors:'1,200',exhibit1:'300',exhibit2:'210'}).visitors") == 1200)
ok("전시합계 자동 계산 (300+210)",
   js("normalizeVisitor({date:'2026-01-05',visitors:1200,exhibit1:300,exhibit2:210}).exhibitTotal") == 510)
ok("음수·빈값은 0", js("normalizeVisitor({visitors:-5,exhibit1:'',exhibit2:null}).exhibitTotal") == 0)
ok("날짜 정규화 2026.3.4", js("normalizeVisitor({date:'2026.3.4'}).date") == "2026-03-04")
ok("저장된 전시합계는 무시하고 재계산",
   js("normalizeVisitor({date:'2026-01-05',visitors:100,exhibit1:10,exhibit2:20,exhibitTotal:999}).exhibitTotal") == 30)

section("방문객 연도 필터·집계")
ok("2026년 26건 (월별 11 + 12월 일별 15)", js("V2026.length") == 26, js("V2026.length"))
ok("2025년 12건", js("filterVisitors(VIS,{year:'2025'}).length") == 12, js("filterVisitors(VIS,{year:'2025'}).length"))
ok("2023년 12건", js("filterVisitors(VIS,{year:'2023'}).length") == 12, js("filterVisitors(VIS,{year:'2023'}).length"))
ok("전체 연도 = 62건", js("filterVisitors(VIS,{year:'all'}).length") == 62)
ok("연도 목록 내림차순 2026~2023", js("JSON.stringify(visitorYearsOf(VIS))") == '["2026","2025","2024","2023"]',
   js("JSON.stringify(visitorYearsOf(VIS))"))
annual_visitors = js("DEMO_VISITORS_RAW.filter(function(v){return String(v.date).slice(0,4)==='2026'}).reduce(function(a,v){return a+v.visitors},0)")
ok("2026 기관방문객 합계 = 원자료 합", js("VS.visitors") == annual_visitors, f"{js('VS.visitors')} vs {annual_visitors}")
ok("전시 합계 = 1층 합 + 2층 합", js("VS.exhibitTotal") == js("VS.exhibit1 + VS.exhibit2"))
ok("최신 입력일 2026-12-15", js("VS.lastDate") == "2026-12-15", js("VS.lastDate"))
ok("입력 일수 26일", js("VS.days") == 26, js("VS.days"))
ok("일평균 = round(기관방문객/일수)", js("VS.avgDaily") == round(js("VS.visitors") / js("VS.days")), js("VS.avgDaily"))
ok("전시 비중 = 전시합계/기관방문객", js("VS.exhibitShare") == round(js("VS.exhibitTotal") / js("VS.visitors") * 100, 2),
   js("VS.exhibitShare"))
ok("빈 집계는 0·null", js("visitorSummary([]).visitors") == 0 and js("visitorSummary([]).exhibitShare") is None)

section("방문객 월별 집계")
ok("월별 기관방문객 합 = 전체", js("VM.reduce(function(a,m){return a+m.visitors},0)") == js("VS.visitors"))
ok("월별 전시1층 합 = 전체", js("VM.reduce(function(a,m){return a+m.exhibit1},0)") == js("VS.exhibit1"))
ok("월별 전시2층 합 = 전체", js("VM.reduce(function(a,m){return a+m.exhibit2},0)") == js("VS.exhibit2"))
ok("1~11월 각 1건", js("VM.slice(0,11).every(function(m){return m.records === 1})"))
ok("12월 일별 15건", js("VM[11].records") == 15, js("VM[11].records"))
ok("월별 전시합계 = 그 달 1층+2층", js("VM.every(function(m){return m.exhibitTotal === m.exhibit1 + m.exhibit2})"))
ok("2025년 연도별 집계 최신일 2025-12-25",
   js("VY25.lastDate") == "2025-12-25" and js("VY25.records") == 12, f"{js('VY25.lastDate')}/{js('VY25.records')}")

section("방문객 CSV")
ok("방문객 CSV UTF-8 BOM", js("VCSV.charCodeAt(0)") == 0xFEFF)
vheader = js("VCSV.split('\\r\\n')[0]")
ok("헤더 = ID·날짜·기관방문객·전시1층·전시2층·전시합계·비고·수정일시",
   vheader == "\ufeffID,날짜,기관방문객,전시1층,전시2층,전시합계,비고,수정일시", vheader)
vlines = [l for l in js("VCSV").split("\r\n") if l.strip()]
ok("데이터 62행 + 헤더", len(vlines) == 63, len(vlines))
row1 = [l for l in vlines if l.startswith("vd202601,")][0].split(",")
ok("CSV 전시합계 = 1층+2층", int(row1[5]) == int(row1[3]) + int(row1[4]), row1)
dec1 = [l for l in vlines if l.startswith("vd20261201,")][0].split(",")
ok("CSV 일별 행 날짜·수치", dec1[1] == "2026-12-01" and int(dec1[2]) == 312, dec1)
vnotes = js('''toVisitorCSV([{id:'x',date:'2026-01-01',visitors:10,exhibit1:1,exhibit2:2,note:'a,b "q"',updated:''}])''')
ok("방문객 CSV 쉼표·따옴표 이스케이프", '"a,b ""q"""' in vnotes, vnotes)

section("방문객 연도 비교")
year_totals = json.loads(js("JSON.stringify(visitorYearsOf(VIS).map(function(y){return visitorSummary(filterVisitors(VIS,{year:y})).visitors}))"))
ok("연도별 합 = 전체 합", sum(year_totals) == js("visitorSummary(VIS).visitors"), f"{year_totals} vs {js('visitorSummary(VIS).visitors')}")
ok("2026년이 가장 큰 연도", js("visitorYearsOf(VIS)[0]") == "2026")

# ── 3. HTML id 참조 확인 ─────────────────────────────────────
section("HTML id 정합성")
ids_used = set(re.findall(r"\$\('#([A-Za-z0-9_-]+)'\)", script))
ids_defined = set(re.findall(r'id="([A-Za-z0-9_-]+)"', html))
dynamic = {"chipReset"}
missing = sorted(ids_used - ids_defined - dynamic)
ok("JS가 참조하는 id가 HTML에 존재", not missing, missing)

# ── 결과 ─────────────────────────────────────────────────────
print(f"\n검증 항목 {checks}개 · 실패 {len(fails)}개")
if fails:
    print("실패:", ", ".join(fails))
    sys.exit(1)
print("모든 검증 통과")
