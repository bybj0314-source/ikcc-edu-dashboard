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
var OFFROWS = officialVisitorRows();
var V2026 = filterVisitors(VIS, {year:'2026'});
var VS = visitorSummary(V2026);
var VM = visitorMonthly(V2026);
var VP26 = visitorPeriods(V2026);
var VCSV = toVisitorCSV(VIS);
var VY25 = visitorYearStats(VIS, '2025');
var VY22 = visitorYearStats(VIS, '2022');
var VALL = visitorSummary(VIS);
var PCMAP = peoplecountDailyMap(PEOPLECOUNT_EMBEDDED.daily, []);
var PCS = peoplecountStats(PCMAP, '2026-12-18');
var PCROWS = peoplecountVisitorRows(PCMAP);
var VEX = normalizeVisitors([{id:'m1',date:'2026-01-10',visitors:300,exhibit1:40,exhibit2:30},{id:'m2',date:'2026-02-10',visitors:200,exhibit1:20,exhibit2:10}]);
var MERGED = mergeVisitorSources(PCROWS, [{id:'v1',date:'2026-12-18',visitors:600,exhibit1:10,exhibit2:20,note:'직접 입력'}]);
var MS = visitorSummary(MERGED);
var MERGED_OFF = mergeVisitorSources(PCROWS, [{id:'v1',date:'2026-12-18',visitors:600,exhibit1:10,exhibit2:20,note:'직접 입력'},{id:'v2',date:'2026-02-03',visitors:500,exhibit1:10,exhibit2:5,note:'공식 기간 내 입력'}], OFFROWS);
var MS_OFF26 = visitorSummary(filterVisitors(MERGED_OFF, {year:'2026'}));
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
person_ratio_sum = js("Math.round(PROGS.reduce(function(a,g){return a+g.personRatio},0)*10)/10")
ok("프로그램 인원 비중 합 100%", abs(person_ratio_sum - 100) <= 0.3, person_ratio_sum)
ok("인원 비중 = 그룹 인원/전체 인원",
   js("PROGS[0].personRatio") == round(js("PROGS[0].persons") / js("S.persons") * 100, 1),
   f"{js('PROGS[0].personRatio')} vs {round(js('PROGS[0].persons') / js('S.persons') * 100, 1)}")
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
section("공식 연도별 방문객 (2022~2026 · 전달 HWP)")
ok("2022년(10~12월) 33,650명", js("OFFICIAL_VISITORS_EMBEDDED.years['2022'].visitors") == 33650)
ok("2023년 117,461명", js("OFFICIAL_VISITORS_EMBEDDED.years['2023'].visitors") == 117461)
ok("2024년 165,500명", js("OFFICIAL_VISITORS_EMBEDDED.years['2024'].visitors") == 165500)
ok("2025년 191,412명", js("OFFICIAL_VISITORS_EMBEDDED.years['2025'].visitors") == 191412)
ok("2026년(1~11월) 142,141명", js("OFFICIAL_VISITORS_EMBEDDED.years['2026'].visitors") == 142141)
ok("2022년 기간 2022-10-01 ~ 2022-12-31 (10월 개원)",
   js("OFFICIAL_VISITORS_EMBEDDED.years['2022'].from") == "2022-10-01" and js("OFFICIAL_VISITORS_EMBEDDED.years['2022'].to") == "2022-12-31")
ok("2026년 기간 2026-01-01 ~ 2026-11-30",
   js("OFFICIAL_VISITORS_EMBEDDED.years['2026'].from") == "2026-01-01" and js("OFFICIAL_VISITORS_EMBEDDED.years['2026'].to") == "2026-11-30")
ok("공식 레코드 5건 생성·source=official·기간 보존",
   js("OFFROWS.length") == 5 and js("OFFROWS.filter(function(v){return v.source==='official' && v.periodFrom && v.periodTo}).length") == 5
   and js("OFFROWS.filter(function(v){return v.date==='2026-11-30'})[0].visitors") == 142141
   and js("OFFROWS.filter(function(v){return v.date==='2026-11-30'})[0].periodLabel") == "2026년(1~11월)")

section("방문객 데이터 정규화")
ok("내장 방문객 23건 = 공식 연간 5건 + 무인계측 12월 18건", js("VIS.length") == 23, js("VIS.length"))
ok("공식 연간 레코드 5건(2022~2026)", js("VIS.filter(function(v){return v.source==='official'}).length") == 5)
ok("무인계측은 12월 18건만 (11월 30건은 공식 기간과 겹쳐 제외)",
   js("VIS.filter(function(v){return v.source==='peoplecount'}).length") == 18
   and js("VIS.filter(function(v){return v.source==='peoplecount' && v.date.slice(0,7)==='2026-11'}).length") == 0)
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
ok("source 보존(peoplecount)", js("normalizeVisitor({date:'2026-12-18',visitors:452,source:'peoplecount'}).source") == "peoplecount")
ok("공식 레코드 기간·라벨 보존",
   js("normalizeVisitor({date:'2026-11-30',visitors:100,source:'official',periodFrom:'2026-01-01',periodTo:'2026-11-30',periodLabel:'2026년(1~11월)'}).periodLabel") == "2026년(1~11월)")
ok("공식 일수 계산 2026년 1~11월 = 334일 · 2022년 10~12월 = 92일 · 2025년 = 365일",
   js("officialSpanDays(OFFROWS.filter(function(v){return v.date==='2026-11-30'})[0])") == 334
   and js("officialSpanDays(OFFROWS.filter(function(v){return v.date==='2022-12-31'})[0])") == 92
   and js("officialSpanDays(OFFROWS.filter(function(v){return v.date==='2025-12-31'})[0])") == 365)

section("방문객 연도 필터·집계 (공식 + 무인계측)")
ok("2026년 19건 (공식 1 + 12월 일별 18)", js("V2026.length") == 19, js("V2026.length"))
ok("2025년 1건(공식)", js("filterVisitors(VIS,{year:'2025'}).length") == 1, js("filterVisitors(VIS,{year:'2025'}).length"))
ok("2023년 1건(공식)", js("filterVisitors(VIS,{year:'2023'}).length") == 1, js("filterVisitors(VIS,{year:'2023'}).length"))
ok("전체 연도 = 23건", js("filterVisitors(VIS,{year:'all'}).length") == 23)
ok("연도 목록 = [2026,2025,2024,2023,2022]", js("JSON.stringify(visitorYearsOf(VIS))") == '["2026","2025","2024","2023","2022"]',
   js("JSON.stringify(visitorYearsOf(VIS))"))
ok("2026 기관방문객 = 공식 1~11월 142,141 + 무인계측 12월 9,459 = 151,600", js("VS.visitors") == 151600, js("VS.visitors"))
ok("2026년에 11월 무인계측(12,961)을 더하지 않음(중복 합산 방지)",
   js("VS.visitors") == 142141 + 9459 and js("VS.visitors") != 142141 + 22420)
ok("연도별 공식 실적: 2025년 191,412 · 2024년 165,500 · 2023년 117,461 · 2022년 33,650",
   js("VY25.visitors") == 191412
   and js("visitorYearStats(VIS,'2024').visitors") == 165500
   and js("visitorYearStats(VIS,'2023').visitors") == 117461
   and js("VY22.visitors") == 33650)
ok("전체 기간 합 = 659,623", js("VALL.visitors") == 659623, js("VALL.visitors"))
ok("전시 합계 = 1층 합 + 2층 합 (공식·무인계측은 0)", js("VS.exhibitTotal") == js("VS.exhibit1 + VS.exhibit2") == 0)
ok("전시 구분 미입력(hasExhibit=false)", js("VS.hasExhibit") is False and js("VS.exhibitRows") == 0)
ok("공식 레코드 1건 · 142,141명", js("VS.officialRecords") == 1 and js("VS.officialVisitors") == 142141)
ok("무인계측 일수·방문객 수 (12월 18일 9,459명)", js("VS.peoplecountDays") == 18 and js("VS.peoplecountVisitors") == 9459)
ok("직접 입력 없음", js("VS.manualRecords") == 0)
ok("최신 입력일 2026-12-18", js("VS.lastDate") == "2026-12-18", js("VS.lastDate"))
ok("입력 일수 352일 = 공식 1~11월 334일 + 12월 18일", js("VS.days") == 352 and js("VS.periodDays") == 334, f"{js('VS.days')}/{js('VS.periodDays')}")
ok("일평균 = round(151,600/352) = 431", js("VS.avgDaily") == round(151600 / 352) == 431, js("VS.avgDaily"))
ok("2025년 연도 집계: 1건 · 191,412명 · 365일 · 일평균 524 · 기준일 2025-12-31",
   js("VY25.records") == 1 and js("VY25.days") == 365 and js("VY25.avgDaily") == 524
   and js("VY25.lastDate") == "2025-12-31" and js("VY25.officialRecords") == 1,
   f"{js('VY25.days')}/{js('VY25.avgDaily')}/{js('VY25.lastDate')}")
ok("2022년 연도 집계: 33,650명 · 92일(10~12월)", js("VY22.visitors") == 33650 and js("VY22.days") == 92)
ok("출처 문구에 공식·무인계측 구분 표기 (12,961 미포함)",
   "공식 연간 집계" in js("visitorSourceText(VS)") and "142,141" in js("visitorSourceText(VS)")
   and "무인계측" in js("visitorSourceText(VS)") and "9,459" in js("visitorSourceText(VS)")
   and "12,961" not in js("visitorSourceText(VS)"), js("visitorSourceText(VS)"))
ok("방문객 출처 안내문에 중복 합산 방지 문구",
   "11월 무인계측" in js("visitorSourceNoteText(VS)") and "더하지" in js("visitorSourceNoteText(VS)"))
ok("전시 비중 = 전시합계/기관방문객", js("VS.exhibitShare") == round(js("VS.exhibitTotal") / js("VS.visitors") * 100, 2),
   js("VS.exhibitShare"))
ok("빈 집계는 0·null", js("visitorSummary([]).visitors") == 0 and js("visitorSummary([]).exhibitShare") is None)

section("방문객 월별·기간 버킷 집계")
ok("visitorMonthly 는 공식 연간 레코드를 월에 넣지 않는다(12월 합 9,459)",
   js("VM.reduce(function(a,m){return a+m.visitors},0)") == 9459)
ok("11월 0건 (무인계측 11월은 공식 집계에 포함되어 제외)", js("VM[10].records") == 0 and js("VM[10].visitors") == 0,
   f"{js('VM[10].records')}/{js('VM[10].visitors')}")
ok("12월 18건 · 9,459명", js("VM[11].records") == 18 and js("VM[11].visitors") == 9459, f"{js('VM[11].records')}/{js('VM[11].visitors')}")
ok("1~10월 기록 없음", js("VM.slice(0,10).every(function(m){return m.records === 0})"))
ok("월별 전시합계 = 그 달 1층+2층", js("VM.every(function(m){return m.exhibitTotal === m.exhibit1 + m.exhibit2})"))
ok("2026년 기간 버킷 2개: 2026년(1~11월) 공식 142,141 + 12월 9,459",
   js("VP26.length") == 2 and js("VP26[0].kind") == "official" and js("VP26[0].label") == "2026년(1~11월)"
   and js("VP26[0].shortLabel") == "1~11월" and js("VP26[0].visitors") == 142141 and js("VP26[0].months.length") == 11
   and js("VP26[1].label") == "12월" and js("VP26[1].visitors") == 9459 and js("VP26[1].shortLabel") == "12월",
   js("JSON.stringify(VP26)")[:300])
ok("기간 버킷 합 = 2026 기관방문객", js("VP26.reduce(function(a,m){return a+m.visitors},0)") == js("VS.visitors"))
ok("2025년 기간 버킷 1개: 공식 1~12월 191,412",
   js("visitorPeriods(filterVisitors(VIS,{year:'2025'})).length") == 1
   and js("visitorPeriods(filterVisitors(VIS,{year:'2025'}))[0].visitors") == 191412
   and js("visitorPeriods(filterVisitors(VIS,{year:'2025'}))[0].shortLabel") == "1~12월")
ok("전체 기간 버킷은 연도 순 (2022→2026, 마지막 12월)",
   js("JSON.stringify(visitorPeriods(VIS).map(function(p){return p.year}))") == '["2022","2023","2024","2025","2026","2026"]',
   js("JSON.stringify(visitorPeriods(VIS).map(function(p){return p.year}))"))
ok("전체 기간 함께 보기: 연도별 기간에 그 해 교육 인원이 붙는다 (2022·2023·2024=0, 2025=91)",
   js("JSON.stringify(crossPeriodSeries(visitorPeriods(VIS), monthStats(ROWS), ROWS).series[1].values)") == "[0,0,0,91,950,51]",
   js("JSON.stringify(crossPeriodSeries(visitorPeriods(VIS), monthStats(ROWS), ROWS).series[1].values)"))
ok("출처 분리: 공식 11월 무인계측은 PEOPLECOUNT_EMBEDDED 에 그대로 보존",
   js("PEOPLECOUNT_EMBEDDED.daily['2026-11-01']") == 253
   and js("peoplecountStats(PCMAP,'2026-12-18').prevMonthTotal") == 12961
   and js("peoplecountStats(PCMAP,'2026-12-18').monthTotal") == 9459)

section("방문객 CSV")
ok("방문객 CSV UTF-8 BOM", js("VCSV.charCodeAt(0)") == 0xFEFF)
vheader = js("VCSV.split('\\r\\n')[0]")
ok("헤더 = ID·날짜·기관방문객·전시1층·전시2층·전시합계·비고·수정일시",
   vheader == "\ufeffID,날짜,기관방문객,전시1층,전시2층,전시합계,비고,수정일시", vheader)
vlines = [l for l in js("VCSV").split("\r\n") if l.strip()]
ok("데이터 23행 + 헤더", len(vlines) == 24, len(vlines))
row1 = [l for l in vlines if l.startswith("pc20261201,")][0].split(",")
ok("CSV 전시합계 = 1층+2층", int(row1[5]) == int(row1[3]) + int(row1[4]), row1)
ok("CSV 일별 행 날짜·수치 (12-01 781)", row1[1] == "2026-12-01" and int(row1[2]) == 781, row1)
ok("CSV 에 11월 무인계측(공식 기간 겹침) 행 없음", not any(l.startswith("pc20261101,") for l in vlines))
offline = [l for l in vlines if l.startswith("off2026,")][0].split(",")
ok("CSV 공식 2026 행 (2026-11-30 · 142,141)", offline[1] == "2026-11-30" and int(offline[2]) == 142141, offline)
ok("CSV 공식 연도별 5행 (2022~2026)",
   all(any(l.startswith("off" + y + ",") for l in vlines) for y in ["2022", "2023", "2024", "2025", "2026"]))
vnotes = js('''toVisitorCSV([{id:'x',date:'2026-01-01',visitors:10,exhibit1:1,exhibit2:2,note:'a,b "q"',updated:''}])''')
ok("방문객 CSV 쉼표·따옴표 이스케이프", '"a,b ""q"""' in vnotes, vnotes)

section("방문객 연도 비교")
year_totals = json.loads(js("JSON.stringify(visitorYearsOf(VIS).slice().reverse().map(function(y){return visitorSummary(filterVisitors(VIS,{year:y})).visitors}))"))
ok("연도별 합 = 전체 합 (2022→2026: 33,650·117,461·165,500·191,412·151,600)",
   year_totals == [33650, 117461, 165500, 191412, 151600] and sum(year_totals) == js("visitorSummary(VIS).visitors") == 659623,
   f"{year_totals} vs {js('visitorSummary(VIS).visitors')}")
ok("2026년이 가장 큰 연도", js("visitorYearsOf(VIS)[0]") == "2026")
ok("연도 증감 확인 (2025−2024 = 25,912)", js("visitorYearStats(VIS,'2025').visitors") - js("visitorYearStats(VIS,'2024').visitors") == 25912)
# ── 무인계측(피플카운트·다인스) ────────────────────────────
section("무인계측 방문객 (피플카운트 · 다인스)")
ok("내장 데이터 기간 2026-11-01 ~ 2026-12-18",
   js("PEOPLECOUNT_EMBEDDED.meta.dataRange") == "2026-11-01 ~ 2026-12-18" and js("PEOPLECOUNT_EMBEDDED.meta.total") == 22420)
ok("내장 일별 합 = 22,420 · 48일",
   js("Object.keys(PEOPLECOUNT_EMBEDDED.daily).length") == 48 and js("Object.keys(PEOPLECOUNT_EMBEDDED.daily).reduce(function(a,k){return a+PEOPLECOUNT_EMBEDDED.daily[k]},0)") == 22420)
ok("오늘(2026-12-18 금) 452명", js("PCS.latestDate") == "2026-12-18" and js("PCS.latestValue") == 452 and js("PCS.latestWeekday") == "금",
   f"{js('PCS.latestDate')}/{js('PCS.latestValue')}/{js('PCS.latestWeekday')}")
ok("latestIsToday = 오늘 기준일과 비교", js("PCS.latestIsToday") is True and js("peoplecountStats(PCMAP,'2026-12-19').latestIsToday") is False)
ok("전일(12-17) 599명 · 증감 -147명 (-24.54%)",
   js("PCS.prevDate") == "2026-12-17" and js("PCS.prevValue") == 599 and js("PCS.diff") == -147 and js("PCS.diffPct") == round(-147/599*100, 2) == -24.54,
   f"{js('PCS.prevValue')}/{js('PCS.diff')}/{js('PCS.diffPct')}")
ok("금주 = 월요일(12-14)~12-18, 5일 · 2,614명",
   js("PCS.weekStart") == "2026-12-14" and js("PCS.weekDays") == 5 and js("PCS.weekTotal") == 2614 and js("PCS.weekAvg") == 523,
   f"{js('PCS.weekStart')}/{js('PCS.weekDays')}/{js('PCS.weekTotal')}/{js('PCS.weekAvg')}")
ok("전주(12-07~12-13) 7일 · 3,828명", js("PCS.prevWeekDays") == 7 and js("PCS.prevWeekTotal") == 3828,
   f"{js('PCS.prevWeekDays')}/{js('PCS.prevWeekTotal')}")
ok("금월(12월 1~18일) 9,459명 · 18일", js("PCS.monthKey") == "2026-12" and js("PCS.monthDays") == 18 and js("PCS.monthTotal") == 9459)
ok("전월(11월) 12,961명 · 30일", js("PCS.prevMonthKey") == "2026-11" and js("PCS.prevMonthDays") == 30 and js("PCS.prevMonthTotal") == 12961)
ok("기간 합계 22,420명 · 48일 · 일평균 467명",
   js("PCS.total") == 22420 and js("PCS.totalDays") == 48 and js("PCS.avgDaily") == 467)
ok("최다일 12-09 975명", js("PCS.maxDate") == "2026-12-09" and js("PCS.maxValue") == 975)
ok("빈 맵은 null", js("peoplecountStats({}, '2026-12-18')") is None)
ok("보완값이 같은 날짜를 덮어쓰고 새 날짜를 더한다",
   js("peoplecountDailyMap(PEOPLECOUNT_EMBEDDED.daily,[{date:'2026-12-18',visitors:500},{date:'2026-12-19',visitors:300}])['2026-12-18']") == 500
   and js("peoplecountDailyMap(PEOPLECOUNT_EMBEDDED.daily,[{date:'2026-12-18',visitors:500},{date:'2026-12-19',visitors:300}])['2026-12-19']") == 300
   and js("peoplecountDailyMap(PEOPLECOUNT_EMBEDDED.daily,[{date:'2026-12-18',visitors:500}])['2026-11-01']") == 253
   and js("peoplecountStats(peoplecountDailyMap(PEOPLECOUNT_EMBEDDED.daily,[{date:'2026-12-19',visitors:300}]),'2026-12-19').latestValue") == 300)
ok("normalizePeoplecountRows: 잘못된 날짜·음수 제외, 같은 날짜 뒤 값 우",
   js("JSON.stringify(normalizePeoplecountRows([{date:'bad',visitors:1},{date:'2026-12-18',visitors:'452'},{date:'2026-12-18',visitors:460},{date:'2026-12-19',visitors:-1}]))") == '[{"date":"2026-12-18","visitors":460,"note":"","updated":""}]',
   js("JSON.stringify(normalizePeoplecountRows([{date:'bad',visitors:1},{date:'2026-12-18',visitors:'452'},{date:'2026-12-18',visitors:460},{date:'2026-12-19',visitors:-1}]))"))
ok("무인계측 → 방문객 레코드 48건 · source=peoplecount · 전시 0",
   js("PCROWS.length") == 48 and js("PCROWS[0].source") == "peoplecount" and js("PCROWS[0].exhibitTotal") == 0 and js("PCROWS[0].id") == "pc20261101")
ok("수동 입력이 같은 날짜를 우선 (전시 1·2층 살림)",
   js("MERGED.length") == 48 and js("MERGED.filter(function(v){return v.date==='2026-12-18'})[0].visitors") == 600
   and js("MERGED.filter(function(v){return v.date==='2026-12-18'})[0].exhibitTotal") == 30
   and js("MERGED.filter(function(v){return v.date==='2026-12-18'})[0].source") == "manual",
   js("JSON.stringify(MERGED.filter(function(v){return v.date==='2026-12-18'})[0])"))
ok("병합 집계: 기관방문객 합 = 22,420 - 452 + 600 = 22,568 · 47일 무인계측 + 1건 수동",
   js("MS.visitors") == 22568 and js("MS.peoplecountDays") == 47 and js("MS.manualRecords") == 1 and js("MS.hasExhibit") is True,
   f"{js('MS.visitors')}/{js('MS.peoplecountDays')}/{js('MS.manualRecords')}")
ok("수동 입력을 새 날짜에 추가하면 49건",
   js("mergeVisitorSources(PCROWS,[{id:'v2',date:'2026-12-19',visitors:300,exhibit1:10,exhibit2:5}]).length") == 49)
ok("붙여넣기 파싱: 날짜,값 / 탭 / 점 표기, 중복은 뒤 값, 잘못된 줄 무시",
   js("JSON.stringify(parsePeoplecountText('날짜,방문객수\\n2026-12-18,452\\n2026-12-17\\t599\\n2026.12.16 795\\n2026-12-18,470\\n2026-13-01,5'))") == '[{"date":"2026-12-16","visitors":795,"note":"무인계측 붙여넣기","updated":""},{"date":"2026-12-17","visitors":599,"note":"무인계측 붙여넣기","updated":""},{"date":"2026-12-18","visitors":470,"note":"무인계측 붙여넣기","updated":""}]',
   js("JSON.stringify(parsePeoplecountText('날짜,방문객수\\n2026-12-18,452\\n2026-12-17\\t599\\n2026.12.16 795\\n2026-12-18,470\\n2026-13-01,5'))"))
ok("최근 14일 시계열 (12/05~12/18)",
   js("peoplecountRecent(PCMAP,14,'2026-12-18').cats.length") == 14 and js("peoplecountRecent(PCMAP,14,'2026-12-18').cats[0]") == "12/5"
   and js("peoplecountRecent(PCMAP,14,'2026-12-18').cats[13]") == "12/18" and js("peoplecountRecent(PCMAP,14,'2026-12-18').values[13]") == 452
   and js("peoplecountRecent(PCMAP,14,'2026-12-18').values[0]") == 144)
ok("무인계측 차트 계열: 전시 0이면 기관방문객만",
   js("JSON.stringify(visitorSeries(visitorMonthly(V2026),12).series.map(function(s){return s.name}))") == '["기관방문객"]')
ok("전시 데이터가 있으면 4계열 (기관·1층·2층·전시 외)",
   js("JSON.stringify(visitorSeries(visitorMonthly(VEX),12).series.map(function(s){return s.name}))") == '["기관방문객","전시 1층","전시 2층","전시 외 방문"]')

# ── 성과 비교·도해·HTML 보고서 ─────────────────────────────
section("성과 비교 (전년·목표 대비)")
ok("증감률 +20%", js("pctChange(120,100)") == 20, js("pctChange(120,100)"))
ok("증감률 -20%", js("pctChange(80,100)") == -20, js("pctChange(80,100)"))
ok("전년 0이면 null", js("pctChange(5,0)") is None)
ok("전년 없으면 null", js("pctChange(5,null)") is None)
ok("증감값 4.62-4.57 = 0.05", js("diffOf(4.62,4.57)") == 0.05, js("diffOf(4.62,4.57)"))
ok("증감률 표시 부호", js("fmtSignedPct(8.25)") == "+8.25%" and js("fmtSignedPct(-3.1)") == "-3.10%",
   f"{js('fmtSignedPct(8.25)')}/{js('fmtSignedPct(-3.1)')}")
ok("증감값 표시(단위)", js("fmtSignedValue(0.05,2,'점')") == "+0.05점", js("fmtSignedValue(0.05,2,'점')"))
metric = json.loads(js("(function(){var m=compareMetric('교육 횟수','회',19,12,30,{key:'count'});return JSON.stringify([m.cur,m.prev,m.diff,m.change,m.target,m.achieve,m.curText,m.prevText,m.achieveText]);})()"))
ok("지표 비교 = 올해·전년·증감·증감률·목표·달성률",
   metric == [19, 12, 7, 58.33, 30, 63.33, "19", "12", "63.33%"], metric)
ok("비교 표 6행(방문객 포함)",
   js("compareTable({cur:{count:19,persons:1001,sat:4.59,nps:39.08,visitors:151504,exhibitTotal:55448},prev:{count:2,persons:91,sat:4.45,nps:27.33,visitors:147201,exhibitTotal:51961},targets:{all:{count:30,persons:1300}},withVisitors:true}).length") == 6)
ok("방문객·전시 줄은 목표 없음",
   js("compareTable({cur:{visitors:10},prev:{visitors:5},targets:{},withVisitors:true})[4].target") is None)
ok("만족도 증감은 소수 2자리",
   js("compareMetric('평균 만족도','점',4.62,4.57,null,{key:'sat',digits:2,kind:'sat'}).diffText") == "+0.05점",
   js("compareMetric('평균 만족도','점',4.62,4.57,null,{key:'sat',digits:2,kind:'sat'}).diffText"))
ok("누적 인원 = 월별 합의 누계",
   js("(function(){var c=cumulativeStats(monthStats(R2026),'persons');return c[c.length-1].cumulative===S.persons && c.every(function(x,i){return i===0||x.cumulative>=c[i-1].cumulative;});})()") is True)

section("도넛·증감 막대 도해 (순수 SVG)")
d = js("donutSvg([{name:'A',value:60,color:'#111'},{name:'B',value:40,color:'#222'}],{size:200,unit:'명',totalLabel:'합계'})")
ok("도넛 SVG 생성", d.startswith("<svg") and d.endswith("</svg>"), d[:40])
ok("도넛 조각 2개(stroke-dasharray)", d.count("stroke-dasharray") == 2, d.count("stroke-dasharray"))
ok("도넛 합계 100 표시", ">100<" in d)
ok("도넛 비율 라벨 60.0%", "60.0%" in d)
ok("도넛에 외부 리소스 없음", "http" not in d)
ok("도넛 합계 0 → 조각 없음", js("donutSvg([{name:'A',value:0}],{})").count("stroke-dasharray") == 0)
leg = js("donutLegend([{name:'A',value:60},{name:'B',value:40}],{unit:'명'})")
ok("범례 2행 · 비중 60.0%", leg.count("<li>") == 2 and "60.0%" in leg, leg[:120])
bars = js("changeBarsSvg([{name:'인원',change:850},{name:'만족도',change:-1.2}],{})")
ok("증감 막대 SVG", bars.startswith("<svg") and "+850.00%" in bars and "-1.20%" in bars)
ok("증감 막대 상승·하락 색 구분", "#0f766e" in bars and "#b42318" in bars)
cap = js("changeBarsSvg([{name:'인원',change:850},{name:'만족도',change:3.15}],{})")
ok("증감 막대는 ±100%에서 자름", "▸" in cap and "100%에서 자름" in cap)
ok("자른 뒤에도 모든 지표 막대 표시", cap.count("<rect") == 2, cap.count("<rect"))
mchart = js("monthlyChartSvg(monthStats(R2026),{metric:'cum',id:'t1'})")
ok("월별 차트 누적 모드", "누적 참여 인원" in mchart and mchart.count("<rect") >= 12)
vchart = js("visitorChartSvg(VP26,{mode:'month',id:'t2'})")
ok("방문객 차트(기간 버킷): 기관방문객만 · 1~11월 142,141 · 12월 9,459 (11월 무인계측 미포함)",
   "기관방문객" in vchart and "전시 1층" not in vchart and "142,141" in vchart and "9,459" in vchart and "12,961" not in vchart)
vchart_ex = js("visitorChartSvg([{month:1,visitors:300,exhibit1:40,exhibit2:30,exhibitTotal:70,records:1},{month:2,visitors:200,exhibit1:20,exhibit2:10,exhibitTotal:30,records:1}],{mode:'month',id:'t2x'})")
ok("전시 데이터가 있는 차트 3계열", "기관방문객" in vchart_ex and "전시 1층" in vchart_ex and "전시 2층" in vchart_ex)
vcum = js("visitorChartSvg(VP26,{mode:'cum',id:'t3'})")
ok("방문객 차트 누적 모드", "누적 기관방문객" in vcum and "누적 전시 관람" not in vcum and "151,600" in vcum)

section("HTML 현황 보고서")
js("var RMODEL = buildReportModel({rows:R2026, prevRows:filterRows(ROWS,{year:'2025'}), visitors:V2026, prevVisitors:filterVisitors(VIS,{year:'2025'}), allRows:ROWS, allVisitors:VIS, year:'2026', targets:TGT, basisDate:'2026-12-10', scopeText:'현재 화면', sourceText:'데모 데이터', generatedAt:'2026-12-17 21:30:00'});")
js("var RHTML = reportHtml(RMODEL);")
rhtml = js("RHTML")
ok("모델: 올해 19건 · 전년 2건", js("RMODEL.s.count") == 19 and js("RMODEL.prevS.count") == 2)
ok("모델: 전년 비교 6행", js("RMODEL.cmp.length") == 6, js("RMODEL.cmp.length"))
ok("모델: 월별 12개월(기준일까지)", js("RMODEL.monthly.length") == 12, js("RMODEL.monthly.length"))
ok("모델: 프로그램 8종 · 대상 6종", js("RMODEL.groups.length") == 8 and js("RMODEL.tgroups.length") == 6,
   f"{js('RMODEL.groups.length')}/{js('RMODEL.tgroups.length')}")
ok("모델: 연도별 추이 5개년 (2022~2026, 교육·방문객 연도 합집합)",
   js("RMODEL.trend.length") == 5 and js("RMODEL.trend[0].year") == "2022" and js("RMODEL.trend[4].year") == "2026", js("RMODEL.trend.length"))
ok("모델: 방문객 연도표 5개년 (vyearly)",
   js("RMODEL.vyearly.length") == 5 and js("RMODEL.vyearly[4].v.visitors") == 151600 and js("RMODEL.vyearly[0].v.visitors") == 33650)
ok("모델: 2026년 기간 버킷 2개", js("RMODEL.vperiods.length") == 2 and js("RMODEL.vperiods[0].visitors") == 142141 and js("RMODEL.vperiods[1].visitors") == 9459)
ok("모델: 방문객 151,600 · 전년 191,412 · 증감 -20.80%",
   js("RMODEL.v.visitors") == 151600 and js("RMODEL.prevV.visitors") == 191412 and js("RMODEL.cmp[4].change") == -20.8,
   f"{js('RMODEL.v.visitors')}/{js('RMODEL.prevV.visitors')}/{js('RMODEL.cmp[4].change')}")
ok("모델: 시설 4개", js("RMODEL.fac.length") == 4)
ok("보고서: 단일 HTML 문서", rhtml.startswith("<!DOCTYPE html>") and rhtml.rstrip().endswith("</html>"), rhtml[:40])
ok("보고서: 외부 리소스·CDN 없음",
   'src="http' not in rhtml and 'href="http' not in rhtml and "<link" not in rhtml and "<script" not in rhtml)
ok("보고서: 인라인 CSS·인쇄 스타일", "<style>" in rhtml and "@media print" in rhtml and "@page" in rhtml)
ok("보고서: KPI 카드 7개 이상", rhtml.count('class="kcard"') >= 7, rhtml.count('class="kcard"'))
ok("보고서: 10개 절", rhtml.count('<h2 class="sec">') == 10, rhtml.count('<h2 class="sec">'))
ok("보고서: SVG 차트 4개 이상", rhtml.count("<svg") >= 4, rhtml.count("<svg"))
ok("보고서: 표 머리글(지표·전년·올해·증감률)", "전년(2025년)" in rhtml and "올해(2026년)" in rhtml and "증감률" in rhtml)
ok("보고서: 15개 시군 모두 표기", all(n in rhtml for n in ["천안시", "계룡시", "태안군"]))
ok("보고서: 방문객 절(151,600명 · 공식+무인계측 출처 안내)",
   "8. 방문객 현황 (기관)" in rhtml and "기관방문객" in rhtml and "151,600" in rhtml
   and "142,141" in rhtml and "9,459" in rhtml and "공식 연간 집계" in rhtml and "무인계측" in rhtml
   and "11월 무인계측" in rhtml)
ok("보고서: 연도별 방문객 2022~2026 실제 수치",
   all(v in rhtml for v in ["33,650", "117,461", "165,500", "191,412", "151,600"]) and "연도별 방문객 (2022~2026년)" in rhtml)
ok("보고서: 연도별 추이 최근 5개년", "9. 연도별 추이 (최근 5개년)" in rhtml)
ok("보고서: 목표 달성률 표기", "63.33%" in rhtml)
ok("보고서: 전년 증감률 표기", "+850.00%" in rhtml)
ok("보고서: 개인정보·산출 기준 안내", "개인정보" in rhtml and "산출 기준" in rhtml)
ok("보고서: 작성 시각·출처 표기", "2026-12-17 21:30:00" in rhtml and "데모 데이터" in rhtml)
xss = js("reportHtml(buildReportModel({rows:[{id:'x1',date:'2026-03-04',program:'<script>alert(1)</script>',venue:'대학당',region:'계룡시',target:'성인',count:5,satisfaction:4.5,nps:10,note:'<b>x</b>',stayNights:0}],visitors:[],year:'2026',targets:{},basisDate:'2026-03-04'}))")
ok("보고서: 입력값 HTML 이스케이프", "<script>alert(1)" not in xss and "&lt;script&gt;alert(1)&lt;/script&gt;" in xss)
empty_rpt = js("reportHtml(buildReportModel({rows:[],visitors:[],year:'2026',targets:{},basisDate:'2026-01-01'}))")
ok("보고서: 실적 0건도 오류 없이 생성", empty_rpt.startswith("<!DOCTYPE html>") and "실적이 없습니다" in empty_rpt)

# ── 3. HTML id 참조 확인 ─────────────────────────────────────
# ── 한국 시간(KST) 기준 ───────────────────────────────────
from datetime import datetime, timedelta, timezone

kst_now = datetime.now(timezone.utc) + timedelta(hours=9)

section("한국 시간(KST · UTC+9) 기준")
ok("KST 날짜 = UTC+9 (UTC 11-17 14:30 → 11-17)", js("kstDateStr(Date.UTC(2026,11,17,14,30,0))") == "2026-12-17",
   js("kstDateStr(Date.UTC(2026,11,17,14,30,0))"))
ok("KST 자정 넘김 (UTC 11-17 15:30 → 11-18)", js("kstDateStr(Date.UTC(2026,11,17,15,30,0))") == "2026-12-18",
   js("kstDateStr(Date.UTC(2026,11,17,15,30,0))"))
ok("KST 시각 표기 (UTC 01-01 00:00 → 09:00)", js("kstStampStr(Date.UTC(2026,0,1,0,0,0))") == "2026-01-01 09:00:00",
   js("kstStampStr(Date.UTC(2026,0,1,0,0,0))"))
ok("KST ISO에 +09:00 표기", js("kstIsoStr(Date.UTC(2026,0,1,0,0,0))") == "2026-01-01T09:00:00+09:00",
   js("kstIsoStr(Date.UTC(2026,0,1,0,0,0))"))
ok("파일명 타임스탬프도 KST (UTC 12-17 15:05 → 20261218-0005)",
   js("kstFileStamp(Date.UTC(2026,11,17,15,5,0))") == "20261218-0005", js("kstFileStamp(Date.UTC(2026,11,17,15,5,0))"))
ok("오늘 날짜 = KST 오늘", js("kstDateStr()") == kst_now.strftime("%Y-%m-%d"), js("kstDateStr()"))
ok("요일·KST 라벨", js("kstLabel(Date.UTC(2026,11,17,3,0,0))").startswith("2026년 12월 17일 (목) KST"),
   js("kstLabel(Date.UTC(2026,11,17,3,0,0))"))
ok("보고서 기본 기준일도 KST 오늘", js("buildReportModel({rows:[],visitors:[],year:''}).basisText") == kst_now.strftime("%Y-%m-%d"),
   js("buildReportModel({rows:[],visitors:[],year:''}).basisText"))
ok("스크립트에 UTC ISO 날짜 사용 없음", "toISOString" not in script and "new Date().getFullYear()" not in script)

# ── 그래프 형태 선택 ─────────────────────────────────────
section("그래프 형태(막대·꺾은선·누적·구성)")
CATS = "['1월','2월','3월']"
BAR_SERIES = "[{name:'기관방문객',values:[100,200,0],color:'#1f4e79'},{name:'전시 1층',values:[40,60,10],color:'#c9a227'}]"
bar = js(f"chartSvg({CATS},{BAR_SERIES},{{mode:'bar',unit:'명',label:'월별 방문객',id:'t1'}})")
ok("막대: SVG 생성", bar.startswith("<svg") and bar.endswith("</svg>"), bar[:40])
ok("막대: 0값은 그리지 않음(막대 5개 + 범례 2개)", bar.count("<rect") == 7, bar.count("<rect"))
ok("막대: 값·단위 툴팁", "1월 · 기관방문객 100 명" in bar)
bar_vals = js("chartSvg(['2022년','2023년'],[{name:'기관방문객',values:[33650,117461]}],{mode:'bar',unit:'명',showValues:true})")
ok("막대: showValues 면 막대 위 값 라벨 (33,650 · 117,461)", "val-label" in bar_vals and ">33,650<" in bar_vals and ">117,461<" in bar_vals, bar_vals[:200])
line = js(f"chartSvg({CATS},{BAR_SERIES},{{mode:'line',unit:'명',id:'t2'}})")
ok("꺾은선: 선 2개 + 점 6개", line.count("<path") == 2 and line.count("<circle") == 6,
   f"{line.count('<path')}/{line.count('<circle')}")
ok("꺾은선: 막대 없음(범례 사각형만)", line.count("<rect") == 2, line.count("<rect"))
cum = js(f"chartSvg({CATS},{BAR_SERIES},{{mode:'cum',unit:'명',id:'t3'}})")
ok("누적: 누계 값 표시(100→300)", "2월 · 기관방문객 300 명" in cum and "3월 · 기관방문객 300 명" in cum, cum[:0])
donut = js(f"chartSvg({CATS},{BAR_SERIES},{{mode:'donut',unit:'명'}})")
ok("구성: 도넛 + 범례", "<svg" in donut and "donut-legend" in donut and "기관방문객" in donut)
ok("구성: 비중 표시(기관 73.2%)", "73.2%" in donut, donut.count("%"))
cat_donut = js("chartSvg(['1월','2월'],[{name:'참여 인원',values:[300,100]}],{mode:'donut',groupBy:'cat',unit:'명'})")
ok("구성: 항목별(groupBy cat) 비중", "1월" in cat_donut and "75.0%" in cat_donut, cat_donut[:0])
right = js("chartSvg(['1월','2월','3월'],[{name:'참여 인원',values:[300,450,380]},{name:'평균 만족도',values:[4.5,4.8,null],axis:'right'}],{mode:'line',rightMax:5,rightLabel:'만족도'})")
ok("오른쪽 축(만족도 0~5) 별도 눈금", "만족도" in right and ">5.0<" in right, right.count("axis-r"))
ok("그래프에 외부 리소스 없음", all("http" not in x for x in [bar, line, cum, donut, right]))
ok("계열별 단위·소수 자릿수(만족도 4.62점)",
   "4.62 점" in js("chartSvg(['1월'],[{name:'평균 만족도',values:[4.62],axis:'right',unit:'점',digits:2}],{mode:'line',rightMax:5})")
   and "(점)" in js("chartSvg(['1월'],[{name:'평균 만족도',values:[4.62],axis:'right',unit:'점',digits:2}],{mode:'line',rightMax:5})"))
ok("단위가 다른 두 계열을 한 그래프에(방문객·교육 인원)",
   "기관방문객(명)" in js("chartSvg(['1월'],[{name:'기관방문객',values:[100],unit:'명'},{name:'교육 참여인원',values:[30],axis:'right',unit:'명'}],{mode:'bar'})"))
empty_chart = js("chartSvg([],[] ,{mode:'bar'})")
ok("데이터 없으면 안내 문구", "empty-state" in empty_chart)

section("방문객·교육 시계열 만들기")
vser = js("visitorSeries(visitorMonthly(VEX), 12)")
ok("전시 데이터 있으면 월별 계열 4개(기관·1층·2층·전시 외)", js("JSON.stringify(visitorSeries(visitorMonthly(VEX),12).series.map(function(s){return s.name}))")
   == '["기관방문객","전시 1층","전시 2층","전시 외 방문"]')
ok("전시 외 = 기관방문객 − 전시합계",
   js("visitorSeries(visitorMonthly(VEX),12).series[3].values.reduce(function(a,b){return a+b},0)")
   == js("visitorSummary(VEX).visitors - visitorSummary(VEX).exhibitTotal"))
ok("무인계측만 있으면 월별 계열 1개(기관방문객)",
   js("JSON.stringify(visitorSeries(visitorMonthly(V2026),12).series.map(function(s){return s.name}))") == '["기관방문객"]')
ok("연도별 계열 [2022년..2026년]", js("JSON.stringify(visitorYearlySeries(VIS).cats)") == '["2022년","2023년","2024년","2025년","2026년"]',
   js("JSON.stringify(visitorYearlySeries(VIS).cats)"))
ok("연도별 기관방문객 = 33,650·117,461·165,500·191,412·151,600",
   js("JSON.stringify(visitorYearlySeries(VIS).series[0].values)") == "[33650,117461,165500,191412,151600]",
   js("JSON.stringify(visitorYearlySeries(VIS).series[0].values)"))
ov = js("visitorMonthlyOverlay(VIS)")
ok("연도 겹쳐보기: 월별 자료가 있는 2026년만 선 (12개월 · 12월 9,459 · 11월 null)",
   js("visitorMonthlyOverlay(VIS).series.length") == 1 and js("visitorMonthlyOverlay(VIS).cats.length") == 12
   and js("visitorMonthlyOverlay(VIS).series[0].name") == "2026년" and js("visitorMonthlyOverlay(VIS).series[0].values[11]") == 9459
   and js("visitorMonthlyOverlay(VIS).series[0].values[10]") is None)
ok("연도 겹쳐보기: 입력 없는 달은 null", js("JSON.stringify(visitorMonthlyOverlay(normalizeVisitors([{id:'a',date:'2026-02-03',visitors:100}])).series[0].values.slice(0,4))") == "[null,100,null,null]",
   js("JSON.stringify(visitorMonthlyOverlay(normalizeVisitors([{id:'a',date:'2026-02-03',visitors:100}])).series[0].values.slice(0,4))"))
ok("교육 월별 계열: 인원 + 만족도(오른쪽 축)",
   js("educationSeries(monthStats(R2026),'persons').series[1].axis") == "right")
cross = js("crossSeries(visitorMonthly(V2026), monthStats(R2026), 12)")
ok("교육·방문객 함께 보기 2계열", js("crossSeries(visitorMonthly(V2026),monthStats(R2026),12).series.length") == 2)
ok("함께 보기: 방문객·교육 인원이 같은 달에", js("crossSeries(visitorMonthly(V2026),monthStats(R2026),12).series[0].values[0]") == js("VM[0].visitors")
   and js("crossSeries(visitorMonthly(V2026),monthStats(R2026),12).series[1].values[0]") == js("monthStats(R2026)[0].persons"))
ok("함께 보기(기간 버킷): 1~11월 공식 142,141 · 12월 9,459",
   js("JSON.stringify(crossPeriodSeries(VP26,monthStats(R2026)).cats)") == '["1~11월","12월"]'
   and js("crossPeriodSeries(VP26,monthStats(R2026)).series[0].values[0]") == 142141
   and js("crossPeriodSeries(VP26,monthStats(R2026)).series[0].values[1]") == 9459)
ok("함께 보기(기간 버킷): 기간별 교육 인원 합 = 연간 교육 인원",
   js("crossPeriodSeries(VP26,monthStats(R2026)).series[1].values[0] + crossPeriodSeries(VP26,monthStats(R2026)).series[1].values[1]") == js("S.persons"))
ok("시군 가로막대 15개", js("regionBarsSvg(regionStats(R2026)).split('<rect').length - 1") >= 15)

# ── 보고용 HTML PPT ─────────────────────────────────────
section("보고용 HTML PPT (16:9 슬라이드 덱)")
js("var DECK = deckHtml(RMODEL);")
dhtml = js("DECK")
ok("PPT: 단일 HTML 문서", dhtml.startswith("<!DOCTYPE html>") and dhtml.rstrip().endswith("</html>"))
ok("PPT: 7장 슬라이드", dhtml.count('class="slide') == 7, dhtml.count('class="slide'))
ok("PPT: 16:9 크기(1280×720)", "width:1280px" in dhtml and "height:720px" in dhtml)
ok("PPT: 표지 제목", "교육 · 방문객 실적 보고" in dhtml and "한국유교문화진흥원" in dhtml)
ok("PPT: 슬라이드 제목 7종", all(t in dhtml for t in ["핵심 요약", "전년 · 목표 대비 성과", "교육 · 방문객 추이",
   "프로그램 · 대상별 현황", "충남 15개 시군 · 시설 가동률", "종합 시사점"]))
ok("PPT: KPI 카드 6장", dhtml.count('class="kpi"') == 6, dhtml.count('class="kpi"'))
ok("PPT: 차트 SVG 5개 이상", dhtml.count("<svg") >= 5, dhtml.count("<svg"))
ok("PPT: 키보드 ←/→ 넘기기", "ArrowRight" in dhtml and "ArrowLeft" in dhtml and "keydown" in dhtml)
ok("PPT: 화면 클릭으로 넘기기", 'deck.addEventListener("click"' in dhtml)
ok("PPT: 전체화면·인쇄", "requestFullscreen" in dhtml and "window.print()" in dhtml and "@media print" in dhtml)
ok("PPT: 16:9 인쇄 페이지", "@page{size:297mm 167mm" in dhtml)
ok("PPT: 외부 리소스 없음(오프라인 실행)", 'src="http' not in dhtml and "<link" not in dhtml)
ok("PPT: 작성 시각 KST 표기", "2026-12-17 21:30:00" in dhtml)
ok("PPT: 방문객 2022~2026 실제 수치 (151,600·191,412·165,500·117,461·33,650)",
   all(v in dhtml for v in ["151,600", "191,412", "165,500", "117,461", "33,650"]))
ok("PPT: 방문객 출처 문구", "2022~2025년 공식 연간 집계" in dhtml and "무인계측 12월" in dhtml)
ok("PPT: 장 번호 표시(표지 제외 6개 + 현재 1/7)", "1 / 7" in dhtml and "7 / 7" in dhtml and dhtml.count('class="pg"') == 6, dhtml.count('class="pg"'))
ok("PPT: 종합 시사점 문장", dhtml.count('class="card"') >= 4, dhtml.count('class="card"'))
empty_deck = js("deckHtml(buildReportModel({rows:[],visitors:[],year:'2026',targets:{},basisDate:'2026-01-01'}))")
ok("PPT: 실적 0건도 오류 없이 생성", empty_deck.startswith("<!DOCTYPE html>") and empty_deck.count('class="slide') == 7)
xss_deck = js("deckHtml(buildReportModel({rows:[{id:'x1',date:'2026-03-04',program:'<script>alert(1)</script>',venue:'대학당',region:'계룡시',target:'성인',count:5,satisfaction:4.5,nps:10,note:'<b>x</b>',stayNights:0}],visitors:[],year:'2026',targets:{},basisDate:'2026-03-04'}))")
ok("PPT: 입력값 HTML 이스케이프", "<script>alert(1)" not in xss_deck and "&lt;script&gt;alert(1)&lt;/script&gt;" in xss_deck)

section("부서 공용 비밀번호 (Code.gs)")
gs_text = GS.read_text(encoding="utf-8") if GS.exists() else ""
ok("DEPT_PASSCODE 기본값 2027ikcc", 'DEPT_PASSCODE = "2027ikcc"' in gs_text)
ok("checkPasscode_ 정의", "function checkPasscode_(" in gs_text)
ok("doGet 에서 passcode 검사", "checkPasscode_(params.passcode)" in gs_text)
ok("doPost 에서 passcode 검사", "checkPasscode_(body.passcode)" in gs_text)
ok("오류 문구 상수", "부서 비밀번호가 올바르지 않습니다." in gs_text)
for label, arg, expected in [("일치", "'2027ikcc'", True), ("불일치", "'nope'", False),
                             ("빈 값", "''", False), ("누락(undefined)", "undefined", False)]:
    c = quickjs.Context()
    c.eval(gs_text)
    got = c.eval(f"checkPasscode_({arg})")
    ok(f"Code.gs 비밀번호 {label} → {expected}", got == expected, got)
ok("Code.gs 오류 문구", c.eval("PASSCODE_ERROR") == "부서 비밀번호가 올바르지 않습니다.")

c_open = quickjs.Context()
c_open.eval(gs_text.replace('DEPT_PASSCODE = "2027ikcc"', 'DEPT_PASSCODE = ""'))
ok("DEPT_PASSCODE 가 빈 문자열이면 잠금 해제",
   c_open.eval("checkPasscode_('')") is True and c_open.eval("checkPasscode_('아무거나')") is True)

section("부서 인증 (index.html)")
ok("🔒 부서 인증 모달·비밀번호 입력칸",
   'id="authModal"' in html and 'id="aPass"' in html and 'id="aRemember"' in html and 'id="btnAuth"' in html)
ok("연동 설정에 부서 공용 비밀번호 칸", 'id="sPass"' in html and 'id="sPassToggle"' in html)
ok("설정에 기기 비밀번호 삭제 버튼", 'id="btnForgetPass"' in html)
ok("스캔 개인정보 안내 문구", "개인정보가 포함된 설문지는 해당 부분을 가리거나 수기 입력" in html)
ok("API 요청에 passcode 전송 (GET/POST)",
   "function withPasscode(" in script and "withPasscode({ t: Date.now() })" in script and "body.passcode = state.passcode" in script)
ok("잠금 상태 배지", "🔒 부서 인증 필요" in script)
ok("비밀번호는 sessionStorage/localStorage 에 보관", "sessionStorage" in script and "SS.pass" in script)
ok("비밀번호 오류 판별", "function isPasscodeError(" in script)

section("무인계측 시트 (Code.gs)")
ok("무인계측 시트 상수·헤더", "SHEET_PEOPLECOUNT = '무인계측'" in gs_text and "PC_HEADERS = ['날짜', '방문객수', '비고', '수집일시']" in gs_text)
ok("doGet 응답에 peoplecount 포함", "var peoplecount = readPeoplecount_();" in gs_text and "peoplecount: peoplecount" in gs_text)
ok("doPost action syncpeoplecount", "action === 'syncpeoplecount'" in gs_text and "function syncPeoplecount_(body)" in gs_text)
ok("무인계측 시트 자동 생성·서식", "function sheetPeoplecount_()" in gs_text and "formatPeoplecountSheet_(sh)" in gs_text)
ok("setup 에서 무인계측 시트 준비", "var peoplecount = sheetPeoplecount_();" in gs_text)
ok("대시보드가 peoplecount 응답을 읽는다", "function payloadPeoplecount(data)" in script and "data.peoplecount" in script)
ok("대시보드 syncPeoplecount 액션 전송", "action:'syncPeoplecount'" in script and "syncPeoplecount(rows)" in script)
ok("무인계측 모달 HTML", 'id="pcModal"' in html and 'id="btnPcSaveDay"' in html and 'id="btnPcPasteSave"' in html and 'id="btnPeoplecountSync"' in html)
ok("무인계측 패널 HTML", 'id="peoplecountPanel"' in html and 'id="peoplecountCards"' in html and 'id="peoplecountChart"' in html)
ok("대시보드에 비밀번호·쿠키·토큰·타 기관 데이터 없음",
   "210.116.92.160" not in script and "210.116.92.160" not in html and "document.cookie" not in script
   and "accessToken" not in script and "Authorization" not in script
   and not any(n in script for n in ["강경읍", "채운", "관촉사", "노성", "연산", "상월", "벌곡", "부적", "양촌", "가야곡", "은진", "취암", "성동"]))

section("자동 백업 (Drive)")
ok("백업 폴더 상수", "BACKUP_FOLDER_NAME = '교육프로그램_자동백업'" in gs_text)
ok("날짜 파일명 규칙", "BACKUP_PREFIX = 'ikcc_edu_backup_'" in gs_text and "'yyyy-MM-dd'" in gs_text)
ok("doPost 저장 후 자동 백업 호출", "autoBackupToDrive_()" in gs_text.split("function doPost")[1].split("/* ─")[0])
ok("백업 실패가 본 저장을 막지 않음", "return { ok: false, name: name, error:" in gs_text)

# DriveApp·PropertiesService·Utilities 스텁으로 실제 동작 검사
BACKUP_HARNESS = r"""
var __files = {};
var __folders = {};
function __mkFolder(name){
  var id = 'F_' + name;
  __folders[id] = name;
  return {
    getId: function(){ return id; },
    getName: function(){ return name; },
    getFilesByName: function(n){
      var keys = [];
      for (var k in __files){ if (__files[k].name === n && __files[k].folder === id) keys.push(k); }
      var i = 0;
      return { hasNext: function(){ return i < keys.length; }, next: function(){ return __files[keys[i++]]; } };
    },
    createFile: function(name, content, mime){
      var fid = 'file_' + name;
      __files[fid] = { name: name, folder: id, content: content, mime: String(mime), setContent: function(c){ this.content = c; } };
      return __files[fid];
    }
  };
}
var __props = {};
var PropertiesService = { getScriptProperties: function(){ return { getProperty: function(k){ return __props[k] === undefined ? null : __props[k]; }, setProperty: function(k, v){ __props[k] = v; } }; } };
var DriveApp = {
  getFoldersByName: function(n){
    var f = __mkFolder(n);
    return { hasNext: function(){ return true; }, next: function(){ return f; } };
  },
  createFolder: function(n){ return __mkFolder(n); },
  getFolderById: function(id){ return __mkFolder(__folders[id] || 'x'); }
};
var Utilities = { formatDate: function(d, tz, fmt){ var t = new Date(d.getTime() + 9 * 3600 * 1000); return t.toISOString().slice(0, 10); } };
var MimeType = { JSON: 'application/json' };
/* 시트 읽기는 이미 검증된 다른 함수들로 대체 */
readRows_ = function(){ return [{ id: 'r1' }, { id: 'r2' }]; };
readTargets_ = function(){ return { '2026': { all: { count: 30, persons: 1300 }, programs: {} } }; };
readVisitors_ = function(){ return [{ id: 'v1', visitors: 100 }]; };
readPeoplecount_ = function(){ return [{ date: '2026-12-18', visitors: 452 }]; };
"""
cb = quickjs.Context()
cb.eval(gs_text)
cb.eval(BACKUP_HARNESS)
first = cb.eval("JSON.stringify(autoBackupToDrive_())")
b1 = json.loads(first)
ok("자동 백업 성공 · 파일명 ikcc_edu_backup_YYYY-MM-DD.json",
   b1.get("ok") is True and re.fullmatch(r"ikcc_edu_backup_\d{4}-\d{2}-\d{2}\.json", b1.get("name", "")) is not None,
   first)
name1 = b1.get("name")
content1 = json.loads(cb.eval(f"__files['file_{name1}'].content"))
ok("백업 내용에 실적·목표·방문객 포함",
   len(content1.get("rows", [])) == 2 and "2026" in content1.get("targets", {}) and len(content1.get("visitors", [])) == 1,
   list(content1.keys()))
ok("백업 내용에 무인계측 포함", len(content1.get("peoplecount", [])) == 1 and content1.get("counts", {}).get("peoplecount") == 1, content1.get("counts"))
ok("백업 파일 MIME = application/json", cb.eval(f"__files['file_{name1}'].mime") == "application/json")
ok("백업 폴더 = 교육프로그램_자동백업", cb.eval("getBackupFolder_().getName()") == "교육프로그램_자동백업")

# 같은 날 두 번째 저장 → 새 파일 없이 내용만 갱신
cb.eval("readRows_ = function(){ return [{ id: 'r1' }]; };")
second = json.loads(cb.eval("JSON.stringify(autoBackupToDrive_())"))
file_count = cb.eval("Object.keys(__files).length")
content2 = json.loads(cb.eval(f"__files['file_{name1}'].content"))
ok("같은 날짜는 파일 1개 유지", second.get("name") == name1 and file_count == 1, f"{second.get('name')} / files {file_count}")
ok("같은 날짜 파일은 최신 내용으로 덮어씀", len(content2.get("rows", [])) == 1)

# 날짜가 바뀌면 새 파일이 생김(전날 파일을 미리 두고 확인)
cb.eval("__files['file_ikcc_edu_backup_2026-12-15.json'] = { name:'ikcc_edu_backup_2026-12-15.json', folder:'F_교육프로그램_자동백업', content:'{}', mime:'application/json', setContent:function(c){ this.content=c; } };")
third = json.loads(cb.eval("JSON.stringify(autoBackupToDrive_())"))
ok("날짜가 바뀌면 새 파일 누적 (전날 파일도 남음)",
   cb.eval("Object.keys(__files).length") == 2 and cb.eval("__files['file_ikcc_edu_backup_2026-12-15.json'].content") == "{}",
   f"{third} / files {cb.eval('Object.keys(__files).length')}")

# 백업 실패가 본 저장을 막지 않음 (Drive 오류)
cb.eval("getBackupFolder_ = function(){ throw new Error('Drive 접근 실패'); };")
failed = json.loads(cb.eval("JSON.stringify(autoBackupToDrive_())"))
ok("백업 실패는 예외 없이 ok:false 로 돌아옴", failed.get("ok") is False and "Drive 접근 실패" in failed.get("error", ""), failed)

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
