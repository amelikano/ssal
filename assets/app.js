/* 쌀먹 캘린더 — 무료 이벤트(마감 달력·발표일) + 오늘의 핫딜(에디토리얼 커머스 그리드)
   - data/events.json · data/hotdeals.json · data/affiliate_links.json 을 불러와 렌더링
   - 응모 완료 체크는 기존 키(ssalmeok:done:v1) 그대로 localStorage에 저장
   - 체크한 이벤트 메타데이터는 별도 스냅샷 캐시에 보관해 마감이 지나도 '내 응모·발표일'에 유지 */
(function () {
  'use strict';

  var STORAGE_DONE = 'ssalmeok:done:v1';
  var STORAGE_SNAP = 'ssalmeok:checked-meta:v1';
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

  // ── 날짜 유틸 ──────────────────────────────────────────────
  function $(id) { return document.getElementById(id); }
  var params = new URLSearchParams(location.search);
  function pad2(n) { return String(n).padStart(2, '0'); }
  function localISO(d) { return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate()); }
  var TODAY = /^\d{4}-\d{2}-\d{2}$/.test(params.get('today') || '') ? params.get('today') : localISO(new Date());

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
    ef: 'all',          // all | mine | nologin | quick | sns | big
    hideDone: false,
    date: 'all',
    query: '',
    limit: PREVIEW_STEP,
    done: loadDone(),
    snaps: loadSnaps(),
    tab: 'events'
  };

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
      categoryLabel: raw.categoryLabel || CATEGORY_LABEL[raw.category] || '이벤트'
    };
  }

  function snapshotOf(ev) {
    return {
      id: ev.id, title: ev.title, org: ev.org, prize: ev.prize, deadline: ev.deadline, time: ev.time,
      announce: ev.announce, noLogin: ev.noLogin, sns: ev.sns, quick: ev.quick, highValue: ev.highValue,
      answer: ev.answer, url: ev.url, category: ev.category, categoryLabel: ev.categoryLabel,
      savedAt: new Date().toISOString()
    };
  }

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
    var ta = a.time || '23:59';
    var tb = b.time || '23:59';
    if (ta !== tb) return ta < tb ? -1 : 1;
    if (a.highValue !== b.highValue) return a.highValue ? -1 : 1;
    return a.title.localeCompare(b.title, 'ko');
  }

  function haystackOf(ev) {
    return [ev.title, ev.org, ev.prize, ev.answer, ev.categoryLabel].join(' ').toLowerCase();
  }

  function filteredEvents() {
    var q = state.query.trim().toLowerCase();
    if (state.ef === 'mine') {
      var mine = mineList();
      if (!q) return mine;
      return mine.filter(function (ev) { return haystackOf(ev).indexOf(q) !== -1; });
    }
    return activeEvents().filter(function (ev) {
      if (state.date !== 'all' && ev.deadline !== state.date) return false;
      if (state.ef === 'nologin' && !ev.noLogin) return false;
      if (state.ef === 'quick' && !ev.quick) return false;
      if (state.ef === 'sns' && !ev.sns) return false;
      if (state.ef === 'big' && !ev.highValue) return false;
      if (state.hideDone && isDone(ev.id)) return false;
      if (q && haystackOf(ev).indexOf(q) === -1) return false;
      return true;
    }).sort(compareByDeadline);
  }

  // ── 렌더링: 무료 이벤트 ────────────────────────────────────
  function renderEventSummary() {
    var active = activeEvents();
    var total = active.length;
    var doneCount = active.filter(function (e) { return isDone(e.id); }).length;
    var remain = total - doneCount;
    var todayOpen = active.filter(function (e) { return e.deadline === TODAY && !isDone(e.id); }).length;
    var pct = total ? Math.round((doneCount / total) * 100) : 0;
    $('ev-remain').textContent = remain;
    $('ev-stat').textContent = doneCount + ' / ' + total;
    $('ev-bar-fill').style.width = pct + '%';
    var bar = $('ev-bar-fill').parentElement;
    if (bar && bar.setAttribute) bar.setAttribute('aria-valuenow', String(pct));
    $('ev-today').textContent = todayOpen;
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
  }

  function showEvEmpty(title, sub, actionHtml) {
    var box = $('ev-empty');
    box.innerHTML = '<div class="empty-t">' + esc(title) + '</div>'
      + (sub ? '<div class="empty-s">' + esc(sub) + '</div>' : '')
      + (actionHtml || '');
    box.classList.remove('hidden');
  }

  function evRowHtml(ev) {
    var done = isDone(ev.id);
    var diff = dayDiff(ev.deadline);
    var past = diff < 0;
    var urgent = diff === 0;
    var deadlineLabel;
    if (past) deadlineLabel = fmtShort(ev.deadline) + ' 마감됨';
    else if (diff === 0) deadlineLabel = '오늘 마감';
    else if (diff === 1) deadlineLabel = '내일 마감';
    else deadlineLabel = fmtShort(ev.deadline) + ' 마감';

    var annHtml = '';
    if (ev.announce) {
      var ad = dayDiff(ev.announce);
      var aShort = fmtShort(ev.announce);
      if (state.ef === 'mine') {
        var at;
        if (ad === 0) at = '발표 오늘';
        else if (ad > 0) at = '발표 ' + aShort + ' · D-' + ad;
        else at = '발표 ' + aShort + ' · D+' + (-ad);
        annHtml = '<span class="ev-tag ev-ann' + (ad === 0 ? ' today' : '') + '">' + esc(at) + '</span>';
      } else {
        annHtml = '<span class="ev-tag ev-ann' + (ad === 0 ? ' today' : '') + '">발표 ' + esc(aShort) + '</span>';
      }
    } else if (state.ef === 'mine') {
      annHtml = '<span class="ev-tag ev-ann muted">발표일 미정</span>';
    }

    var meta = '';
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
    var ansHtml = '';
    if (ev.answer) {
      ansHtml = '<div class="ev-ans-wrap">'
        + '<button type="button" class="ev-ans-btn" data-ans="' + idAttr + '" aria-expanded="false">정답 보기</button>'
        + '<div class="ev-ans" id="ans-' + idAttr + '">' + linkify(ev.answer) + '</div>'
        + '</div>';
    }
    return '<div class="ev-row' + (done ? ' done' : '') + (past ? ' past' : '') + '" data-row="' + idAttr + '">'
      + '<button type="button" class="ev-check" data-check="' + idAttr + '" role="checkbox" aria-checked="' + done + '" aria-label="응모 완료 체크: ' + esc(ev.title) + '">' + CHECK_SVG + '</button>'
      + '<div class="ev-main">'
      + '<div class="ev-meta">' + meta + '</div>'
      + '<a class="ev-title" href="' + url + '" target="_blank" rel="noopener noreferrer" data-out="event" data-id="' + idAttr + '">' + esc(ev.title) + '</a>'
      + '<div class="ev-prize">' + (ev.org ? '<span class="ev-org">' + esc(ev.org) + '</span> · ' : '') + esc(ev.prize) + '</div>'
      + ansHtml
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
      } else {
        showEvEmpty('조건에 맞는 이벤트가 없습니다', '다른 날짜나 필터로 찾아보세요.', '<button type="button" class="mini-btn primary" data-ev-reset>필터 초기화</button>');
      }
      return;
    }
    emptyBox.classList.add('hidden');
    var shown = list.slice(0, state.limit);
    var html = shown.map(evRowHtml).join('');
    if (list.length > shown.length) {
      html += '<button type="button" class="more-btn" data-more-events>남은 ' + (list.length - shown.length) + '건 더 보기</button>';
    }
    grid.innerHTML = html;
  }

  function syncFilterUI() {
    Array.prototype.forEach.call(document.querySelectorAll('#ev-filters .seg-btn'), function (btn) {
      var f = btn.getAttribute('data-ef');
      if (f === 'hideDone') {
        btn.classList.toggle('active', state.hideDone);
        btn.setAttribute('aria-pressed', String(state.hideDone));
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
    error: '',
    deals: [],
    byId: {},
    meta: null,
    affiliate: {},
    affIndex: {},
    activeCat: 'all',
    query: '',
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
  function classifyDealJS(d) {
    var text = (d.store || '') + ' ' + (d.title || '');
    var low = text.toLowerCase();
    if (d.feed === 'deal_oversea' || JS_OVERSEAS.test(d.store || '') || JS_OVERSEAS.test(d.title || '')) return 'overseas';
    if (d.price != null && d.price <= 2000) return 'won100';
    var best = '', bestScore = 0;
    Object.keys(JS_KW).forEach(function (cat) {
      var s = 0;
      JS_KW[cat].forEach(function (w) { if (low.indexOf(w.toLowerCase()) !== -1) s += 1; });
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
  function featureHTML(d) {
    var badge = dealBadge(d);
    var img = d.image ? '<img src="' + esc(d.image) + '" alt="' + esc(d.title) + '" width="640" height="640" decoding="async" onerror="this.parentNode.classList.add(\'img-missing\');this.remove();">' : '';
    return '<a class="feature-card" href="' + esc(d.link) + '" target="_blank" rel="' + dealRel(d) + '" data-out="deal" data-id="' + esc(d.id) + '">'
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
      + '<span class="media-fallback" aria-hidden="true">' + esc(d.store) + '</span>'
      + '</div>'
      + '</a>';
  }

  function cardHTML(d) {
    var badge = dealBadge(d);
    var img = d.image ? '<img src="' + esc(d.image) + '" alt="' + esc(d.title) + '" width="300" height="300" loading="lazy" decoding="async" onerror="this.parentNode.classList.add(\'img-missing\');this.remove();">' : '';
    return '<a class="card" href="' + esc(d.link) + '" target="_blank" rel="' + dealRel(d) + '" data-out="deal" data-id="' + esc(d.id) + '">'
      + '<div class="card-media' + (d.image ? '' : ' img-missing') + '">' + img
      + '<span class="badge' + (badge.hot ? ' hot' : '') + '">' + esc(badge.text) + '</span>'
      + '<span class="media-fallback" aria-hidden="true">' + esc(d.store) + '</span>'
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
      + '</a>';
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
    var q = dlState.query.trim().toLowerCase();
    var filtered = dlState.deals.filter(function (d) {
      if (dlState.activeCat !== 'all' && d.cat !== dlState.activeCat) return false;
      if (q) {
        var hay = [d.title, d.store, d.sourceLabel, CAT_LABEL[d.cat] || '', d.priceText].join(' ').toLowerCase();
        if (hay.indexOf(q) === -1) return false;
      }
      return true;
    });
    var showFeature = dlState.activeCat === 'all' && !q && filtered.length > 0;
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
      if (q) showDlEmpty('검색 결과가 없습니다', '다른 상품명이나 카테고리로 찾아보세요.', '');
      else showDlEmpty((CAT_LABEL[dlState.activeCat] || '이 카테고리') + '에 아직 등록된 딜이 없습니다', '잠시 후 다시 확인해 주세요.', '');
    } else {
      $('dl-empty').classList.add('hidden');
    }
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
    var upd = $('mast-updated');
    if (upd) upd.textContent = m ? (m[1] + ' 갱신') : '매일 12:00 갱신';
  }

  function renderFoot() {
    var el = $('foot-stamp');
    if (!el) return;
    var parts = [];
    if (state.loaded && !state.error) parts.push('무료 이벤트 ' + activeEvents().length + '건');
    if (dlState.loaded && !dlState.error) parts.push('오늘의 핫딜 ' + dlState.deals.length + '건');
    parts.push('매일 12:00 자동 갱신');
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
    if (isDeals) renderDeals();
    else { renderEventSummary(); renderEventList(); }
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
        dlState.loaded = true;
        $('tab-deals-n').textContent = dlState.deals.length;
        renderDeals();
        renderMast();
        renderFoot();
      })
      .catch(function (err) {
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

  function bindEventsView() {
    $('ev-filters').addEventListener('click', function (e) {
      var btn = e.target.closest('[data-ef]');
      if (!btn) return;
      var f = btn.getAttribute('data-ef');
      if (f === 'hideDone') {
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

    $('ev-search').addEventListener('input', function (e) {
      state.query = e.target.value || '';
      state.limit = PREVIEW_STEP;
      renderEventList();
    });

    $('ev-empty').addEventListener('click', function (e) {
      if (e.target.closest('[data-ev-retry]')) { loadEvents(); return; }
      if (e.target.closest('[data-ev-reset]')) { resetEventFilters(); }
    });

    $('ev-grid').addEventListener('click', function (e) {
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
      dlState.limit = PREVIEW_STEP;
      renderDeals();
    });

    $('dl-empty').addEventListener('click', function (e) {
      if (e.target.closest('[data-dl-retry]')) loadDeals();
    });

    $('view-deals').addEventListener('click', function (e) {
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
    loadDeals();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
