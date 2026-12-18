/**
 * 한국유교문화진흥원 교육프로그램 실적 대시보드 — Google Apps Script 웹앱 (V8)
 * ------------------------------------------------------------------
 * 구글 시트에 이 파일을 붙이고 웹앱으로 배포하면 대시보드(index.html)가
 * 실시간으로 실적을 읽고 쓰며, 스캔본을 구글 드라이브에 보관합니다.
 *
 * 배포 방법
 *   1) 구글 시트 > 확장 프로그램 > Apps Script
 *   2) 이 파일(Code.gs) 전체를 붙여넣고 저장
 *   3) 배포 > 새 배포 > 유형: 웹 앱
 *      - 다음 사용자로 실행: 나
 *      - 액세스 권한: 모든 사용자
 *   4) 배포 후 나오는 …/exec 주소를 대시보드 ⚙️ 연동 설정에 입력
 *
 * 시트 구성(자동 생성)
 *   · '실적' : ID | 날짜 | 프로그램명 | 장소 | 지역 | 대상 | 인원 | 만족도 | NPS | 숙박박수 | 스캔링크 | 비고 | 수정일시
 *   · '목표' : 연도 | 프로그램명 | 목표횟수 | 목표인원
 *   · '방문객' : ID | 날짜 | 기관방문객 | 전시1층 | 전시2층 | 전시합계 | 비고 | 수정일시
 *     (전시합계 = 전시1층 + 전시2층, 저장 시 자동 계산)
 *   · '무인계측' : 날짜 | 방문객수 | 비고 | 수집일시
 *     (피플카운트·다인스 무인계측 방문객 보완값. 내장 데이터 위에 같은 날짜를 덮어쓴다) 
 *
 * 부서 공용 비밀번호
 *   · 아래 DEPT_PASSCODE 와 대시보드 ⚙️ 연동 설정의 '부서 공용 비밀번호' 가 같아야
 *     실적·방문객을 읽고 쓸 수 있다. 빈 문자열('')로 두면 잠금이 해제된다.
 *   · 바꾸는 법: 이 값을 고쳐 저장(💾) → 배포 > 배포 관리 > 수정 > 새 버전으로 재배포.
 *     (구버전 배포 주소는 그대로 쓴다)
 */

/* 부서 공용 비밀번호 — 빈 문자열이면 잠금 없음 */
const DEPT_PASSCODE = "2027ikcc";

var SHEET_ROWS = '실적';
var SHEET_TARGETS = '목표';
var SHEET_VISITORS = '방문객';
var SHEET_PEOPLECOUNT = '무인계측';
var SCAN_FOLDER_NAME = '교육프로그램_스캔본';
var BACKUP_FOLDER_NAME = '교육프로그램_자동백업';
var BACKUP_PREFIX = 'ikcc_edu_backup_';
var HEADERS = ['ID', '날짜', '프로그램명', '장소', '지역', '대상', '인원', '만족도', 'NPS', '숙박박수', '스캔링크', '비고', '수정일시'];
var TARGET_HEADERS = ['연도', '프로그램명', '목표횟수', '목표인원'];
var VISITOR_HEADERS = ['ID', '날짜', '기관방문객', '전시1층', '전시2층', '전시합계', '비고', '수정일시'];
var PC_HEADERS = ['날짜', '방문객수', '비고', '수집일시'];
var TZ = 'Asia/Seoul';

/* ────────────────────────────────────────────────
   웹앱 진입점
   ──────────────────────────────────────────────── */
function doGet(e) {
  e = e || {};
  var params = e.parameter || {};
  try {
    if (!checkPasscode_(params.passcode)) throw new Error(PASSCODE_ERROR);
    if (String(params.ping) === '1') {
      return respond_({ ok: true, pong: true, time: nowKst_() }, params.callback);
    }
    var rows = readRows_();
    var targets = readTargets_();
    var visitors = readVisitors_();
    var peoplecount = readPeoplecount_();
    return respond_({
      ok: true,
      rows: rows,
      targets: targets,
      visitors: visitors,
      peoplecount: peoplecount,
      count: rows.length,
      visitorCount: visitors.length,
      peoplecountCount: peoplecount.length,
      updatedAt: nowKst_()
    }, params.callback);
  } catch (err) {
    return respond_({ ok: false, error: String(err && err.message ? err.message : err) }, params.callback);
  }
}

function doPost(e) {
  e = e || {};
  var lock = LockService.getScriptLock();
  try {
    if (!lock.tryLock(20000)) {
      return respond_({ ok: false, error: '다른 사용자가 저장 중입니다. 잠시 후 다시 시도해 주세요.' });
    }
    var body = parseBody_(e);
    if (!checkPasscode_(body.passcode)) throw new Error(PASSCODE_ERROR);
    var action = String(body.action || 'add').toLowerCase();
    var result;

    if (action === 'add') result = addRow_(body);
    else if (action === 'update') result = updateRow_(body);
    else if (action === 'delete') result = deleteRow_(body);
    else if (action === 'addvisitor') result = addVisitor_(body);
    else if (action === 'updatevisitor') result = updateVisitor_(body);
    else if (action === 'deletevisitor') result = deleteVisitor_(body);
    else if (action === 'syncpeoplecount') result = syncPeoplecount_(body);
    else if (action === 'savetargets') result = saveTargets_(body);
    else throw new Error('알 수 없는 action 입니다: ' + action);

    /* 저장이 끝나면 그날 날짜의 자동 백업 파일을 생성·갱신한다.
       백업 실패는 본 저장을 막지 않는다. (autoBackupToDrive_ 내부 try/catch) */
    var backup = autoBackupToDrive_();

    return respond_({ ok: true, result: result, backup: backup, updatedAt: nowKst_() });
  } catch (err) {
    return respond_({ ok: false, error: String(err && err.message ? err.message : err) });
  } finally {
    try { lock.releaseLock(); } catch (ignore) {}
  }
}

/* ────────────────────────────────────────────────
   시트 준비
   ──────────────────────────────────────────────── */
function getSs_() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  if (ss) return ss;
  var id = PropertiesService.getScriptProperties().getProperty('SPREADSHEET_ID');
  if (!id) throw new Error('스프레드시트를 찾지 못했습니다. 시트에 바인딩해 배포하거나 SPREADSHEET_ID 속성을 지정해 주세요.');
  return SpreadsheetApp.openById(id);
}

function ensureSheet_(name, headers) {
  var ss = getSs_();
  var sh = ss.getSheetByName(name);
  var created = false;
  if (!sh) { sh = ss.insertSheet(name); created = true; }
  if (sh.getLastRow() === 0) {
    sh.getRange(1, 1, 1, headers.length).setValues([headers]);
    created = true;
  } else {
    var head = sh.getRange(1, 1, 1, headers.length).getValues()[0];
    if (String(head[0]).trim() === '') {
      sh.getRange(1, 1, 1, headers.length).setValues([headers]);
      created = true;
    }
  }
  if (created) {
    sh.getRange(1, 1, 1, headers.length).setFontWeight('bold').setBackground('#eef1f7').setVerticalAlignment('middle');
    sh.setFrozenRows(1);
    if (name === SHEET_ROWS) formatRowsSheet_(sh);
    if (name === SHEET_VISITORS) formatVisitorsSheet_(sh);
    if (name === SHEET_PEOPLECOUNT) formatPeoplecountSheet_(sh);
  }
  return sh;
}

function sheetRows_() {
  return ensureSheet_(SHEET_ROWS, HEADERS);
}
function sheetTargets_() {
  return ensureSheet_(SHEET_TARGETS, TARGET_HEADERS);
}
function sheetVisitors_() {
  return ensureSheet_(SHEET_VISITORS, VISITOR_HEADERS);
}
function sheetPeoplecount_() {
  return ensureSheet_(SHEET_PEOPLECOUNT, PC_HEADERS);
}

/** 무인계측 시트의 날짜·방문객수 열 표시 형식을 정리한다. */
function formatPeoplecountSheet_(sh) {
  try {
    var last = Math.max(sh.getMaxRows(), 2);
    sh.getRange(2, 1, last - 1, 1).setNumberFormat('@');       // 날짜
    sh.getRange(2, 2, last - 1, 1).setNumberFormat('#,##0');   // 방문객수
    var widths = [100, 110, 200, 150];
    for (var i = 0; i < widths.length; i++) sh.setColumnWidth(i + 1, widths[i]);
  } catch (ignore) {}
}

/** 방문객 시트의 날짜·인원 열 표시 형식을 정리한다. */
function formatVisitorsSheet_(sh) {
  try {
    var last = Math.max(sh.getMaxRows(), 2);
    sh.getRange(2, 2, last - 1, 1).setNumberFormat('@');          // 날짜
    sh.getRange(2, 3, last - 1, 4).setNumberFormat('#,##0');      // 기관방문객·전시1층·전시2층·전시합계
    var widths = [110, 100, 110, 100, 100, 110, 250, 150];
    for (var i = 0; i < widths.length; i++) sh.setColumnWidth(i + 1, widths[i]);
  } catch (ignore) {}
}

/** 날짜·만족도·NPS 열의 표시 형식을 정리한다. */
function formatRowsSheet_(sh) {
  try {
    var last = Math.max(sh.getMaxRows(), 2);
    sh.getRange(2, 2, last - 1, 1).setNumberFormat('@');          // 날짜
    sh.getRange(2, 7, last - 1, 1).setNumberFormat('0');          // 인원
    sh.getRange(2, 8, last - 1, 1).setNumberFormat('0.00');       // 만족도
    sh.getRange(2, 9, last - 1, 1).setNumberFormat('0.00');       // NPS
    sh.getRange(2, 10, last - 1, 1).setNumberFormat('0');         // 숙박박수
    var widths = [110, 100, 230, 130, 90, 100, 70, 80, 80, 80, 260, 240, 150];
    for (var i = 0; i < widths.length; i++) sh.setColumnWidth(i + 1, widths[i]);
  } catch (ignore) {}
}

/* ────────────────────────────────────────────────
   읽기
   ──────────────────────────────────────────────── */
function readRows_() {
  var sh = sheetRows_();
  var last = sh.getLastRow();
  if (last < 2) return [];
  var values = sh.getRange(2, 1, last - 1, HEADERS.length).getValues();
  var out = [];
  for (var i = 0; i < values.length; i++) {
    var v = values[i];
    if (!v[0] && !v[2] && !v[1]) continue;                 // 빈 줄
    var date = v[1];
    if (date instanceof Date) date = formatDate_(date);
    else date = String(date || '').slice(0, 10);
    var sat = toNum_(v[7]);
    var nps = toNum_(v[8]);
    out.push({
      id: String(v[0] || ''),
      date: date,
      program: String(v[2] || ''),
      venue: String(v[3] || ''),
      region: String(v[4] || ''),
      target: String(v[5] || ''),
      count: toNum_(v[6]) || 0,
      satisfaction: sat === null ? null : Math.round(sat * 100) / 100,
      nps: nps === null ? null : Math.round(nps * 100) / 100,
      stayNights: toNum_(v[9]) || 0,
      scanUrl: String(v[10] || ''),
      note: String(v[11] || ''),
      updated: v[12] instanceof Date ? formatStamp_(v[12]) : String(v[12] || '')
    });
  }
  return out;
}

function readVisitors_() {
  var sh = sheetVisitors_();
  var last = sh.getLastRow();
  if (last < 2) return [];
  var values = sh.getRange(2, 1, last - 1, VISITOR_HEADERS.length).getValues();
  var out = [];
  for (var i = 0; i < values.length; i++) {
    var v = values[i];
    if (!v[0] && !v[1]) continue;                          // 빈 줄
    var date = v[1];
    if (date instanceof Date) date = formatDate_(date);
    else date = String(date || '').slice(0, 10);
    var visitors = toNum_(v[2]) || 0;
    var ex1 = toNum_(v[3]) || 0;
    var ex2 = toNum_(v[4]) || 0;
    out.push({
      id: String(v[0] || ''),
      date: date,
      visitors: visitors,
      exhibit1: ex1,
      exhibit2: ex2,
      exhibitTotal: ex1 + ex2,                             // 합계는 항상 1층+2층으로 다시 계산
      note: String(v[6] || ''),
      updated: v[7] instanceof Date ? formatStamp_(v[7]) : String(v[7] || '')
    });
  }
  return out;
}

function readPeoplecount_() {
  var sh = sheetPeoplecount_();
  var last = sh.getLastRow();
  if (last < 2) return [];
  var values = sh.getRange(2, 1, last - 1, PC_HEADERS.length).getValues();
  var out = [];
  for (var i = 0; i < values.length; i++) {
    var r = values[i];
    if (!r[0] && !r[1]) continue;
    var date = r[0];
    if (date instanceof Date) date = formatDate_(date);
    else date = String(date || '').slice(0, 10);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) continue;
    var n = toNum_(r[1]);
    if (n === null || n < 0) continue;
    out.push({
      date: date,
      visitors: Math.round(n),
      note: String(r[2] || ''),
      updated: r[3] instanceof Date ? formatStamp_(r[3]) : String(r[3] || '')
    });
  }
  out.sort(function (a, b) { return a.date < b.date ? -1 : a.date > b.date ? 1 : 0; });
  return out;
}

function readTargets_() {
  var sh = sheetTargets_();
  var last = sh.getLastRow();
  var out = {};
  if (last < 2) return out;
  var values = sh.getRange(2, 1, last - 1, TARGET_HEADERS.length).getValues();
  for (var i = 0; i < values.length; i++) {
    var year = String(values[i][0] || '').slice(0, 4);
    var name = String(values[i][1] || '').trim();
    if (!year || !name) continue;
    if (!out[year]) out[year] = { all: { count: 0, persons: 0 }, programs: {} };
    var c = toNum_(values[i][2]) || 0;
    var p = toNum_(values[i][3]) || 0;
    if (name === '전체') out[year].all = { count: c, persons: p };
    else out[year].programs[name] = { count: c, persons: p };
  }
  return out;
}

/* ────────────────────────────────────────────────
   쓰기
   ──────────────────────────────────────────────── */
function addRow_(body) {
  var row = body.row || {};
  var sh = sheetRows_();
  var id = String(row.id || '').trim() || newId_();
  var values = rowValues_(row, id, '');
  sh.appendRow(values);
  var rowIndex = sh.getLastRow();

  var scanUrl = '';
  if (body.scanBase64) {
    var saved = saveScan_(body.scanBase64, body.scanName, body.scanMime, row);
    scanUrl = saved.url;
    sh.getRange(rowIndex, HEADERS.indexOf('스캔링크') + 1).setValue(scanUrl);
  }
  return { id: id, rowIndex: rowIndex, scanUrl: scanUrl };
}

function updateRow_(body) {
  var row = body.row || {};
  var id = String(row.id || body.id || '').trim();
  if (!id) throw new Error('수정할 실적 ID가 없습니다.');
  var sh = sheetRows_();
  var found = findRowById_(sh, id);
  if (!found) throw new Error('해당 ID의 실적을 찾지 못했습니다: ' + id);

  var scanUrl = String(row.scanUrl || found.values[10] || '');
  if (body.scanBase64) {
    var saved = saveScan_(body.scanBase64, body.scanName, body.scanMime, row);
    scanUrl = saved.url;
  }
  var values = rowValues_(row, id, scanUrl);
  sh.getRange(found.rowIndex, 1, 1, HEADERS.length).setValues([values]);
  return { id: id, rowIndex: found.rowIndex, scanUrl: scanUrl };
}

function deleteRow_(body) {
  var id = String(body.id || (body.row && body.row.id) || '').trim();
  if (!id) throw new Error('삭제할 실적 ID가 없습니다.');
  var sh = sheetRows_();
  var found = findRowById_(sh, id);
  if (!found) throw new Error('해당 ID의 실적을 찾지 못했습니다: ' + id);
  sh.deleteRow(found.rowIndex);
  return { id: id, deleted: true };
}

/* ── 방문객(기관 전체 · 전시 1층/2층) ─────────────── */
function addVisitor_(body) {
  var v = body.visitor || body.row || {};
  var sh = sheetVisitors_();
  var id = String(v.id || '').trim() || newId_();
  var values = visitorValues_(v, id);
  sh.appendRow(values);
  return { id: id, rowIndex: sh.getLastRow(), exhibitTotal: values[5] };
}

function updateVisitor_(body) {
  var v = body.visitor || body.row || {};
  var id = String(v.id || body.id || '').trim();
  if (!id) throw new Error('수정할 방문객 ID가 없습니다.');
  var sh = sheetVisitors_();
  var found = findById_(sh, id, VISITOR_HEADERS.length);
  if (!found) throw new Error('해당 ID의 방문객 기록을 찾지 못했습니다: ' + id);
  var values = visitorValues_(v, id);
  sh.getRange(found.rowIndex, 1, 1, VISITOR_HEADERS.length).setValues([values]);
  return { id: id, rowIndex: found.rowIndex, exhibitTotal: values[5] };
}

function deleteVisitor_(body) {
  var id = String(body.id || (body.visitor && body.visitor.id) || (body.row && body.row.id) || '').trim();
  if (!id) throw new Error('삭제할 방문객 ID가 없습니다.');
  var sh = sheetVisitors_();
  var found = findById_(sh, id, VISITOR_HEADERS.length);
  if (!found) throw new Error('해당 ID의 방문객 기록을 찾지 못했습니다: ' + id);
  sh.deleteRow(found.rowIndex);
  return { id: id, deleted: true };
}

function visitorValues_(v, id) {
  var date = String(v.date || '').slice(0, 10);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) throw new Error('방문객 날짜가 올바르지 않습니다. (YYYY-MM-DD): ' + date);
  var visitors = Math.round(toNum_(v.visitors) || 0);
  var ex1 = Math.round(toNum_(v.exhibit1) || 0);
  var ex2 = Math.round(toNum_(v.exhibit2) || 0);
  if (visitors < 0 || ex1 < 0 || ex2 < 0) throw new Error('방문객 수는 0 이상의 숫자여야 합니다.');
  return [
    id,
    date,
    visitors,
    ex1,
    ex2,
    ex1 + ex2,                       // 전시합계 = 1층 + 2층
    String(v.note || ''),
    nowKst_()
  ];
}

/* ── 무인계측 방문객(피플카운트·다인스) 보완값 — 날짜 기준 upsert ── */
function syncPeoplecount_(body) {
  var rows = body.rows || body.peoplecount || [];
  if (!Array.isArray(rows) || !rows.length) throw new Error('저장할 무인계측 값이 없습니다.');
  var sh = sheetPeoplecount_();
  var last = sh.getLastRow();
  var index = {};
  if (last >= 2) {
    var values = sh.getRange(2, 1, last - 1, PC_HEADERS.length).getValues();
    for (var i = 0; i < values.length; i++) {
      var d = values[i][0];
      if (d instanceof Date) d = formatDate_(d);
      else d = String(d || '').slice(0, 10);
      if (/^\d{4}-\d{2}-\d{2}$/.test(d)) index[d] = i + 2;
    }
  }
  var added = 0, updated = 0;
  var stamp = nowKst_();
  for (var j = 0; j < rows.length; j++) {
    var r = rows[j] || {};
    var date = String(r.date || '').slice(0, 10);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) throw new Error('무인계측 날짜가 올바르지 않습니다. (YYYY-MM-DD): ' + date);
    var n = toNum_(r.visitors !== undefined ? r.visitors : r.count);
    if (n === null || n < 0) throw new Error('무인계측 방문객수는 0 이상의 숫자여야 합니다: ' + date);
    var line = [date, Math.round(n), String(r.note || '무인계측 갱신'), stamp];
    if (index[date]) {
      sh.getRange(index[date], 1, 1, PC_HEADERS.length).setValues([line]);
      updated++;
    } else {
      sh.appendRow(line);
      index[date] = sh.getLastRow();
      added++;
    }
  }
  return { added: added, updated: updated, total: Object.keys(index).length };
}

function saveTargets_(body) {
  var year = String(body.year || '').slice(0, 4);
  if (!/^\d{4}$/.test(year)) throw new Error('목표 연도가 올바르지 않습니다.');
  var targets = body.targets || {};
  var sh = sheetTargets_();

  if (sh.getLastRow() >= 2) {
    var last = sh.getLastRow();
    var values = sh.getRange(2, 1, last - 1, TARGET_HEADERS.length).getValues();
    for (var i = values.length - 1; i >= 0; i--) {
      if (String(values[i][0]).slice(0, 4) === year) sh.deleteRow(i + 2);
    }
  }

  var rows = [];
  var all = targets.all || {};
  rows.push([year, '전체', toNum_(all.count) || 0, toNum_(all.persons) || 0]);
  var programs = targets.programs || {};
  Object.keys(programs).forEach(function (name) {
    var t = programs[name] || {};
    rows.push([year, name, toNum_(t.count) || 0, toNum_(t.persons) || 0]);
  });
  if (rows.length) {
    sh.getRange(sh.getLastRow() + 1, 1, rows.length, TARGET_HEADERS.length).setValues(rows);
  }
  return { year: year, programs: rows.length - 1 };
}

function rowValues_(row, id, scanUrl) {
  var now = nowKst_();
  var sat = toNum_(row.satisfaction);
  var nps = toNum_(row.nps);
  return [
    id,
    String(row.date || '').slice(0, 10),
    String(row.program || ''),
    String(row.venue || ''),
    String(row.region || ''),
    String(row.target || ''),
    toNum_(row.count) || 0,
    sat === null ? '' : Math.round(sat * 100) / 100,
    nps === null ? '' : Math.round(nps * 100) / 100,
    toNum_(row.stayNights) || 0,
    scanUrl || String(row.scanUrl || ''),
    String(row.note || ''),
    now
  ];
}

function findRowById_(sh, id) {
  return findById_(sh, id, HEADERS.length);
}

/** 시트 1열(ID)에서 id를 찾아 행 번호와 값을 돌려준다. */
function findById_(sh, id, ncols) {
  var last = sh.getLastRow();
  if (last < 2) return null;
  var values = sh.getRange(2, 1, last - 1, ncols).getValues();
  for (var i = 0; i < values.length; i++) {
    if (String(values[i][0]).trim() === id) return { rowIndex: i + 2, values: values[i] };
  }
  return null;
}

/* ────────────────────────────────────────────────
   스캔본 저장 (Drive)
   ──────────────────────────────────────────────── */
function saveScan_(base64, name, mime, row) {
  if (!base64) return { url: '' };
  var data = String(base64);
  var comma = data.indexOf(',');
  if (comma >= 0) data = data.slice(comma + 1);

  var folder = getScanFolder_();
  var safeName = String(name || 'scan').replace(/[\\/:*?"<>|]/g, '_').slice(0, 80);
  var stamp = Utilities.formatDate(new Date(), TZ, 'yyyyMMdd_HHmmss');
  var program = String((row && row.program) || '').replace(/[\\/:*?"<>|]/g, '_').slice(0, 30);
  var fileName = [stamp, program, safeName].filter(String).join('_');

  var blob = Utilities.newBlob(Utilities.base64Decode(data), mime || 'image/jpeg', fileName);
  var file = folder.createFile(blob);

  try {
    file.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
  } catch (ignore) {
    // 도메인 정책으로 링크 공유가 막힌 경우: 소유자만 열람 가능
  }
  return { url: file.getUrl(), id: file.getId(), name: fileName };
}

/* ────────────────────────────────────────
   자동 백업 (Google Drive)
   ────────────────────────────────────────
   · 실적·목표·방문객을 저장(추가·수정·삭제)할 때마다
     드라이브 '교육프로그램_자동백업' 폴더의
     ikcc_edu_backup_YYYY-MM-DD.json (KST 날짜) 을 생성·갱신한다.
   · 같은 날 여러 번 저장하면 그날 파일을 최신 내용으로 덮어쓰고,
     날짜가 바뀌면 새 파일이 쌓인다.
   · 백업이 실패해도 저장(응답)은 그대로 진행한다. */
function autoBackupToDrive_() {
  var name = '';
  try {
    var rows = readRows_();
    var targets = readTargets_();
    var visitors = readVisitors_();
    var peoplecount = readPeoplecount_();
    var stamp = nowKst_();
    name = BACKUP_PREFIX + Utilities.formatDate(new Date(), TZ, 'yyyy-MM-dd') + '.json';
    var payload = {
      app: 'ikcc-edu-dashboard',
      kind: '자동백업',
      backedUpAt: stamp,
      timezone: TZ,
      counts: { rows: rows.length, visitors: visitors.length, peoplecount: peoplecount.length, targetYears: Object.keys(targets).length },
      rows: rows,
      targets: targets,
      visitors: visitors,
      peoplecount: peoplecount
    };
    var json = JSON.stringify(payload, null, 2);

    var folder = getBackupFolder_();
    var it = folder.getFilesByName(name);
    if (it.hasNext()) {
      it.next().setContent(json);          // 같은 날짜 파일은 덮어쓰기
    } else {
      folder.createFile(name, json, MimeType.JSON);
    }
    return { ok: true, name: name, rows: rows.length, visitors: visitors.length, peoplecount: peoplecount.length, at: stamp };
  } catch (err) {
    return { ok: false, name: name, error: String(err && err.message ? err.message : err) };
  }
}

function getBackupFolder_() {
  var props = PropertiesService.getScriptProperties();
  var savedId = props.getProperty('BACKUP_FOLDER_ID');
  if (savedId) {
    try { return DriveApp.getFolderById(savedId); } catch (ignore) {}
  }
  var it = DriveApp.getFoldersByName(BACKUP_FOLDER_NAME);
  var folder = it.hasNext() ? it.next() : DriveApp.createFolder(BACKUP_FOLDER_NAME);
  props.setProperty('BACKUP_FOLDER_ID', folder.getId());
  return folder;
}

function getScanFolder_() {
  var props = PropertiesService.getScriptProperties();
  var savedId = props.getProperty('SCAN_FOLDER_ID');
  if (savedId) {
    try { return DriveApp.getFolderById(savedId); } catch (ignore) {}
  }
  var it = DriveApp.getFoldersByName(SCAN_FOLDER_NAME);
  var folder = it.hasNext() ? it.next() : DriveApp.createFolder(SCAN_FOLDER_NAME);
  props.setProperty('SCAN_FOLDER_ID', folder.getId());
  return folder;
}

/* ────────────────────────────────────────────────
   유틸
   ──────────────────────────────────────────────── */
function respond_(obj, callback) {
  var json = JSON.stringify(obj);
  if (callback) {
    return ContentService.createTextOutput(callback + '(' + json + ');')
      .setMimeType(ContentService.MimeType.JAVASCRIPT);
  }
  return ContentService.createTextOutput(json).setMimeType(ContentService.MimeType.JSON);
}

function parseBody_(e) {
  if (e && e.postData && e.postData.contents) {
    var raw = e.postData.contents;
    try { return JSON.parse(raw); } catch (ignore) {}
    throw new Error('요청 본문을 해석하지 못했습니다. (JSON 형식이어야 합니다)');
  }
  if (e && e.parameter && e.parameter.payload) {
    return JSON.parse(e.parameter.payload);
  }
  return {};
}

function nowKst_() {
  return Utilities.formatDate(new Date(), TZ, 'yyyy-MM-dd HH:mm:ss');
}

/* ── 부서 공용 비밀번호 ──────────────────────── */
var PASSCODE_ERROR = '부서 비밀번호가 올바르지 않습니다.';
function checkPasscode_(value) {
  var required = (typeof DEPT_PASSCODE === 'undefined' || DEPT_PASSCODE === null) ? '' : String(DEPT_PASSCODE);
  if (!required) return true;                     // 빈 문자열이면 잠금 해제
  return String(value === undefined || value === null ? '' : value) === required;
}

function formatDate_(d) { return Utilities.formatDate(d, TZ, 'yyyy-MM-dd'); }
function formatStamp_(d) { return Utilities.formatDate(d, TZ, 'yyyy-MM-dd HH:mm:ss'); }
function toNum_(v) {
  if (v === null || v === undefined || v === '') return null;
  var n = Number(String(v).replace(/,/g, '').replace(/[^0-9.\-]/g, ''));
  return isFinite(n) ? n : null;
}
function newId_() {
  return 'L' + new Date().getTime().toString(36) + Math.random().toString(36).slice(2, 6);
}

/* ────────────────────────────────────────────────
   최초 1회 실행 (권한 승인 + 시트 준비)
   ──────────────────────────────────────────────── */
function setup() {
  var rows = sheetRows_();
  sheetTargets_();
  var visitors = sheetVisitors_();
  var peoplecount = sheetPeoplecount_();
  var backup = '';
  try { backup = getBackupFolder_().getName(); } catch (ignore) {}
  var url = '';
  try { url = ScriptApp.getService().getUrl() || ''; } catch (ignore) {}
  var msg = [
    '교육프로그램 실적 대시보드 준비 완료',
    '- 실적 시트: ' + rows.getName(),
    '- 목표 시트: ' + SHEET_TARGETS,
    '- 방문객 시트: ' + visitors.getName(),
    '- 무인계측 시트: ' + peoplecount.getName(),
    '- 자동 백업 폴더: ' + (backup || '(만들지 못했습니다)'),
    '- 부서 비밀번호: ' + (String(typeof DEPT_PASSCODE === 'undefined' ? '' : DEPT_PASSCODE) === '' ? '잠금 없음' : '사용 중 (DEPT_PASSCODE)'),
    '- 웹앱 주소: ' + (url || '(배포 후 생성됩니다)'),
    '- 스캔본 폴더: ' + getScanFolder_().getName()
  ].join('\n');
  Logger.log(msg);
  return msg;
}
