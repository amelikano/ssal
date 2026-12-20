/* 쌀먹 캘린더 — 무료 이벤트(마감 달력·발표일) + 오늘의 핫딜(에디토리얼 커머스 그리드)
   - data/events.json · data/hotdeals.json · data/affiliate_links.json 을 불러와 렌더링
   - 응모 완료 체크는 기존 키(ssalmeok:done:v1) 그대로 localStorage에 저장
   - 체크한 이벤트 메타데이터는 별도 스냅샷 캐시에 보관해 마감이 지나도 '내 응모·발표일'에 유지 */
(function () {
  'use strict';

  var STORAGE_DONE = 'ssalmeok:done:v1';
  var STORAGE_SNAP = 'ssalmeok:checked-meta:v1';
  var STORAGE_SEEN = 'ssalmeok:seen-ids:v1';
  var STORAGE_VISIT = 'ssalmeok:last-visit:v1';
  var SITE_URL = 'https://todayssal.pages.dev/';
  var MINE_GRACE_DAYS = 3;
  var PREVIEW_STEP = 60;
  var WEEKDAYS = ['일', '월', '화', '수', '목', '금', '토'];
  var EN_WEEKDAYS = ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'];
  var EN_MONTHS = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'];
  var CATEGORY_LABEL = {
    survey: '설문', quiz: '퀴즈', vote: '투표', sns: 'SNS', event: '이벤트',
    apptech: '출석·앱테크', coupon: '쿠폰', trial: '체험단', contest: '공모'
  };
  var DEAL_CATS = ['won100', 'food', 'living', 'digital', 'fashion', 'overseas'];
  var CAT_LABEL = {
    all: '오늘의 핫딜', won100: '100원·무료체감', food: '식품·음료', living: '생필품·육아',
    digital: '디지털·가전', fashion: '패션·뷰티', overseas: '해외직구·알리'
  };
  var SOURCE_LABEL = { arca: '아카라이브', clien: '클리앙', dealbada: '딜바다', dogdrip: '개드립', bbasak: '빠삭' };

  var ARROW_RIGHT = '<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="M13 6l6 6-6 6"/></svg>';
  var ARROW_NE = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17L17 7"/><path d="M9 7h8v8"/></svg>';
  var CHECK_SVG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>';
  var SHARE_SVG = '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="18" cy="5" r="2.6"/><circle cx="6" cy="12" r="2.6"/><circle cx="18" cy="19" r="2.6"/><path d="M8.4 10.7l7.2-4.2M8.4 13.3l7.2 4.2"/></svg>';
  var CAL_SVG = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3.5" y="5" width="17" height="15" rx="2.5"/><path d="M8 3v4M16 3v4M3.5 10h17"/></svg>';
  var DL_SVG = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 4v11"/><path d="M7.5 10.5L12 15l4.5-4.5"/><path d="M5 19h14"/></svg>';
  // 이미지가 없는 핫딜 카드의 카테고리 플레이스홀더 아이콘
  var CAT_ICON = {
    digital: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/></svg>',
    food: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 8h13v6a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5V8z"/><path d="M17 9h2a3 3 0 0 1 0 6h-2"/><path d="M8 3v2M12 3v2"/></svg>',
    living: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 11l8-7 8 7"/><path d="M6 10v10h12V10"/><path d="M10 20v-5h4v5"/></svg>',
    fashion: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 12l-8 8-8-8V4h8l8 8z"/><circle cx="8" cy="8" r="1.4"/></svg>',
    won100: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 5L5 19"/><circle cx="7.5" cy="7.5" r="2.5"/><circle cx="16.5" cy="16.5" r="2.5"/></svg>',
    overseas: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3c3 3 4 6 4 9s-1 6-4 9c-3-3-4-6-4-9s1-6 4-9z"/></svg>'
  };

  // ── 날짜 유틸 ──────────────────────────────────────────────
  function $(id) { return document.getElementById(id); }
  var params = new URLSearchParams(location.search);
  function pad2(n) { return String(n).padStart(2, '0'); }
  // 날짜·시각은 기기 타임존과 무관하게 항상 Asia/Seoul(KST, UTC+9) 기준으로 계산한다.
  var KST_OFFSET_MS = 9 * 3600000;
  function kstParts(d) {
    var t = new Date((d ? d.getTime() : Date.now()) + KST_OFFSET_MS);
    return { y: t.getUTCFullYear(), m: t.getUTCMonth() + 1, d: t.getUTCDate(), hh: t.getUTCHours(), mm: t.getUTCMinutes() };
  }
  function kstISO(d) {
    var p = kstParts(d);
    return p.y + '-' + pad2(p.m) + '-' + pad2(p.d);
  }
  var REAL_TODAY = kstISO(new Date());
  var TODAY = /^\d{4}-\d{2}-\d{2}$/.test(params.get('today') || '') ? params.get('today') : REAL_TODAY;
  // 테스트·검증용 시각 고정(?now=HH:MM). 평소에는 KST 기준 현재 시각을 쓴다.
  var NOW_OVERRIDE = /^([01]\d|2[0-3]):[0-5]\d$/.test(params.get('now') || '') ? params.get('now') : '';
  function currentHHMM() {
    if (NOW_OVERRIDE) return NOW_OVERRIDE;
    var p = kstParts(new Date());
    return pad2(p.hh) + ':' + pad2(p.mm);
  }
  // 당일 이벤트의 마감 시각(ev.time)이 이미 지났는지. 고정 날짜(?today=)로 과거 데이터를 볼 때는 시각 비교를 건너뛴다.
  function isExpiredToday(ev) {
    if (!ev || ev.deadline !== TODAY) return false;
    if (TODAY !== REAL_TODAY && !NOW_OVERRIDE) return false;
    if (!ev.time) return false;
    return ev.time < currentHHMM();
  }

  function toUTC(iso) {
    var p = String(iso).split('-').map(Number);
    return Date.UTC(p[0], (p[1] || 1) - 1, p[2] || 1);
  }
  function addDaysISO(iso, n) {
    var d = new Date(toUTC(iso) + n * 86400000);
    return d.getUTCFullYear() + '-' + pad2(d.getUTCMonth() + 1) + '-' + pad2(d.getUTCDate());
  }
  function dayDiff(iso) {
    if (!iso) return NaN;
    return Math.round((toUTC(iso) - toUTC(TODAY)) / 86400000);
  }
  function weekdayOf(iso) { return new Date(toUTC(iso)).getUTCDay(); }
  function fmtShort(iso) {
    var p = String(iso).split('-').map(Number);
    return p[1] + '/' + p[2];
  }
  function enDate(iso) {
    var d = new Date(toUTC(iso));
    return EN_MONTHS[d.getUTCMonth()] + ' ' + d.getUTCDate() + ', ' + d.getUTCFullYear() + ' · ' + EN_WEEKDAYS[d.getUTCDay()];
  }

  // ── 문자열 · 숫자 유틸 ─────────────────────────────────────
  function esc(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, function (ch) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch];
    });
  }
  function safeUrl(url) {
    if (!url) return '';
    try {
      var u = new URL(url, location.href);
      if (u.protocol === 'http:' || u.protocol === 'https:') return u.href;
    } catch (e) { /* ignore */ }
    return '';
  }
  function linkify(text) {
    var parts = String(text || '').split(/(https?:\/\/[^\s<>"']+)/g);
    return parts.map(function (part, idx) {
      if (idx % 2 === 1) {
        return '<a href="' + esc(part) + '" target="_blank" rel="noopener noreferrer">' + esc(part) + '</a>';
      }
      return esc(part);
    }).join('');
  }
  function fmtNum(n) { return Number(n || 0).toLocaleString('ko-KR'); }
  function fmtWon(n) { return fmtNum(n) + '원'; }
  function timeAgo(hours) {
    if (hours == null || isNaN(hours)) return '';
    if (hours < 1) return '방금 전';
    if (hours < 24) return Math.floor(hours) + '시간 전';
    return Math.floor(hours / 24) + '일 전';
  }

  // ── GA4 이벤트 트래킹 ──────────────────────────────────────
  function track(name, data) {
    try {
      if (typeof window.gtag === 'function') window.gtag('event', name, data || {});
    } catch (e) { /* 통계 실패가 화면을 막지 않도록 */ }
  }

  // ── localStorage ──────────────────────────────────────────
  function loadDone() {
    try {
      var raw = localStorage.getItem(STORAGE_DONE);
      if (!raw) return new Set();
      var parsed = JSON.parse(raw);
      if (Array.isArray(parsed)) return new Set(parsed.filter(function (x) { return typeof x === 'string'; }));
      if (parsed && typeof parsed === 'object') {
        return new Set(Object.keys(parsed).filter(function (k) { return parsed[k]; }));
      }
    } catch (e) { /* 저장소를 쓸 수 없으면 빈 상태로 동작 */ }
    return new Set();
  }
  function saveDone(set) {
    try { localStorage.setItem(STORAGE_DONE, JSON.stringify(Array.from(set))); } catch (e) { /* ignore */ }
  }
  function loadSnaps() {
    try {
      var raw = localStorage.getItem(STORAGE_SNAP);
      var parsed = raw ? JSON.parse(raw) : null;
      if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) return parsed;
    } catch (e) { /* ignore */ }
    return {};
  }
  function saveSnaps(obj) {
    try { localStorage.setItem(STORAGE_SNAP, JSON.stringify(obj)); } catch (e) { /* ignore */ }
  }

  // ── 상태: 무료 이벤트 ──────────────────────────────────────
  var state = {
    loaded: false,
    error: '',
    events: [],
    byId: {},
    meta: null,
    ef: 'all',          // all | mine | new | nologin | quick | sns | big
    hideDone: false,
    date: 'all',
    query: '',
    limit: PREVIEW_STEP,
    done: loadDone(),
    snaps: loadSnaps(),
    openAnswers: new Set(),
    newIds: new Set(),
    prevSeen: null,
    tab: 'events'
  };
  (function loadVisitMeta() {
    try {
      var raw = localStorage.getItem(STORAGE_SEEN);
      var parsed = raw ? JSON.parse(raw) : null;
      if (Array.isArray(parsed)) state.prevSeen = new Set(parsed.filter(function (x) { return typeof x === 'string'; }));
    } catch (e) { state.prevSeen = null; }
  })();

  function isDone(id) { return state.done.has(id); }

  function normalizeEvent(raw) {
    if (!raw || !raw.id || !raw.title || !raw.deadline) return null;
    return {
      id: String(raw.id),
      title: String(raw.title),
      org: raw.org ? String(raw.org) : '',
      prize: raw.prize ? String(raw.prize) : '',
      deadline: String(raw.deadline),
      time: raw.time ? String(raw.time) : '',
      announce: raw.announce ? String(raw.announce) : '',
      noLogin: !!raw.noLogin,
      sns: !!raw.sns,
      quick: !!raw.quick,
      highValue: !!raw.highValue,
      answer: raw.answer ? String(raw.answer) : '',
      url: raw.url ? String(raw.url) : '',
      category: raw.category ? String(raw.category) : 'event',
      firstSeen: raw.firstSeen ? String(raw.firstSeen) : (raw.first_seen ? String(raw.first_seen) : ''),
      categoryLabel: raw.categoryLabel || CATEGORY_LABEL[raw.category] || '이벤트'
    };
  }

  function snapshotOf(ev) {
    return {
      id: ev.id, title: ev.title, org: ev.org, prize: ev.prize, deadline: ev.deadline, time: ev.time,
      announce: ev.announce, noLogin: ev.noLogin, sns: ev.sns, quick: ev.quick, highValue: ev.highValue,
      answer: ev.answer, url: ev.url, category: ev.category, firstSeen: ev.firstSeen || '',
      categoryLabel: ev.categoryLabel,
      savedAt: new Date().toISOString()
    };
  }

  // 새 이벤트(NEW): 오늘 수집된 신규분(first_seen === TODAY) 또는 재방문자의 이전 방문 이후 새로 보이는 ID.
  // 첫 방문자에게 전체 목록이 NEW로 도배되지 않도록 직전 방문 스냅숏이 있을 때만 seen 비교를 쓴다.
  function computeNewFlags() {
    var live = activeEvents();
    var hasPrev = !!(state.prevSeen && state.prevSeen.size);
    var set = new Set();
    live.forEach(function (ev) {
      if (ev.firstSeen && ev.firstSeen === TODAY) set.add(ev.id);
      else if (hasPrev && !state.prevSeen.has(ev.id)) set.add(ev.id);
    });
    state.newIds = set;
    try {
      var ids = live.map(function (ev) { return ev.id; });
      localStorage.setItem(STORAGE_SEEN, JSON.stringify(ids.slice(0, 1500)));
      localStorage.setItem(STORAGE_VISIT, new Date().toISOString());
    } catch (e) { /* 저장소를 쓸 수 없으면 다음 방문에도 first_seen 기준으로만 표시 */ }
  }
  function isNew(ev) { return state.newIds.has(ev.id); }
  function isOpenToday(ev) { return ev.deadline > TODAY || (ev.deadline === TODAY && !isExpiredToday(ev)); }

  // 마감이 지나 데이터에서 빠진 이벤트도 '발표일 + 3일'(발표일이 없으면 마감일 + 3일)까지는 보관한다.
  function mineAlive(ev) {
    var base = ev.announce || ev.deadline;
    if (!base) return false;
    return TODAY <= addDaysISO(base, MINE_GRACE_DAYS);
  }

  function pruneSnaps() {
    var changed = false;
    var ids = Object.keys(state.snaps);
    if (ids.length > 400) {
      var overflow = ids.length - 400;
      // savedAt이 오래된 것부터 정리
      ids.sort(function (a, b) { return String(state.snaps[a].savedAt || '').localeCompare(String(state.snaps[b].savedAt || '')); });
      for (var i = 0; i < overflow && i < ids.length; i++) { delete state.snaps[ids[i]]; changed = true; }
      ids = Object.keys(state.snaps);
    }
    ids.forEach(function (id) {
      var s = state.snaps[id];
      if (!s || !state.done.has(id)) { delete state.snaps[id]; changed = true; return; }
      if (!mineAlive(s)) { delete state.snaps[id]; changed = true; }
    });
    if (changed) saveSnaps(state.snaps);
  }

  function refreshSnapsFromLive() {
    var changed = false;
    state.events.forEach(function (ev) {
      if (!state.done.has(ev.id)) return;
      state.snaps[ev.id] = snapshotOf(ev);
      changed = true;
    });
    if (changed) saveSnaps(state.snaps);
  }

  function activeEvents() {
    return state.events.filter(function (ev) { return ev.deadline >= TODAY; });
  }

  function mineList() {
    var out = [];
    var seen = {};
    state.events.forEach(function (ev) {
      if (!state.done.has(ev.id) || seen[ev.id]) return;
      if (!mineAlive(ev)) return;
      seen[ev.id] = true;
      out.push(ev);
    });
    Object.keys(state.snaps).forEach(function (id) {
      if (seen[id] || !state.done.has(id)) return;
      var ev = normalizeEvent(state.snaps[id]);
      if (!ev || !mineAlive(ev)) return;
      seen[id] = true;
      out.push(ev);
    });
    out.sort(function (a, b) {
      // 발표일이 지난 응모는 '발표 확인' 섹션으로 묶어 뒤로 보낸다.
      var pa = (a.announce && dayDiff(a.announce) < 0) ? 1 : 0;
      var pb = (b.announce && dayDiff(b.announce) < 0) ? 1 : 0;
      if (pa !== pb) return pa - pb;
      var aa = a.announce || '9999-99-99';
      var bb = b.announce || '9999-99-99';
      if (aa !== bb) return aa < bb ? -1 : 1;
      if (a.deadline !== b.deadline) return a.deadline < b.deadline ? -1 : 1;
      return a.title.localeCompare(b.title, 'ko');
    });
    return out;
  }

  function compareByDeadline(a, b) {
    if (a.deadline !== b.deadline) return a.deadline < b.deadline ? -1 : 1;
    // 같은 날 안에서 오늘 마감 시각이 지난 이벤트는 뒤로 내린다.
    var ea = isExpiredToday(a) ? 1 : 0;
    var eb = isExpiredToday(b) ? 1 : 0;
    if (ea !== eb) return ea - eb;
    var ta = a.time || '23:59';
    var tb = b.time || '23:59';
    if (ta !== tb) return ta < tb ? -1 : 1;
    if (a.highValue !== b.highValue) return a.highValue ? -1 : 1;
    return a.title.localeCompare(b.title, 'ko');
  }

  // 검색: 띄어쓰기 무시 + 한글 초성(예: ㅅㅌㅂㅅ → 스타벅스)
  var CHOSUNG = ['ㄱ', 'ㄲ', 'ㄴ', 'ㄷ', 'ㄸ', 'ㄹ', 'ㅁ', 'ㅂ', 'ㅃ', 'ㅅ', 'ㅆ', 'ㅇ', 'ㅈ', 'ㅉ', 'ㅊ', 'ㅋ', 'ㅌ', 'ㅍ', 'ㅎ'];
  function compactSearch(s) { return String(s == null ? '' : s).toLowerCase().replace(/\s+/g, ''); }
  function toChosung(s) {
    var raw = String(s == null ? '' : s).toLowerCase();
    var out = '';
    for (var i = 0; i < raw.length; i++) {
      var code = raw.charCodeAt(i);
      if (code >= 0xAC00 && code <= 0xD7A3) out += CHOSUNG[Math.floor((code - 0xAC00) / 588)];
      else if (!/\s/.test(raw.charAt(i))) out += raw.charAt(i);
    }
    return out;
  }
  function searchIndex(parts) {
    var raw = parts.join(' ').toLowerCase();
    return { norm: raw.replace(/\s+/g, ''), cho: toChosung(raw) };
  }
  function searchQueryOf(q) {
    var qn = compactSearch(q);
    if (!qn) return null;
    return { norm: qn, jamoOnly: /^[ㄱ-ㅎㅏ-ㅣ]+$/.test(qn) };
  }
  function matchesSearch(idx, q) {
    if (!q) return true;
    if (idx.norm.indexOf(q.norm) !== -1) return true;
    if (q.jamoOnly && idx.cho.indexOf(q.norm) !== -1) return true;
    return false;
  }
  function eventSearchIndex(ev) {
    return searchIndex([ev.title, ev.org, ev.prize, ev.answer, ev.categoryLabel]);
  }
  function haystackOf(ev) {
    return [ev.title, ev.org, ev.prize, ev.answer, ev.categoryLabel].join(' ').toLowerCase();
  }

  function filteredEvents() {
    var q = searchQueryOf(state.query);
    if (state.ef === 'mine') {
      var mine = mineList();
      if (!q) return mine;
      return mine.filter(function (ev) { return matchesSearch(eventSearchIndex(ev), q); });
    }
    return activeEvents().filter(function (ev) {
      if (state.date !== 'all' && ev.deadline !== state.date) return false;
      if (state.ef === 'new' && !isNew(ev)) return false;
      if (state.ef === 'nologin' && !ev.noLogin) return false;
      if (state.ef === 'quick' && !ev.quick) return false;
      if (state.ef === 'sns' && !ev.sns) return false;
      if (state.ef === 'big' && !ev.highValue) return false;
      if (state.hideDone && (isDone(ev.id) || isExpiredToday(ev))) return false;
      if (q && !matchesSearch(eventSearchIndex(ev), q)) return false;
      return true;
    }).sort(compareByDeadline);
  }

  // ── 렌더링: 무료 이벤트 ────────────────────────────────────
  function renderEventSummary() {
    var active = activeEvents();
    var total = active.length;
    var doneCount = active.filter(function (e) { return isDone(e.id); }).length;
    var remain = active.filter(function (e) { return !isDone(e.id) && !isExpiredToday(e); }).length;
    var todayOpen = active.filter(function (e) { return e.deadline === TODAY && !isExpiredToday(e) && !isDone(e.id); }).length;
    var todayNew = active.filter(function (e) { return e.firstSeen === TODAY; }).length;
    var pct = total ? Math.round((doneCount / total) * 100) : 0;
    $('ev-remain').textContent = remain;
    $('ev-stat').textContent = doneCount + ' / ' + total;
    $('ev-bar-fill').style.width = pct + '%';
    var bar = $('ev-bar-fill').parentElement;
    if (bar && bar.setAttribute) bar.setAttribute('aria-valuenow', String(pct));
    $('ev-today').textContent = todayOpen;
    var elNewToday = $('ev-new-today');
    if (elNewToday) elNewToday.textContent = todayNew;
    $('tab-events-n').textContent = remain;
  }

  function dateChipHtml(date, top, bot, cnt) {
    var on = state.date === date;
    return '<button type="button" class="date-chip' + (on ? ' active' : '') + '" data-date="' + date + '" role="tab" aria-selected="' + on + '">'
      + '<span class="dc-top">' + esc(top) + '</span>'
      + '<span class="dc-bot">' + esc(bot) + '<em>' + cnt + '</em></span>'
      + '</button>';
  }

  function renderDateStrip() {
    var strip = $('ev-dates');
    if (!strip) return;
    var active = activeEvents();
    var counts = {};
    var dates = [];
    active.forEach(function (ev) {
      if (!counts[ev.deadline]) { counts[ev.deadline] = 0; dates.push(ev.deadline); }
      counts[ev.deadline] += 1;
    });
    dates.sort();
    var html = dateChipHtml('all', 'ALL', '전체', active.length);
    dates.forEach(function (d) {
      var diff = dayDiff(d);
      var top = d.slice(5).replace('-', '.');
      var bot = diff === 0 ? '오늘' : (diff === 1 ? '내일' : WEEKDAYS[weekdayOf(d)]);
      html += dateChipHtml(d, top, bot, counts[d]);
    });
    strip.innerHTML = html;
    strip.classList.toggle('hidden', state.ef === 'mine');
    var wrap = $('ev-dates-wrap');
    if (wrap) wrap.classList.toggle('hidden', state.ef === 'mine');
    updateDateStripHint();
  }

  // 날짜 가로 스트립 좌우 스크롤 가능 여부를 그라데이션 페이드 힌트에 반영한다.
  function updateDateStripHint() {
    var strip = $('ev-dates');
    var wrap = $('ev-dates-wrap');
    if (!strip || !wrap) return;
    var max = strip.scrollWidth - strip.clientWidth;
    var left = strip.scrollLeft > 2;
    var right = max > 2 && strip.scrollLeft < max - 2;
    wrap.classList.toggle('can-left', left);
    wrap.classList.toggle('can-right', right);
  }

  function showEvEmpty(title, sub, actionHtml) {
    var box = $('ev-empty');
    box.innerHTML = '<div class="empty-t">' + esc(title) + '</div>'
      + (sub ? '<div class="empty-s">' + esc(sub) + '</div>' : '')
      + (actionHtml || '');
    box.classList.remove('hidden');
  }

  // ── 공유 · 복사 · 캘린더(.ics / Google) ─────────────────────
  var toastTimer = null;
  function showToast(msg) {
    var el = $('toast');
    if (!el) return;
    el.textContent = msg;
    el.classList.add('show');
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.classList.remove('show'); }, 2200);
  }
  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).catch(function () { return legacyCopy(text); });
    }
    return Promise.resolve(legacyCopy(text));
  }
  function legacyCopy(text) {
    try {
      var ta = document.createElement('textarea');
      ta.value = text;
      ta.setAttribute('readonly', '');
      ta.style.position = 'fixed';
      ta.style.top = '-9999px';
      document.body.appendChild(ta);
      ta.select();
      var ok = document.execCommand('copy');
      document.body.removeChild(ta);
      if (!ok) throw new Error('copy failed');
      return true;
    } catch (e) {
      showToast('복사에 실패했어요. 길게 눌러 복사해 주세요.');
      return false;
    }
  }
  function doShare(payload, copyTextValue, meta) {
    var finishCopy = function () {
      copyText(copyTextValue).then(function (ok) {
        showToast(ok === false ? '복사에 실패했어요' : '복사됨');
        track('share_click', Object.assign({ method: 'copy' }, meta || {}));
      });
    };
    if (navigator.share) {
      try {
        navigator.share(payload).then(function () {
          track('share_click', Object.assign({ method: 'native' }, meta || {}));
        }).catch(function (err) {
          if (err && err.name === 'AbortError') return;
          finishCopy();
        });
        return;
      } catch (e) { /* 아래 복사로 폴백 */ }
    }
    finishCopy();
  }
  function eventShareText(ev) {
    var bits = [];
    if (ev.org) bits.push(ev.org);
    if (ev.prize) bits.push(ev.prize);
    bits.push('마감 ' + ev.deadline + (ev.time ? ' ' + ev.time : ''));
    var lines = ['[쌀먹 캘린더] ' + ev.title, bits.join(' · ')];
    var url = safeUrl(ev.url);
    if (url) lines.push('응모: ' + url);
    lines.push(SITE_URL);
    return { title: ev.title, text: lines.join('\n'), url: SITE_URL };
  }
  function shareEvent(id) {
    var ev = state.byId[id] || (state.snaps[id] ? normalizeEvent(state.snaps[id]) : null);
    if (!ev) return;
    var payload = eventShareText(ev);
    doShare(payload, payload.text, { content_type: 'event', item_id: id });
  }
  function dealShareText(d) {
    var bits = [];
    if (d.store) bits.push(d.store);
    if (d.priceText) bits.push(d.priceText + (d.discountRate ? ' (' + d.discountRate + '% 할인)' : ''));
    if (d.shipping) bits.push(d.shipping);
    var lines = ['[오늘의 핫딜] ' + d.title, bits.join(' · ')];
    // 대가성 고지 원칙: 공유에는 제휴 링크가 아닌 원문/상품 원본 링크만 담는다.
    var orig = d.originalUrl || d.url;
    if (orig) lines.push(orig);
    lines.push(SITE_URL + '#deals');
    return { title: d.title, text: lines.join('\n'), url: SITE_URL + '#deals' };
  }
  function shareDeal(id) {
    var d = dlState.byId[id];
    if (!d) return;
    var payload = dealShareText(d);
    doShare(payload, payload.text, { content_type: 'deal', item_id: id });
  }
  function compactDate(iso) { return String(iso || '').replace(/-/g, ''); }
  function calDetails(ev) {
    var bits = [];
    if (ev.org) bits.push(ev.org);
    if (ev.prize) bits.push(ev.prize);
    var lines = [bits.join(' · ')];
    var url = safeUrl(ev.url);
    if (url) lines.push('응모 페이지: ' + url);
    lines.push('쌀먹 캘린더: ' + SITE_URL);
    return lines.join('\n');
  }
  function gcalUrl(ev) {
    var start = compactDate(ev.announce);
    var end = compactDate(addDaysISO(ev.announce, 1));
    var text = '당첨 발표 — ' + ev.title;
    return 'https://calendar.google.com/calendar/render?action=TEMPLATE'
      + '&text=' + encodeURIComponent(text)
      + '&dates=' + start + '/' + end
      + '&details=' + encodeURIComponent(calDetails(ev))
      + (ev.org ? '&location=' + encodeURIComponent(ev.org) : '');
  }
  function icsEscape(s) {
    return String(s == null ? '' : s).replace(/\\/g, '\\\\').replace(/;/g, '\\;').replace(/,/g, '\\,').replace(/\r?\n/g, '\\n');
  }
  function downloadEventIcs(id) {
    var ev = state.byId[id] || (state.snaps[id] ? normalizeEvent(state.snaps[id]) : null);
    if (!ev || !ev.announce) return;
    var stamp = new Date().toISOString().replace(/[-:]/g, '').replace(/\.\d{3}Z$/, 'Z');
    var lines = [
      'BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//쌀먹 캘린더//todayssal//KO', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH',
      'BEGIN:VEVENT',
      'UID:' + ev.id + '@todayssal.pages.dev',
      'DTSTAMP:' + stamp,
      'DTSTART;VALUE=DATE:' + compactDate(ev.announce),
      'DTEND;VALUE=DATE:' + compactDate(addDaysISO(ev.announce, 1)),
      'SUMMARY:' + icsEscape('당첨 발표 — ' + ev.title),
      'DESCRIPTION:' + icsEscape(calDetails(ev)),
      'URL:' + (safeUrl(ev.url) || SITE_URL),
      'BEGIN:VALARM', 'ACTION:DISPLAY', 'DESCRIPTION:' + icsEscape('쌀먹 캘린더 당첨 발표일'), 'TRIGGER:PT9H', 'END:VALARM',
      'END:VEVENT', 'END:VCALENDAR'
    ];
    try {
      var blob = new Blob([lines.join('\r\n') + '\r\n'], { type: 'text/calendar;charset=utf-8' });
      var a = document.createElement('a');
      var objUrl = URL.createObjectURL(blob);
      a.href = objUrl;
      a.download = 'ssalmeok-announce-' + ev.id + '.ics';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(function () { URL.revokeObjectURL(objUrl); }, 1500);
      track('calendar_add', { type: 'ics', event_id: ev.id });
      showToast('캘린더 파일(.ics)을 저장했어요');
    } catch (e) {
      showToast('캘린더 파일을 만들지 못했어요');
    }
  }

  function evRowHtml(ev) {
    var done = isDone(ev.id);
    var diff = dayDiff(ev.deadline);
    var expiredToday = ev.deadline === TODAY && isExpiredToday(ev);
    var past = diff < 0 || expiredToday;
    var urgent = diff === 0 && !expiredToday;
    var deadlineLabel;
    if (diff < 0) deadlineLabel = fmtShort(ev.deadline) + ' 마감됨';
    else if (expiredToday) deadlineLabel = '오늘 마감됨';
    else if (diff === 0) deadlineLabel = '오늘 마감';
    else if (diff === 1) deadlineLabel = '내일 마감';
    else deadlineLabel = fmtShort(ev.deadline) + ' 마감';

    var annHtml = '';
    if (ev.announce) {
      var ad = dayDiff(ev.announce);
      var aShort = fmtShort(ev.announce);
      if (state.ef === 'mine') {
        var at;
        if (ad < 0) at = '발표 확인 · ' + aShort;
        else if (ad === 0) at = '발표 오늘';
        else at = '발표 ' + aShort + ' · D-' + ad;
        annHtml = '<span class="ev-tag ev-ann' + (ad === 0 ? ' today' : '') + (ad < 0 ? ' past' : '') + '">' + esc(at) + '</span>';
      } else {
        annHtml = '<span class="ev-tag ev-ann' + (ad === 0 ? ' today' : '') + '">발표 ' + esc(aShort) + '</span>';
      }
    } else if (state.ef === 'mine') {
      annHtml = '<span class="ev-tag ev-ann muted">발표일 미정</span>';
    }

    var meta = '';
    if (isNew(ev) && state.ef !== 'mine') meta += '<span class="ev-tag ev-new">NEW</span>';
    var deadlineHtml = '<span class="' + (urgent ? 'urgent' : '') + '">' + esc(deadlineLabel) + '</span>';
    if (state.ef === 'mine') meta += annHtml + '<span class="sep-dot">·</span>' + deadlineHtml;
    else meta += deadlineHtml + '<span class="sep-dot">·</span>';

    meta += '<span class="ev-tag">' + esc(ev.categoryLabel) + '</span>';
    if (ev.noLogin) meta += '<span class="ev-tag">로그인X</span>';
    if (ev.quick) meta += '<span class="ev-tag">10초 컷</span>';
    if (ev.sns) meta += '<span class="ev-tag">인스타·SNS</span>';
    if (ev.highValue) meta += '<span class="ev-tag hi">고액 경품</span>';
    if (state.ef !== 'mine') {
      if (ev.time) meta += '<span class="ev-tag">' + esc(ev.time) + ' 마감</span>';
      if (ev.announce) meta += annHtml;
    }

    var url = safeUrl(ev.url) || '#';
    var idAttr = esc(ev.id);
    var ansOpen = !!ev.answer && state.openAnswers.has(ev.id);
    var actions = '';
    if (ev.answer) {
      actions += '<button type="button" class="ev-ans-btn" data-ans="' + idAttr + '" aria-expanded="' + ansOpen + '" aria-controls="ans-' + idAttr + '">' + (ansOpen ? '정답 닫기' : '정답 보기') + '</button>';
    }
    actions += '<button type="button" class="ev-share-btn icon-btn" data-share-event="' + idAttr + '" aria-label="이벤트 공유: ' + esc(ev.title) + '" title="공유">' + SHARE_SVG + '</button>';
    var calHtml = '';
    if (state.ef === 'mine' && ev.announce && dayDiff(ev.announce) >= 0) {
      calHtml = '<div class="ev-cal">'
        + '<a class="ev-cal-btn" href="' + esc(gcalUrl(ev)) + '" target="_blank" rel="noopener noreferrer" data-cal="gcal" data-id="' + idAttr + '">' + CAL_SVG + '구글 캘린더</a>'
        + '<button type="button" class="ev-cal-btn" data-ics="' + idAttr + '">' + DL_SVG + '.ics 저장</button>'
        + '</div>';
    }
    var ansBox = '';
    if (ev.answer) {
      ansBox = '<div class="ev-ans' + (ansOpen ? ' open' : '') + '" id="ans-' + idAttr + '">' + linkify(ev.answer) + '</div>';
    }
    return '<div class="ev-row' + (done ? ' done' : '') + (past ? ' past' : '') + (expiredToday ? ' expired-today' : '') + '" data-row="' + idAttr + '">'
      + '<button type="button" class="ev-check" data-check="' + idAttr + '" role="checkbox" aria-checked="' + done + '" aria-label="응모 완료 체크: ' + esc(ev.title) + '">' + CHECK_SVG + '</button>'
      + '<div class="ev-main">'
      + '<div class="ev-meta">' + meta + '</div>'
      + '<a class="ev-title" href="' + url + '" target="_blank" rel="noopener noreferrer" data-out="event" data-id="' + idAttr + '">' + esc(ev.title) + '</a>'
      + '<div class="ev-prize">' + (ev.org ? '<span class="ev-org">' + esc(ev.org) + '</span> · ' : '') + esc(ev.prize) + '</div>'
      + calHtml
      + '<div class="ev-actions">' + actions + '</div>'
      + ansBox
      + '</div>'
      + '<a class="ev-go" href="' + url + '" target="_blank" rel="noopener noreferrer" data-out="event" data-id="' + idAttr + '" aria-label="응모하기: ' + esc(ev.title) + '">' + ARROW_NE + '</a>'
      + '</div>';
  }

  function renderEventList() {
    var grid = $('ev-grid');
    var emptyBox = $('ev-empty');
    if (!state.loaded) {
      grid.innerHTML = '';
      showEvEmpty('이벤트를 불러오는 중…', '', '');
      return;
    }
    if (state.error) {
      grid.innerHTML = '';
      showEvEmpty('이벤트를 불러오지 못했어요.', state.error, '<button type="button" class="mini-btn primary" data-ev-retry>다시 시도</button>');
      return;
    }
    var list = filteredEvents();
    grid.classList.toggle('mine-view', state.ef === 'mine');
    if (!list.length) {
      grid.innerHTML = '';
      if (state.ef === 'mine') {
        if (mineList().length > 0) {
          showEvEmpty('검색 결과가 없습니다', '다른 검색어로 찾아보세요.', '<button type="button" class="mini-btn primary" data-ev-reset>필터 초기화</button>');
        } else {
          showEvEmpty('아직 응모 체크한 이벤트가 없습니다', '이벤트 왼쪽 동그라미를 눌러 완료 체크하면 발표일 순으로 여기에 모아 보여 드려요.', '');
        }
      } else if (state.ef === 'new') {
        showEvEmpty('새로 올라온 이벤트가 없습니다', '새 이벤트가 추가되면 여기에 먼저 표시됩니다.', '<button type="button" class="mini-btn primary" data-ev-reset>전체 보기</button>');
      } else {
        showEvEmpty('조건에 맞는 이벤트가 없습니다', '다른 날짜나 필터로 찾아보세요.', '<button type="button" class="mini-btn primary" data-ev-reset>필터 초기화</button>');
      }
      return;
    }
    emptyBox.classList.add('hidden');
    var shown = list.slice(0, state.limit);
    var html = '';
    var sepInserted = false;
    shown.forEach(function (ev) {
      if (state.ef === 'mine' && !sepInserted && ev.announce && dayDiff(ev.announce) < 0) {
        html += '<div class="ev-section-sep"><span class="ess-title">발표 확인</span><span class="ess-sub">발표일이 지난 응모입니다 · 체크를 해제하면 정리됩니다</span></div>';
        sepInserted = true;
      }
      html += evRowHtml(ev);
    });
    if (list.length > shown.length) {
      html += '<button type="button" class="more-btn" data-more-events>남은 ' + (list.length - shown.length) + '건 더 보기</button>';
    }
    grid.innerHTML = html;
  }

  function syncFilterUI() {
    var isMine = state.ef === 'mine';
    Array.prototype.forEach.call(document.querySelectorAll('#ev-filters .seg-btn'), function (btn) {
      var f = btn.getAttribute('data-ef');
      if (f === 'hideDone') {
        // '내 응모·발표일' 뷰에서는 완료(응모한) 이벤트만 보여 주므로 완료 숨기기를 비활성화한다.
        btn.disabled = isMine;
        btn.setAttribute('aria-disabled', String(isMine));
        btn.classList.toggle('is-disabled', isMine);
        btn.classList.toggle('active', state.hideDone && !isMine);
        btn.setAttribute('aria-pressed', String(state.hideDone && !isMine));
        return;
      }
      var on = f === state.ef;
      btn.classList.toggle('active', on);
      btn.setAttribute('aria-pressed', String(on));
    });
  }

  function resetEventFilters() {
    state.ef = 'all';
    state.hideDone = false;
    state.date = 'all';
    state.query = '';
    state.limit = PREVIEW_STEP;
    var search = $('ev-search');
    if (search) search.value = '';
    syncFilterUI();
    renderDateStrip();
    renderEventList();
  }

  function toggleDone(id) {
    var ev = state.byId[id] || (state.snaps[id] ? normalizeEvent(state.snaps[id]) : null);
    var checked;
    if (state.done.has(id)) {
      state.done.delete(id);
      delete state.snaps[id];
      checked = false;
    } else {
      state.done.add(id);
      if (ev) state.snaps[id] = snapshotOf(ev);
      checked = true;
    }
    saveDone(state.done);
    saveSnaps(state.snaps);
    track('event_check', {
      event_id: id,
      event_title: ev ? ev.title : '',
      event_category: ev ? ev.categoryLabel : '',
      checked: checked,
      announce: ev && ev.announce ? ev.announce : ''
    });
    renderEventSummary();
    renderEventList();
  }

  // ── 상태 · 렌더링: 오늘의 핫딜 ────────────────────────────
  var dlState = {
    loaded: false,
    loading: false,
    error: '',
    deals: [],
    byId: {},
    meta: null,
    affiliate: {},
    affIndex: {},
    activeCat: 'all',
    query: '',
    sort: 'score',      // score | discount | price | recent
    freeOnly: false,
    limit: PREVIEW_STEP
  };

  // 쿠팡 상품 URL은 쿼리 파라미터만 달라도 같은 상품이므로 vp/products/<id> 기준 보조 인덱스를 만든다.
  function coupangProductKey(u) {
    var m = String(u || '').match(/coupang\.com\/vp\/products\/(\d+)/i);
    return m ? ('coupang:' + m[1]) : '';
  }

  // 스크래퍼가 cat을 못 넣은 예전 데이터용 간단 폴백 분류
  var JS_OVERSEAS = /(알리익스프레스|알리|테무|아마존|큐텐|쉬인|타오바오|1688|iherb|aliexpress|temu|amazon|qoo10|shein)/i;
  var JS_KW = {
    food: ['커피', '음료', '콜라', '생수', '우유', '라면', '과자', '치킨', '피자', '버거', '빵', '초콜릿', '아이스크림', '밀키트', '삼겹살', '한돈', '한우', '계란', '대란', '김치', '햇반', '참치', '식품', '간식', '맥주', '소주', '만두', '떡볶이', '닭가슴살', '영양제', '홍삼'],
    digital: ['모니터', '노트북', '컴퓨터', '키보드', '마우스', '스피커', '이어폰', '헤드폰', '애플', '아이폰', '아이패드', '에어팟', '맥북', '워치', '갤럭시', '삼성', '충전기', '케이블', '배터리', 'ssd', 'usb', '공유기', 'tv', '냉장고', '세탁기', '에어컨', '청소기', '전자제품', '가전', '그래픽카드', 'rtx', '라이젠', '닌텐도', '스팀', '게임', '태블릿'],
    living: ['휴지', '화장지', '물티슈', '세제', '샴푸', '치약', '수건', '기저귀', '분유', '유모차', '장난감', '레고', '텀블러', '주방', '냄비', '프라이팬', '수납', '정리함', '마스크', '반려동물', '사료', '캠핑', '텐트', '생활용품'],
    fashion: ['의류', '자켓', '재킷', '후드', '티셔츠', '맨투맨', '셔츠', '니트', '패딩', '다운', '바지', '청바지', '원피스', '신발', '운동화', '스니커즈', '가방', '백팩', '지갑', '시계', '모자', '양말', '무신사', '화장품', '뷰티', '토너', '세럼', '앰플', '크림', '립스틱', '쿠션', '선크림', '향수', '올리브영']
  };
  var JS_SWITCH_RE = /(?:솜사탕|사탕|초코|초콜릿|딸기|바나나|우유|레몬|체리|복숭아|블루베리|포도|망고|사과|메론|수박|아이스크림|밀크|카라멜|바닐라|요거트|커스터드|치즈|허니|꿀|민트|복분자|라즈베리|코코넛|아몬드|피치|자몽|오렌지|청포도|샤인머스캣)\s*축(?![가-힣])/gi;
  var JS_DIGITAL_STRONG = /(키보드|키캡|마우스|모니터|노트북|컴퓨터|본체|그래픽카드|메인보드|\bcpu\b|\bram\b|\bssd\b|\bhdd\b|공유기|라우터|스피커|사운드바|이어폰|헤드폰|헤드셋|충전기|보조배터리|태블릿|스마트폰|핸드폰|스마트워치|스마트\s*워치|웹캠|마이크|프린터|스캐너|프로젝터|빔프로젝터|\btv\b|텔레비전|냉장고|세탁기|건조기|에어컨|청소기|공기청정기|전자레인지|전자렌지|밥솥|커피머신|에어프라이어|인덕션|제습기|가습기|선풍기|플레이스테이션|플스|닌텐도|스팀\s*덱)/i;
  function classifyDealJS(d) {
    var text = (d.store || '') + ' ' + (d.title || '');
    var low = text.toLowerCase();
    if (d.feed === 'deal_oversea' || JS_OVERSEAS.test(d.store || '') || JS_OVERSEAS.test(d.title || '')) return 'overseas';
    if (d.price != null && d.price <= 2000) return 'won100';
    var kwLow = low.replace(JS_SWITCH_RE, ' ');
    var best = '', bestScore = 0;
    Object.keys(JS_KW).forEach(function (cat) {
      var s = 0;
      JS_KW[cat].forEach(function (w) { if (kwLow.indexOf(w.toLowerCase()) !== -1) s += 1; });
      if (cat === 'digital' && JS_DIGITAL_STRONG.test(d.title || '')) s += 1;
      if (s > bestScore) { best = cat; bestScore = s; }
    });
    return best || 'living';
  }

  function normalizeDeal(raw) {
    if (!raw || !raw.id || !raw.title) return null;
    var cat = DEAL_CATS.indexOf(raw.cat) !== -1 ? raw.cat : classifyDealJS(raw);
    var originalUrl = safeUrl(raw.original_url || '');
    var sourceUrl = safeUrl(raw.url || '');
    var affUrl = '';
    if (raw.original_url && dlState.affiliate[raw.original_url]) affUrl = safeUrl(dlState.affiliate[raw.original_url]);
    if (!affUrl && raw.url && dlState.affiliate[raw.url]) affUrl = safeUrl(dlState.affiliate[raw.url]);
    if (!affUrl && raw.original_url) {
      var pk = coupangProductKey(raw.original_url);
      if (pk && dlState.affIndex[pk]) affUrl = safeUrl(dlState.affIndex[pk]);
    }
    var link = affUrl || originalUrl || sourceUrl || '#';
    var price = (typeof raw.price === 'number' && isFinite(raw.price)) ? raw.price : null;
    var priceText = raw.price_text ? String(raw.price_text) : (price != null ? fmtWon(price) : '');
    if (priceText === '0원' || priceText === '') priceText = price != null ? fmtWon(price) : '가격 확인';
    var ageH = raw.age_hours != null ? Number(raw.age_hours) : null;
    if (raw.posted_at) {
      var t = Date.parse(raw.posted_at);
      if (!isNaN(t)) ageH = Math.max(0, (Date.now() - t) / 3600000);
    }
    var imgPath = raw.image ? ('./' + String(raw.image).replace(/^\.?\//, '')) : '';
    var dr = Number(raw.discount_rate);
    var discountRate = (isFinite(dr) && dr >= 3 && dr <= 90) ? Math.round(dr) : null;
    var op = Number(raw.original_price);
    var originalPrice = (isFinite(op) && op > 0 && price != null && op > price && op <= price * 20) ? Math.round(op) : null;
    if (originalPrice) {
      var calcRate = Math.round((1 - price / originalPrice) * 100);
      if (calcRate >= 3 && calcRate <= 90) discountRate = calcRate;
      else originalPrice = null;
    }
    return {
      id: String(raw.id),
      title: String(raw.title),
      store: raw.store ? String(raw.store) : '기타',
      cat: cat,
      price: price,
      priceText: priceText,
      originalPrice: originalPrice,
      originalPriceText: originalPrice ? fmtWon(originalPrice) : '',
      shipping: raw.shipping ? String(raw.shipping) : '',
      freeShip: /무료|무배/.test(String(raw.shipping || '')),
      image: imgPath,
      source: raw.source ? String(raw.source) : '',
      sourceLabel: raw.source_label || SOURCE_LABEL[raw.source] || '핫딜',
      url: sourceUrl,
      originalUrl: originalUrl,
      affiliateUrl: affUrl,
      link: link,
      isAffiliate: !!affUrl,
      postedAt: raw.posted_at || '',
      ageH: ageH,
      discountRate: discountRate,
      score: Number(raw.score) || 0,
      upvotes: Number(raw.upvotes) || 0,
      comments: Number(raw.comments) || 0,
      views: Number(raw.views) || 0,
      fire: !!raw.fire
    };
  }

  function dealStatText(d) {
    var parts = [];
    if (d.upvotes) parts.push('추천 ' + d.upvotes);
    if (d.comments) parts.push('댓글 ' + d.comments);
    if (!parts.length && d.views) parts.push('조회 ' + fmtNum(d.views));
    return parts.length ? parts.join(' · ') : (d.sourceLabel + ' 인기 딜');
  }
  function dealNoteText(d) {
    var s = dealStatText(d);
    return s.indexOf(d.sourceLabel) === 0 ? s : (s + ' · ' + d.sourceLabel);
  }
  function dealBadge(d) {
    if (d.cat === 'won100') {
      if (d.price != null && d.price <= 100) return { text: '100원딜', hot: true };
      if (d.price != null && d.price <= 1000) return { text: '1천원 이하', hot: true };
      return { text: '가성비딜', hot: true };
    }
    if (d.fire) return { text: '초핫딜', hot: true };
    if (d.ageH != null && d.ageH <= 6) return { text: 'NEW', hot: false };
    if (d.upvotes >= 25) return { text: '인기', hot: false };
    return { text: d.sourceLabel, hot: false };
  }
  function dealRel(d) { return d.isAffiliate ? 'sponsored noopener noreferrer' : 'noopener noreferrer'; }

  // 배송 뱃지: 무료배송일 때만 가격 줄에 '무배'를 붙인다(유료배송 문구는 메타 줄에 그대로 둠).
  function shipBadgeText(d) {
    var s = String(d.shipping || '');
    return (s.indexOf('무료') !== -1 || s.indexOf('무배') !== -1) ? '무배' : '';
  }
  // 쇼핑몰 스타일 가격 블록: 작은 회색 취소선 정가(위) → 빨간 할인율 + 굵은 할인가 + 무배 뱃지(아래)
  function priceInnerHTML(d, nowClass) {
    var html = '';
    if (d.originalPrice && d.originalPriceText) {
      html += '<span class="price-old">' + esc(d.originalPriceText) + '</span>';
    }
    html += '<span class="price-main">';
    if (d.discountRate) html += '<span class="price-rate">' + d.discountRate + '%</span>';
    html += '<span class="' + nowClass + '">' + esc(d.priceText) + '</span>';
    var ship = shipBadgeText(d);
    if (ship) html += '<span class="price-ship">' + esc(ship) + '</span>';
    html += '</span>';
    return html;
  }
  function mediaFallbackHtml(d) {
    var icon = CAT_ICON[d.cat] || CAT_ICON.living;
    var label = d.store || CAT_LABEL[d.cat] || '핫딜';
    return '<span class="media-fallback" aria-hidden="true"><span class="mf-icon">' + icon + '</span><span class="mf-label">' + esc(label) + '</span></span>';
  }
  function dealShareBtnHtml(d) {
    return '<button type="button" class="share-btn deal-share" data-share-deal="' + esc(d.id) + '" aria-label="핫딜 공유: ' + esc(d.title) + '">' + SHARE_SVG + '</button>';
  }
  function featureHTML(d) {
    var badge = dealBadge(d);
    var img = d.image ? '<img src="' + esc(d.image) + '" alt="' + esc(d.title) + '" width="640" height="640" decoding="async" onerror="this.parentNode.classList.add(\'img-missing\');this.remove();">' : '';
    return '<div class="feature-shell">'
      + '<a class="feature-card" href="' + esc(d.link) + '" target="_blank" rel="' + dealRel(d) + '" data-out="deal" data-id="' + esc(d.id) + '">'
      + '<div class="f-copy">'
      + '<div class="f-kick">오늘의 베스트 딜</div>'
      + '<h2 class="f-title">' + esc(d.title) + '</h2>'
      + '<p class="f-note">' + esc(dealNoteText(d)) + '</p>'
      + '<div class="f-price">' + priceInnerHTML(d, 'f-now') + '</div>'
      + '<div class="f-meta"><span class="store">' + esc(d.store) + '</span>'
      + (d.shipping && !shipBadgeText(d) ? '<span>·</span><span>' + esc(d.shipping) + '</span>' : '')
      + (d.ageH != null ? '<span>·</span><span>' + esc(timeAgo(d.ageH)) + '</span>' : '')
      + '</div>'
      + '<span class="f-cta">특가 확인하기 ' + ARROW_RIGHT + '</span>'
      + '</div>'
      + '<div class="feature-media' + (d.image ? '' : ' img-missing') + '">' + img
      + '<span class="badge' + (badge.hot ? ' hot' : '') + '">' + esc(badge.text) + '</span>'
      + mediaFallbackHtml(d)
      + '</div>'
      + '</a>'
      + dealShareBtnHtml(d)
      + '</div>';
  }

  function cardHTML(d) {
    var badge = dealBadge(d);
    var img = d.image ? '<img src="' + esc(d.image) + '" alt="' + esc(d.title) + '" width="300" height="300" loading="lazy" decoding="async" onerror="this.parentNode.classList.add(\'img-missing\');this.remove();">' : '';
    return '<div class="card-shell">'
      + '<a class="card" href="' + esc(d.link) + '" target="_blank" rel="' + dealRel(d) + '" data-out="deal" data-id="' + esc(d.id) + '">'
      + '<div class="card-media' + (d.image ? '' : ' img-missing') + '">' + img
      + '<span class="badge' + (badge.hot ? ' hot' : '') + '">' + esc(badge.text) + '</span>'
      + mediaFallbackHtml(d)
      + '</div>'
      + '<div class="card-body">'
      + '<div class="card-meta"><span class="store">' + esc(d.store) + '</span>'
      + (d.shipping && !shipBadgeText(d) ? '<span class="sep"></span><span>' + esc(d.shipping) + '</span>' : '')
      + '</div>'
      + '<h3 class="card-title">' + esc(d.title) + '</h3>'
      + '<div class="card-note">' + esc(dealStatText(d)) + '</div>'
      + '<div class="card-price">' + priceInnerHTML(d, 'now') + '</div>'
      + '<div class="card-sub"><span class="src">' + esc(d.sourceLabel) + '</span><span class="time">' + esc(timeAgo(d.ageH)) + '</span></div>'
      + '</div>'
      + '</a>'
      + dealShareBtnHtml(d)
      + '</div>';
  }

  function showDlEmpty(title, sub, actionHtml) {
    var box = $('dl-empty');
    box.innerHTML = '<div class="empty-t">' + esc(title) + '</div>'
      + (sub ? '<div class="empty-s">' + esc(sub) + '</div>' : '')
      + (actionHtml || '');
    box.classList.remove('hidden');
  }

  function renderDeals() {
    var grid = $('dl-grid');
    var feature = $('dl-feature');
    if (!dlState.loaded) {
      grid.innerHTML = '';
      feature.classList.add('hidden');
      feature.innerHTML = '';
      showDlEmpty('핫딜을 불러오는 중…', '', '');
      return;
    }
    if (dlState.error) {
      grid.innerHTML = '';
      feature.classList.add('hidden');
      feature.innerHTML = '';
      showDlEmpty('핫딜을 불러오지 못했어요.', dlState.error, '<button type="button" class="mini-btn primary" data-dl-retry>다시 시도</button>');
      $('dl-count').textContent = '0';
      return;
    }
    var q = searchQueryOf(dlState.query);
    var filtered = dlState.deals.filter(function (d) {
      if (dlState.activeCat !== 'all' && d.cat !== dlState.activeCat) return false;
      if (dlState.freeOnly && !d.freeShip) return false;
      if (q) {
        var idx = searchIndex([d.title, d.store, d.sourceLabel, CAT_LABEL[d.cat] || '', d.priceText]);
        if (!matchesSearch(idx, q)) return false;
      }
      return true;
    });
    filtered = sortDeals(filtered);
    var showFeature = dlState.activeCat === 'all' && !q && !dlState.freeOnly && dlState.sort === 'score' && filtered.length > 0;
    feature.classList.toggle('hidden', !showFeature);
    var gridList = filtered;
    if (showFeature) {
      feature.innerHTML = featureHTML(filtered[0]);
      gridList = filtered.slice(1);
    } else {
      feature.innerHTML = '';
    }
    $('dl-count').textContent = filtered.length;
    $('dl-heading').textContent = CAT_LABEL[dlState.activeCat] || '오늘의 핫딜';
    var shown = gridList.slice(0, dlState.limit);
    var gridHtml = shown.map(cardHTML).join('');
    if (gridList.length > shown.length) {
      gridHtml += '<button type="button" class="more-btn" data-more-deals>남은 ' + (gridList.length - shown.length) + '건 더 보기</button>';
    }
    grid.innerHTML = gridHtml;
    if (!filtered.length) {
      var hasDealFilter = !!(q || dlState.activeCat !== 'all' || dlState.freeOnly || dlState.sort !== 'score');
      var resetHtml = hasDealFilter ? '<button type="button" class="mini-btn primary" data-dl-reset>필터 초기화</button>' : '';
      if (q) showDlEmpty('검색 결과가 없습니다', '다른 상품명이나 카테고리로 찾아보세요.', resetHtml);
      else if (dlState.freeOnly) showDlEmpty('무료배송 핫딜이 없습니다', '무료배송 필터를 끄고 다시 확인해 주세요.', resetHtml);
      else showDlEmpty((CAT_LABEL[dlState.activeCat] || '이 카테고리') + '에 아직 등록된 딜이 없습니다', '잠시 후 다시 확인해 주세요.', resetHtml);
    } else {
      $('dl-empty').classList.add('hidden');
    }
  }

  function resetDealsFilters() {
    dlState.activeCat = 'all';
    dlState.query = '';
    dlState.sort = 'score';
    dlState.freeOnly = false;
    dlState.limit = PREVIEW_STEP;
    var s = $('dl-search');
    if (s) s.value = '';
    var sel = $('dl-sort');
    if (sel) sel.value = 'score';
    var fb = $('dl-free');
    if (fb) { fb.classList.remove('active'); fb.setAttribute('aria-pressed', 'false'); }
    Array.prototype.forEach.call(document.querySelectorAll('#dl-cats .cat'), function (c) {
      var on = c.getAttribute('data-cat') === 'all';
      c.classList.toggle('active', on);
      c.setAttribute('aria-selected', String(on));
    });
    renderDeals();
  }

  // 핫딜 정렬: 기본(추천순=데이터 순서) · 할인율 높은순 · 가격 낮은순 · 최신순
  function sortDeals(list) {
    var arr = list.slice();
    var mode = dlState.sort;
    if (mode === 'score') return arr;
    function num(v) { return (v == null || isNaN(v)) ? null : Number(v); }
    arr.sort(function (a, b) {
      var c = 0;
      if (mode === 'discount') {
        var da = num(a.discountRate), db = num(b.discountRate);
        if (da !== db) { if (da === null) return 1; if (db === null) return -1; c = db - da; }
      } else if (mode === 'price') {
        var pa = num(a.price), pb = num(b.price);
        if (pa !== pb) { if (pa === null) return 1; if (pb === null) return -1; c = pa - pb; }
      } else if (mode === 'recent') {
        var ta = Date.parse(a.postedAt) || 0, tb = Date.parse(b.postedAt) || 0;
        if (ta !== tb) c = tb - ta;
      }
      if (c !== 0) return c;
      var sa = Number(a.score) || 0, sb = Number(b.score) || 0;
      if (sa !== sb) return sb - sa;
      return String(a.id).localeCompare(String(b.id));
    });
    return arr;
  }

  // ── Masthead · footer 메타 ────────────────────────────────
  function renderMast() {
    var md = $('mast-date');
    if (md) md.textContent = enDate(TODAY);
    var stamps = [];
    if (state.meta && state.meta.generated_at) stamps.push(String(state.meta.generated_at));
    if (dlState.meta && dlState.meta.generated_at) stamps.push(String(dlState.meta.generated_at));
    var best = null, bestT = -Infinity;
    stamps.forEach(function (s) {
      var t = Date.parse(s);
      if (!isNaN(t) && t > bestT) { bestT = t; best = s; }
    });
    var m = best ? best.match(/T(\d{2}:\d{2})/) : null;
    var dstr = best ? best.slice(0, 10) : '';
    var upd = $('mast-updated');
    if (upd) {
      if (m) {
        var when = (dstr && dstr !== TODAY) ? (fmtShort(dstr) + ' ' + m[1] + ' 갱신') : (m[1] + ' 갱신');
        upd.textContent = when;
        upd.title = '최근 데이터 갱신 시각 · 매일 12:00 자동 갱신 · 수시 업데이트';
      } else {
        upd.textContent = '매일 12:00 자동 갱신 · 수시 업데이트';
      }
    }
  }

  function renderFoot() {
    var el = $('foot-stamp');
    if (!el) return;
    var parts = [];
    if (state.loaded && !state.error) parts.push('무료 이벤트 ' + activeEvents().length + '건');
    if (dlState.loaded && !dlState.error) parts.push('오늘의 핫딜 ' + dlState.deals.length + '건');
    parts.push('매일 12:00 자동 갱신 · 수시 업데이트');
    el.textContent = parts.join(' · ');
  }

  // ── 탭 · 해시 라우팅 ──────────────────────────────────────
  function tabFromHash() {
    return location.hash.replace(/^#/, '') === 'deals' ? 'deals' : 'events';
  }

  function setTab(which, opts) {
    opts = opts || {};
    var prev = state.tab;
    var isDeals = which === 'deals';
    state.tab = which;
    $('tab-events').classList.toggle('active', !isDeals);
    $('tab-deals').classList.toggle('active', isDeals);
    $('tab-events').setAttribute('aria-selected', String(!isDeals));
    $('tab-deals').setAttribute('aria-selected', String(isDeals));
    $('view-events').classList.toggle('hidden', isDeals);
    $('view-deals').classList.toggle('hidden', !isDeals);
    if (opts.updateHash) {
      try {
        if (isDeals) history.replaceState(null, '', location.pathname + location.search + '#deals');
        else history.replaceState(null, '', location.pathname + location.search);
      } catch (e) {
        location.hash = isDeals ? 'deals' : '';
      }
    }
    if (opts.track && prev !== which) track('tab_switch', { tab: which, previous_tab: prev });
    if (isDeals) {
      if (!dlState.loading && !dlState.loaded) loadDeals();
      renderDeals();
    } else { renderEventSummary(); renderEventList(); }
  }

  // ── 데이터 로드 ───────────────────────────────────────────
  function loadEvents() {
    state.error = '';
    state.loaded = false;
    renderEventList();
    fetch('./data/events.json', { cache: 'no-cache' })
      .then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
      })
      .then(function (data) {
        var list = Array.isArray(data) ? data : (data && data.events);
        if (!Array.isArray(list)) throw new Error('events.json 형식이 올바르지 않습니다');
        state.meta = Array.isArray(data) ? null : data;
        state.events = list.map(normalizeEvent).filter(Boolean);
        state.byId = {};
        state.events.forEach(function (ev) { state.byId[ev.id] = ev; });
        pruneSnaps();
        refreshSnapsFromLive();
        state.loaded = true;
        computeNewFlags();
        renderEventSummary();
        renderDateStrip();
        renderEventList();
        renderMast();
        renderFoot();
      })
      .catch(function (err) {
        state.loaded = true;
        state.error = (err && err.message) ? err.message : String(err);
        state.events = [];
        state.byId = {};
        renderEventSummary();
        renderDateStrip();
        renderEventList();
        renderMast();
        renderFoot();
      });
  }

  function loadDeals() {
    if (dlState.loading) return;
    dlState.loading = true;
    dlState.error = '';
    dlState.loaded = false;
    renderDeals();
    fetch('./data/affiliate_links.json', { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : {}; })
      .catch(function () { return {}; })
      .then(function (map) {
        dlState.affiliate = (map && typeof map === 'object' && !Array.isArray(map)) ? map : {};
        dlState.affIndex = {};
        Object.keys(dlState.affiliate).forEach(function (k) {
          var pk = coupangProductKey(k);
          if (pk && !dlState.affIndex[pk]) dlState.affIndex[pk] = dlState.affiliate[k];
        });
        return fetch('./data/hotdeals.json', { cache: 'no-cache' });
      })
      .then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
      })
      .then(function (data) {
        var list = Array.isArray(data) ? data : (data && data.deals);
        if (!Array.isArray(list)) throw new Error('hotdeals.json 형식이 올바르지 않습니다');
        dlState.meta = Array.isArray(data) ? null : data;
        dlState.deals = list.map(normalizeDeal).filter(Boolean);
        dlState.byId = {};
        dlState.deals.forEach(function (d) { dlState.byId[d.id] = d; });
        dlState.loading = false;
        dlState.loaded = true;
        $('tab-deals-n').textContent = dlState.deals.length;
        renderDeals();
        renderMast();
        renderFoot();
      })
      .catch(function (err) {
        dlState.loading = false;
        dlState.loaded = true;
        dlState.error = (err && err.message) ? err.message : String(err);
        dlState.deals = [];
        dlState.byId = {};
        renderDeals();
        renderMast();
        renderFoot();
      });
  }

  // ── 이벤트 바인딩 ─────────────────────────────────────────
  function bindTabs() {
    $('tab-events').addEventListener('click', function () { setTab('events', { updateHash: true, track: true }); });
    $('tab-deals').addEventListener('click', function () { setTab('deals', { updateHash: true, track: true }); });
    window.addEventListener('hashchange', function () { setTab(tabFromHash(), {}); });
  }

  var eventsSearchTimer = null;
  var dealsSearchTimer = null;
  function bindEventsView() {
    $('ev-filters').addEventListener('click', function (e) {
      var btn = e.target.closest('[data-ef]');
      if (!btn) return;
      var f = btn.getAttribute('data-ef');
      if (f === 'hideDone') {
        if (state.ef === 'mine') return; // 내 응모·발표일 뷰에서는 비활성화
        state.hideDone = !state.hideDone;
        syncFilterUI();
        state.limit = PREVIEW_STEP;
        renderEventList();
        track('filter_click', { filter: 'hideDone', active: state.hideDone });
        return;
      }
      state.ef = f;
      if (f === 'mine') state.date = 'all';
      syncFilterUI();
      state.limit = PREVIEW_STEP;
      renderDateStrip();
      renderEventList();
      track('filter_click', { filter: f });
    });

    $('ev-dates').addEventListener('click', function (e) {
      var chip = e.target.closest('[data-date]');
      if (!chip) return;
      var d = chip.getAttribute('data-date');
      state.date = state.date === d && d !== 'all' ? 'all' : d;
      state.limit = PREVIEW_STEP;
      renderDateStrip();
      renderEventList();
      track('date_select', { date: state.date });
    });
    $('ev-dates').addEventListener('scroll', updateDateStripHint, { passive: true });
    window.addEventListener('resize', updateDateStripHint);

    $('ev-search').addEventListener('input', function (e) {
      state.query = e.target.value || '';
      if (eventsSearchTimer) clearTimeout(eventsSearchTimer);
      eventsSearchTimer = setTimeout(function () {
        state.limit = PREVIEW_STEP;
        renderEventList();
      }, 120);
    });

    $('ev-empty').addEventListener('click', function (e) {
      if (e.target.closest('[data-ev-retry]')) { loadEvents(); return; }
      if (e.target.closest('[data-ev-reset]')) { resetEventFilters(); }
    });

    $('ev-grid').addEventListener('click', function (e) {
      var icsBtn = e.target.closest('[data-ics]');
      if (icsBtn) {
        downloadEventIcs(icsBtn.getAttribute('data-ics'));
        return;
      }
      var calLink = e.target.closest('a[data-cal]');
      if (calLink) {
        var calId = calLink.getAttribute('data-id');
        track('calendar_add', { type: 'google', event_id: calId });
        return; // 새 창으로 이동
      }
      var shareBtn = e.target.closest('[data-share-event]');
      if (shareBtn) {
        shareEvent(shareBtn.getAttribute('data-share-event'));
        return;
      }
      var out = e.target.closest('a[data-out="event"]');
      if (out) {
        var oid = out.getAttribute('data-id');
        var oev = state.byId[oid] || (state.snaps[oid] ? normalizeEvent(state.snaps[oid]) : null);
        track('event_click', {
          item_id: oid,
          item_name: oev ? oev.title : '',
          category: oev ? oev.categoryLabel : '',
          source: 'events',
          outbound_url: out.href
        });
        return; // 새 창으로 이동(기본 동작)은 그대로 둔다
      }
      var ansBtn = e.target.closest('[data-ans]');
      if (ansBtn) {
        var aid = ansBtn.getAttribute('data-ans');
        var box = $('ans-' + aid);
        if (box) {
          var open = box.classList.toggle('open');
          if (open) state.openAnswers.add(aid); else state.openAnswers.delete(aid);
          ansBtn.textContent = open ? '정답 닫기' : '정답 보기';
          ansBtn.setAttribute('aria-expanded', String(open));
        }
        return;
      }
      var chk = e.target.closest('[data-check]');
      if (chk) {
        toggleDone(chk.getAttribute('data-check'));
        return;
      }
      if (e.target.closest('[data-more-events]')) {
        state.limit += PREVIEW_STEP;
        renderEventList();
        return;
      }
      if (e.target.closest('.ev-ans')) return;
      var row = e.target.closest('.ev-row');
      if (row) toggleDone(row.getAttribute('data-row'));
    });
  }

  function bindDealsView() {
    $('dl-cats').addEventListener('click', function (e) {
      var btn = e.target.closest('.cat');
      if (!btn) return;
      var cat = btn.getAttribute('data-cat');
      dlState.activeCat = cat;
      dlState.limit = PREVIEW_STEP;
      Array.prototype.forEach.call($('dl-cats').querySelectorAll('.cat'), function (c) {
        var on = c === btn;
        c.classList.toggle('active', on);
        c.setAttribute('aria-selected', String(on));
      });
      if (btn.scrollIntoView) {
        try { btn.scrollIntoView({ behavior: 'smooth', inline: 'center', block: 'nearest' }); } catch (err) { /* ignore */ }
      }
      renderDeals();
      track('category_click', { category: cat, category_label: CAT_LABEL[cat] || cat });
    });

    $('dl-search').addEventListener('input', function (e) {
      dlState.query = e.target.value || '';
      if (dealsSearchTimer) clearTimeout(dealsSearchTimer);
      dealsSearchTimer = setTimeout(function () {
        dlState.limit = PREVIEW_STEP;
        renderDeals();
      }, 120);
    });

    var sortSel = $('dl-sort');
    if (sortSel) sortSel.addEventListener('change', function (e) {
      dlState.sort = e.target.value || 'score';
      dlState.limit = PREVIEW_STEP;
      renderDeals();
      track('deal_sort', { sort: dlState.sort });
    });
    var freeBtn = $('dl-free');
    if (freeBtn) freeBtn.addEventListener('click', function () {
      dlState.freeOnly = !dlState.freeOnly;
      freeBtn.classList.toggle('active', dlState.freeOnly);
      freeBtn.setAttribute('aria-pressed', String(dlState.freeOnly));
      dlState.limit = PREVIEW_STEP;
      renderDeals();
      track('filter_click', { filter: 'free_shipping', active: dlState.freeOnly });
    });

    $('dl-empty').addEventListener('click', function (e) {
      if (e.target.closest('[data-dl-retry]')) loadDeals();
      if (e.target.closest('[data-dl-reset]')) resetDealsFilters();
    });

    $('view-deals').addEventListener('click', function (e) {
      var sh = e.target.closest('[data-share-deal]');
      if (sh) {
        shareDeal(sh.getAttribute('data-share-deal'));
        return;
      }
      if (e.target.closest('[data-more-deals]')) {
        dlState.limit += PREVIEW_STEP;
        renderDeals();
        return;
      }
      var a = e.target.closest('a[data-out]');
      if (!a) return;
      var out = a.getAttribute('data-out');
      if (out === 'coupang_banner') {
        track('deal_click', {
          item_id: 'coupang_partners_banner',
          item_name: '쿠팡 오늘의 골드박스 · 로켓특가',
          link_type: 'affiliate_banner',
          is_affiliate: true,
          outbound_url: a.href
        });
        return;
      }
      var id = a.getAttribute('data-id');
      var d = dlState.byId[id];
      track('deal_click', {
        item_id: id,
        item_name: d ? d.title : '',
        store: d ? d.store : '',
        category: d ? d.cat : '',
        source: d ? d.source : '',
        link_type: d && d.isAffiliate ? 'affiliate' : 'deal',
        is_affiliate: !!(d && d.isAffiliate),
        outbound_url: a.href
      });
    });
  }

  function init() {
    bindTabs();
    bindEventsView();
    bindDealsView();
    syncFilterUI();
    setTab(tabFromHash(), {});
    renderMast();
    renderEventSummary();
    renderDateStrip();
    renderEventList();
    renderDeals();
    loadEvents();
    // 성능: 첫 진입에는 events.json만 먼저 불고고, hotdeals.json은 #deals 탭 진입 또는 유휴 시간에 지연 로드한다.
    var startDeals = function () {
      if (!dlState.loading && !dlState.loaded) loadDeals();
    };
    if (tabFromHash() === 'deals') startDeals();
    else if ('requestIdleCallback' in window) window.requestIdleCallback(startDeals, { timeout: 3500 });
    else setTimeout(startDeals, 1800);
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
