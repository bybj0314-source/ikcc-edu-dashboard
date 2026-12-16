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
El.prototype.addEventListener = function(){};
El.prototype.appendChild = function(c){ this.children.push(c); return c; };
El.prototype.removeChild = function(){};
El.prototype.remove = function(){};
El.prototype.setAttribute = function(k,v){ this[k] = v; };
El.prototype.getAttribute = function(k){ return this[k] === undefined ? null : this[k]; };
El.prototype.querySelector = function(){ return new El('div'); };
El.prototype.querySelectorAll = function(){ return []; };
El.prototype.closest = function(){ return null; };
El.prototype.focus = function(){};
El.prototype.click = function(){};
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
if (typeof URLSearchParams === 'undefined') {
  var URLSearchParams = function(s){ this.s = s || ''; };
  URLSearchParams.prototype.get = function(){ return null; };
}
"""

fail = False
scenarios = [
    ("예시 데이터", ""),
    ("저장된 데이터", "window.localStorage.setItem('edu-dashboard.rows.v1', JSON.stringify([{id:'s1',date:'2026-03-04',program:'테스트 프로그램',venue:'대학당',region:'계룡시',target:'성인',count:12,satisfaction:4.5,nps:20,basis:false}]));"),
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
        print(f"  ✓ {label}: init·renderAll 정상 (summary {summary}자, 연도비교 {industry}자, 탭 {tabs}자)")
        if not (summary and industry and tabs):
            print("    ! 일부 영역이 비어 있습니다.")
            fail = True
    except Exception as e:  # noqa: BLE001
        print(f"  ✗ {label}: {e}")
        fail = True

print("\n스모크 테스트 실패" if fail else "\n스모크 테스트 통과")
sys.exit(1 if fail else 0)
