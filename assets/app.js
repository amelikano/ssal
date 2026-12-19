/* 쌀먹 캘린더 — 무료 경품·설문 마감 달력 프론트엔드
   data/events.json 을 불러와 월간 달력·필터·검색·완료 체크를 렌더링한다. */
(function () {
  'use strict';

  var STORAGE_KEY = 'ssalmeok:done:v1';
  var SOON_DAYS = 3;
  var PREVIEW_ROWS = 4;
  var WEEKDAYS = ['일', '월', '화', '수', '목', '금', '토'];
  var CATEGORY_LABEL = {
    survey: '설문', quiz: '퀴즈', vote: '투표', sns: 'SNS', event: '이벤트',
    apptech: '출석·앱테크', coupon: '쿠폰', trial: '체험단', contest: '공모'
  };
  var FILTERS = {
    nologin: function (ev) { return !!ev.noLogin; },
    quick: function (ev) { return !!ev.quick; },
    sns: function (ev) { return !!ev.sns; },
    highValue: function (ev) { return !!ev.highValue; }
  };

  // ── 날짜 유틸 ──────────────────────────────────────────────
  var params = new URLSearchParams(location.search);
  var pad2 = function (n) { return String(n).padStart(2, '0'); };
  function localISO(d) { return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate()); }
  var TODAY = /^\d{4}-\d{2}-\d{2}$/.test(params.get('today') || '') ? params.get('today') : localISO(new Date());

  function toUTC(iso) {
    var p = String(iso).split('-').map(Number);
    return Date.UTC(p[0], (p[1] || 1) - 1, p[2] || 1);
  }
  function dayDiff(iso) {
    if (!iso) return NaN;
    return Math.round((toUTC(iso) - toUTC(TODAY)) / 86400000);
  }
  function weekdayOf(iso) { return new Date(toUTC(iso)).getUTCDay(); }
  function fmtKorean(iso) {
    var p = String(iso).split('-').map(Number);
    var thisYear = Number(TODAY.slice(0, 4));
    var yearPrefix = p[0] !== thisYear ? p[0] + '년 ' : '';
    return yearPrefix + p[1] + '월 ' + p[2] + '일 (' + WEEKDAYS[weekdayOf(iso)] + ')';
  }
  function fmtKoreanFull(iso) {
    var p = String(iso).split('-').map(Number);
    return p[0] + '년 ' + p[1] + '월 ' + p[2] + '일 ' + WEEKDAYS[weekdayOf(iso)] + '요일';
  }
  function fmtShort(iso) {
    var p = String(iso).split('-').map(Number);
    return p[1] + '/' + p[2];
  }
  function isSoonDate(iso) {
    var d = dayDiff(iso);
    return d >= 0 && d <= SOON_DAYS;
  }

  // ── 문자열 유틸 ────────────────────────────────────────────
  function esc(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, function (ch) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch];
    });
  }
  function safeUrl(url) {
    try {
      var u = new URL(url, location.href);
      if (u.protocol === 'http:' || u.protocol === 'https:') return u.href;
    } catch (e) { /* ignore */ }
    return '#';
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

  // ── 저장소 ────────────────────────────────────────────────
  function loadDone() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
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
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(Array.from(set))); } catch (e) { /* ignore */ }
  }

  // ── 상태 ──────────────────────────────────────────────────
  var state = {
    loaded: false,
    error: '',
    events: [],
    meta: null,
    mode: 'deadline',      // deadline | announce
    selectedDay: 'all',
    filter: 'all',         // all | nologin | quick | sns | highValue
    hideDone: false,
    query: '',
    view: 'soon',          // soon(임박 3일 먼저) | all(전체 보기)
    calYear: Number(TODAY.slice(0, 4)),
    calMonth: Number(TODAY.slice(5, 7)),
    openOverrides: new Map(),
    moreOpen: new Set(),
    done: loadDone()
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

  function activeEvents() {
    // 마감이 지난 이벤트는 데이터가 조금 오래돼도 화면에서 숨긴다.
    return state.events.filter(function (ev) { return ev.deadline >= TODAY; });
  }

  function fieldOf(ev, mode) { return mode === 'announce' ? ev.announce : ev.deadline; }

  function isFiltering() {
    return !!state.query.trim() || state.selectedDay !== 'all' || state.filter !== 'all';
  }

  function matches(ev) {
    if (!fieldOf(ev, state.mode)) return false;
    if (state.selectedDay !== 'all' && fieldOf(ev, state.mode) !== state.selectedDay) return false;
    if (state.filter !== 'all' && FILTERS[state.filter] && !FILTERS[state.filter](ev)) return false;
    if (state.hideDone && isDone(ev.id)) return false;
    var q = state.query.trim().toLowerCase();
    if (q) {
      var haystack = [ev.title, ev.org, ev.prize, ev.answer, ev.categoryLabel].join(' ').toLowerCase();
      if (haystack.indexOf(q) === -1) return false;
    }
    return true;
  }

  function sortEvents(a, b) {
    var da = fieldOf(a, state.mode);
    var db = fieldOf(b, state.mode);
    if (da !== db) return da < db ? -1 : 1;
    var ta = a.time || '23:59';
    var tb = b.time || '23:59';
    if (state.mode === 'deadline' && ta !== tb) return ta < tb ? -1 : 1;
    if (a.highValue !== b.highValue) return a.highValue ? -1 : 1;
    return a.title.localeCompare(b.title, 'ko');
  }

  function filteredEvents() {
    return activeEvents().filter(matches).sort(sortEvents);
  }

  // ── 렌더링: Hero ───────────────────────────────────────────
  function renderHero() {
    var active = activeEvents();
    var total = active.length;
    var todayCount = active.filter(function (e) { return e.deadline === TODAY; }).length;
    var dueSoon = active.filter(function (e) { return isSoonDate(e.deadline); });
    var annList = active.filter(function (e) { return !!e.announce; });
    var annSoon = annList.filter(function (e) { return isSoonDate(e.announce); });

    var scope, label, bigNum, bigLabel, dateLine;
    if (state.mode === 'deadline') {
      scope = dueSoon.length ? dueSoon : active;
      label = dueSoon.length ? '마감 임박(3일 이내) 응모 진행률' : '전체 응모 진행률';
      bigNum = scope.filter(function (e) { return !isDone(e.id); }).length;
      bigLabel = dueSoon.length ? '3일 내 미응모' : '미응모';
      dateLine = fmtKoreanFull(TODAY) + ' · 오늘 마감 ' + todayCount + '건 · 전체 ' + total + '건';
    } else {
      scope = active;
      label = '전체 응모 진행률';
      bigNum = annSoon.length;
      bigLabel = '3일 내 발표';
      dateLine = fmtKoreanFull(TODAY) + ' · 발표 예정 ' + annList.length + '건';
    }
    var doneCount = scope.filter(function (e) { return isDone(e.id); }).length;
    var pct = scope.length ? Math.round((doneCount / scope.length) * 100) : 0;

    document.getElementById('hero-date').textContent = dateLine;
    document.getElementById('hero-num').innerHTML = bigNum + '건<span>' + bigLabel + '</span>';
    document.getElementById('progress-label').textContent = label;
    document.getElementById('progress-text').textContent = doneCount + ' / ' + scope.length + ' 완료 (' + pct + '%)';
    document.getElementById('progress-bar').style.width = pct + '%';
    var track = document.getElementById('progress-bar').parentElement;
    if (track) {
      track.setAttribute('aria-valuemin', '0');
      track.setAttribute('aria-valuemax', '100');
      track.setAttribute('aria-valuenow', String(pct));
    }
  }

  // ── 렌더링: 필터 pill 개수 ─────────────────────────────────
  function renderPillCounts() {
    var base = activeEvents().filter(function (e) { return !!fieldOf(e, state.mode); });
    var counts = {
      all: base.length,
      nologin: base.filter(FILTERS.nologin).length,
      quick: base.filter(FILTERS.quick).length,
      sns: base.filter(FILTERS.sns).length,
      highValue: base.filter(FILTERS.highValue).length
    };
    Object.keys(counts).forEach(function (key) {
      var el = document.querySelector('.pill[data-filter="' + key + '"] .pill-count');
      if (el) el.textContent = counts[key];
    });
  }

  // ── 렌더링: 월간 달력 ──────────────────────────────────────
  function calendarRange() {
    var base = activeEvents();
    var dates = [];
    base.forEach(function (e) {
      var f = fieldOf(e, state.mode);
      if (f) dates.push(f);
    });
    var minY = Number(TODAY.slice(0, 4)), minM = Number(TODAY.slice(5, 7));
    var maxY = minY, maxM = minM;
    dates.forEach(function (iso) {
      var y = Number(iso.slice(0, 4)), m = Number(iso.slice(5, 7));
      if (y < minY || (y === minY && m < minM)) { minY = y; minM = m; }
      if (y > maxY || (y === maxY && m > maxM)) { maxY = y; maxM = m; }
    });
    return { minY: minY, minM: minM, maxY: maxY, maxM: maxM };
  }

  function renderCalendar() {
    var field = state.mode;
    var dateSet = {};
    activeEvents().forEach(function (ev) {
      var f = fieldOf(ev, field);
      if (f) dateSet[f] = true;
    });

    document.getElementById('cal-title').textContent = state.calYear + '년 ' + state.calMonth + '월';

    var range = calendarRange();
    var curIdx = state.calYear * 12 + (state.calMonth - 1);
    var minIdx = range.minY * 12 + (range.minM - 1);
    var maxIdx = range.maxY * 12 + (range.maxM - 1);
    document.getElementById('cal-prev').disabled = curIdx <= minIdx;
    document.getElementById('cal-next').disabled = curIdx >= maxIdx;

    var first = new Date(Date.UTC(state.calYear, state.calMonth - 1, 1));
    var startDow = first.getUTCDay();
    var daysInMonth = new Date(Date.UTC(state.calYear, state.calMonth, 0)).getUTCDate();

    var html = '';
    WEEKDAYS.forEach(function (w, i) {
      html += '<div class="cal-dow' + (i === 0 ? ' sun' : '') + '">' + w + '</div>';
    });
    for (var i = 0; i < startDow; i++) html += '<div class="cal-cell empty"></div>';
    for (var day = 1; day <= daysInMonth; day++) {
      var iso = state.calYear + '-' + pad2(state.calMonth) + '-' + pad2(day);
      var has = !!dateSet[iso];
      var cls = ['cal-cell'];
      if (iso === TODAY) cls.push('today');
      if (state.selectedDay === iso) cls.push('selected');
      html += '<button type="button" class="' + cls.join(' ') + '" data-cal-day="' + iso + '" aria-label="' + esc(fmtKorean(iso)) + (has ? ' · 이벤트 있음' : '') + '" aria-pressed="' + (state.selectedDay === iso) + '">'
        + '<span>' + day + '</span>'
        + (has ? '<span class="cal-dot"></span>' : '<span style="height:5px"></span>')
        + '</button>';
    }
    document.getElementById('cal-grid').innerHTML = html;
  }

  // ── 렌더링: 모바일 날짜 스트립 ─────────────────────────────
  function renderStrip() {
    var field = state.mode;
    var base = activeEvents().filter(function (e) { return !!fieldOf(e, field); });
    var counts = {};
    base.forEach(function (ev) {
      var d = fieldOf(ev, field);
      counts[d] = (counts[d] || 0) + 1;
    });
    var days = Object.keys(counts).sort();

    var html = '<button type="button" class="day-chip' + (state.selectedDay === 'all' ? ' active' : '') + '" data-day="all">'
      + '<span class="d-top">전체</span><span class="d-num">' + base.length + '건</span></button>';

    days.forEach(function (d) {
      var diff = dayDiff(d);
      var top = diff === 0 ? '오늘' : (diff === 1 ? '내일' : WEEKDAYS[weekdayOf(d)]);
      html += '<button type="button" class="day-chip' + (state.selectedDay === d ? ' active' : '') + '" data-day="' + d + '">'
        + '<span class="d-top">' + top + '</span><span class="d-num">' + fmtShort(d) + '</span></button>';
    });
    document.getElementById('day-strip').innerHTML = html;
  }

  // ── 렌더링: 이벤트 카드 ────────────────────────────────────
  function rowHtml(ev) {
    var done = isDone(ev.id);
    var iso = fieldOf(ev, state.mode);
    var diff = dayDiff(iso);
    var dText, dCls = '';
    if (diff === 0) { dText = state.mode === 'deadline' ? '오늘' : '발표'; dCls = 'today'; }
    else if (diff === 1) { dText = 'D-1'; dCls = 'soon'; }
    else if (diff > 1) { dText = 'D-' + diff; }
    else { dText = fmtShort(iso); }

    var url = safeUrl(ev.url);
    var meta = [];
    meta.push('<span class="meta-item"><span class="dot" style="background:' + (ev.noLogin ? 'var(--green)' : 'var(--amber)') + '"></span>' + (ev.noLogin ? '로그인X' : '로그인 필요') + '</span>');
    meta.push('<span class="meta-item">' + esc(ev.categoryLabel) + '</span>');
    if (ev.quick) meta.push('<span class="meta-item">10초 컷</span>');
    if (ev.sns) meta.push('<span class="meta-item">인스타·SNS</span>');
    if (ev.highValue) meta.push('<span class="meta-item hi">고액 경품</span>');
    if (state.mode === 'deadline' && ev.time) meta.push('<span class="meta-item">' + esc(ev.time) + ' 마감</span>');
    if (state.mode === 'deadline' && ev.announce) meta.push('<span class="meta-item">발표 ' + esc(fmtShort(ev.announce)) + '</span>');

    var ansBtn = ev.answer
      ? '<button type="button" class="mini-btn" data-ans="' + esc(ev.id) + '" aria-expanded="false">정답 보기</button>'
      : '';
    var ansBox = ev.answer
      ? '<div class="answer-box" id="ans-' + esc(ev.id) + '">' + linkify(ev.answer) + '</div>'
      : '';

    return '<div class="row' + (done ? ' done' : '') + '" data-row="' + esc(ev.id) + '">'
      + '<button type="button" class="check-btn' + (done ? ' checked' : '') + '" data-check="' + esc(ev.id) + '" aria-pressed="' + done + '" aria-label="응모 완료 체크: ' + esc(ev.title) + '">'
      + '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 8.5l3 3 6-6.5" stroke-linecap="round" stroke-linejoin="round"/></svg></button>'
      + '<div class="row-body">'
      + '<div class="row-top"><div>'
      + '<div class="org">' + esc(ev.org) + '</div>'
      + '<a class="title-link" href="' + url + '" target="_blank" rel="noopener noreferrer">' + esc(ev.title) + '</a>'
      + '</div><span class="badge ' + dCls + '">' + dText + '</span></div>'
      + '<div class="prize">' + esc(ev.prize) + '</div>'
      + '<div class="meta">' + meta.join('') + '</div>'
      + '<div class="actions">'
      + '<a class="mini-btn primary" href="' + url + '" target="_blank" rel="noopener noreferrer">응모하기</a>'
      + ansBtn
      + '</div>'
      + ansBox
      + '</div></div>';
  }

  function dateHeading(iso) {
    var diff = dayDiff(iso);
    var base = fmtKorean(iso);
    if (state.mode === 'deadline') {
      if (diff === 0) return '오늘 마감 · ' + base;
      if (diff === 1) return '내일 마감 · ' + base;
      if (diff === 2) return '모레 마감 · ' + base;
      return base;
    }
    if (diff === 0) return '오늘 발표 · ' + base;
    if (diff === 1) return '내일 발표 · ' + base;
    return base;
  }

  function midAdHtml() {
    return '<div class="ad-slot" style="margin-bottom:18px" aria-label="인피드 광고 영역">'
      + '<div class="ad-copy"><strong>추천 앱테크 · 제휴 슬롯</strong> — 리스트 중간 네이티브 광고 자리</div>'
      + '<span class="ad-tag">AD</span></div>';
  }

  function renderSections() {
    var container = document.getElementById('sections');
    var dayBar = document.getElementById('active-day-bar');
    var summaryEl = document.getElementById('view-summary');

    if (state.selectedDay !== 'all') {
      dayBar.classList.add('show');
      document.getElementById('active-day-label').textContent =
        fmtKorean(state.selectedDay) + ' ' + (state.mode === 'deadline' ? '마감' : '발표') + ' 필터 중';
    } else {
      dayBar.classList.remove('show');
    }

    if (!state.loaded) {
      container.innerHTML = '<div class="empty">이벤트를 불러오는 중…</div>';
      summaryEl.textContent = '';
      return;
    }
    if (state.error) {
      container.innerHTML = '<div class="empty"><strong>이벤트를 불러오지 못했어요.</strong>'
        + '<span class="error-detail">' + esc(state.error) + '</span>'
        + '<div><button type="button" class="mini-btn primary" data-retry>다시 시도</button></div></div>';
      summaryEl.textContent = '';
      return;
    }

    var items = filteredEvents();
    var soonCount = items.filter(function (ev) { return isSoonDate(fieldOf(ev, state.mode)); }).length;
    summaryEl.textContent = items.length ? ('3일 이내 ' + soonCount + '건 · 이후 ' + (items.length - soonCount) + '건') : '';

    if (!items.length) {
      var hasFilter = isFiltering() || state.hideDone;
      container.innerHTML = '<div class="empty"><strong>조건에 맞는 이벤트가 없어요.</strong><br>'
        + (hasFilter ? '검색어나 필터를 바꿔 보세요.' : '새 이벤트가 올라오면 여기에 표시됩니다.')
        + (hasFilter ? '<div><button type="button" class="mini-btn primary" data-reset>필터 초기화</button></div>' : '')
        + '</div>';
      return;
    }

    var groups = {};
    var dates = [];
    items.forEach(function (ev) {
      var d = fieldOf(ev, state.mode);
      if (!groups[d]) { groups[d] = []; dates.push(d); }
      groups[d].push(ev);
    });
    dates.sort();

    var filtering = isFiltering();
    var viewAll = state.view === 'all';
    var html = '';

    dates.forEach(function (date, idx) {
      var list = groups[date];
      var defaultOpen = filtering || viewAll ? true : isSoonDate(date);
      var open = state.openOverrides.has(date) ? state.openOverrides.get(date) : defaultOpen;

      var preview = (!filtering && !viewAll && !state.moreOpen.has(date)) ? PREVIEW_ROWS : Infinity;
      var visible = list.slice(0, preview);
      var hiddenCount = list.length - visible.length;

      var rowsHtml = visible.map(rowHtml).join('');
      if (hiddenCount > 0) {
        rowsHtml += '<button type="button" class="more-btn" data-more="' + date + '">' + hiddenCount + '건 더 보기</button>';
      }

      var diff = dayDiff(date);
      var soonMark = (state.mode === 'deadline' && diff === 0) ? '<span class="soon-dot" aria-hidden="true"></span>' : '';

      html += '<section class="section' + (open ? '' : ' collapsed') + '" data-date="' + date + '">'
        + '<button type="button" class="sec-toggle" data-toggle-section="' + date + '" aria-expanded="' + open + '">'
        + '<span class="sec-title">' + soonMark + esc(dateHeading(date)) + '</span>'
        + '<span class="sec-right"><span class="sec-count">' + list.length + '건</span>'
        + '<svg class="chev" viewBox="0 0 20 20" aria-hidden="true"><path d="M5 8l5 5 5-5" stroke-linecap="round" stroke-linejoin="round"/></svg></span>'
        + '</button>'
        + '<div class="card">' + rowsHtml + '</div>'
        + '</section>';

      if (idx === 1 && dates.length > 2) html += midAdHtml();
    });

    container.innerHTML = html;
  }

  function renderFooterMeta() {
    var stampEl = document.getElementById('data-stamp');
    if (!stampEl) return;
    if (state.meta && state.meta.generated_at) {
      var g = String(state.meta.generated_at).replace('T', ' ').slice(0, 16);
      stampEl.textContent = '마지막 자동 수집 ' + g + ' (KST) · 총 ' + activeEvents().length + '건';
    } else {
      stampEl.textContent = '체크 내역은 이 기기에만 저장됩니다';
    }
  }

  function renderAll() {
    renderHero();
    renderPillCounts();
    renderCalendar();
    renderStrip();
    renderSections();
    renderFooterMeta();
  }

  // ── 상호작용 ──────────────────────────────────────────────
  function toggleDone(id) {
    if (state.done.has(id)) state.done.delete(id); else state.done.add(id);
    saveDone(state.done);

    if (state.hideDone) {
      renderSections();
      renderHero();
      return;
    }
    var rows = document.querySelectorAll('[data-row="' + id + '"]');
    Array.prototype.forEach.call(rows, function (row) {
      var checked = isDone(id);
      row.classList.toggle('done', checked);
      var btn = row.querySelector('.check-btn');
      if (btn) {
        btn.classList.toggle('checked', checked);
        btn.setAttribute('aria-pressed', String(checked));
      }
    });
    renderHero();
  }

  function toggleSection(date) {
    var filtering = isFiltering();
    var defaultOpen = (filtering || state.view === 'all') ? true : isSoonDate(date);
    var current = state.openOverrides.has(date) ? state.openOverrides.get(date) : defaultOpen;
    state.openOverrides.set(date, !current);
    renderSections();
  }

  function resetFilters() {
    state.query = '';
    state.selectedDay = 'all';
    state.filter = 'all';
    state.hideDone = false;
    state.openOverrides.clear();
    state.moreOpen.clear();
    var search = document.getElementById('search');
    if (search) search.value = '';
    Array.prototype.forEach.call(document.querySelectorAll('.pill[data-filter]'), function (btn) {
      var f = btn.getAttribute('data-filter');
      if (f === 'hideDone') btn.classList.remove('active');
      else btn.classList.toggle('active', f === 'all');
    });
    renderAll();
  }

  function setMode(mode) {
    if (state.mode === mode) return;
    state.mode = mode;
    state.selectedDay = 'all';
    state.openOverrides.clear();
    state.moreOpen.clear();
    Array.prototype.forEach.call(document.querySelectorAll('.mode-btn'), function (btn) {
      var active = btn.getAttribute('data-mode') === mode;
      btn.classList.toggle('active', active);
      btn.setAttribute('aria-selected', String(active));
    });
    renderAll();
  }

  function setView(view) {
    if (state.view === view) return;
    state.view = view;
    state.openOverrides.clear();
    state.moreOpen.clear();
    Array.prototype.forEach.call(document.querySelectorAll('.view-btn'), function (btn) {
      var active = btn.getAttribute('data-view') === view;
      btn.classList.toggle('active', active);
      btn.setAttribute('aria-pressed', String(active));
    });
    renderSections();
  }

  function setFilter(filter) {
    state.filter = filter;
    state.openOverrides.clear();
    state.moreOpen.clear();
    Array.prototype.forEach.call(document.querySelectorAll('.pill[data-filter]'), function (btn) {
      var f = btn.getAttribute('data-filter');
      if (f === 'hideDone') return;
      var active = f === filter;
      btn.classList.toggle('active', active);
      btn.setAttribute('aria-pressed', String(active));
    });
    renderAll();
  }

  function selectDay(date) {
    state.selectedDay = state.selectedDay === date ? 'all' : date;
    state.openOverrides.clear();
    state.moreOpen.clear();
    if (state.selectedDay !== 'all') {
      var y = Number(state.selectedDay.slice(0, 4)), m = Number(state.selectedDay.slice(5, 7));
      state.calYear = y; state.calMonth = m;
    }
    renderAll();
  }

  function bindEvents() {
    // 검색
    document.getElementById('search').addEventListener('input', function (e) {
      state.query = e.target.value;
      state.openOverrides.clear();
      renderSections();
    });

    // 모드 전환 (마감일 / 발표일)
    Array.prototype.forEach.call(document.querySelectorAll('.mode-btn'), function (btn) {
      btn.addEventListener('click', function () { setMode(btn.getAttribute('data-mode')); });
    });

    // 보기 전환 (임박 3일 먼저 / 전체 보기)
    Array.prototype.forEach.call(document.querySelectorAll('.view-btn'), function (btn) {
      btn.addEventListener('click', function () { setView(btn.getAttribute('data-view')); });
    });

    // 필터 pill
    Array.prototype.forEach.call(document.querySelectorAll('.pill[data-filter]'), function (btn) {
      btn.addEventListener('click', function () {
        var f = btn.getAttribute('data-filter');
        if (f === 'hideDone') {
          state.hideDone = !state.hideDone;
          btn.classList.toggle('active', state.hideDone);
          btn.setAttribute('aria-pressed', String(state.hideDone));
          state.openOverrides.clear();
          renderSections();
          return;
        }
        setFilter(f);
      });
    });

    // 달력 조작
    document.getElementById('cal-prev').addEventListener('click', function () {
      state.calMonth -= 1;
      if (state.calMonth < 1) { state.calMonth = 12; state.calYear -= 1; }
      renderCalendar();
    });
    document.getElementById('cal-next').addEventListener('click', function () {
      state.calMonth += 1;
      if (state.calMonth > 12) { state.calMonth = 1; state.calYear += 1; }
      renderCalendar();
    });
    document.getElementById('cal-today').addEventListener('click', function () {
      state.calYear = Number(TODAY.slice(0, 4));
      state.calMonth = Number(TODAY.slice(5, 7));
      renderCalendar();
    });
    document.getElementById('cal-grid').addEventListener('click', function (e) {
      var cell = e.target.closest('[data-cal-day]');
      if (cell) selectDay(cell.getAttribute('data-cal-day'));
    });

    // 모바일 날짜 스트립
    document.getElementById('day-strip').addEventListener('click', function (e) {
      var chip = e.target.closest('[data-day]');
      if (!chip) return;
      var d = chip.getAttribute('data-day');
      if (d === 'all') {
        state.selectedDay = 'all';
        state.openOverrides.clear();
        state.moreOpen.clear();
        renderAll();
      } else {
        selectDay(d);
      }
    });

    // 선택한 날짜 해제
    document.getElementById('clear-day').addEventListener('click', function () {
      state.selectedDay = 'all';
      state.openOverrides.clear();
      state.moreOpen.clear();
      renderAll();
    });

    // 모바일 달력 열기/닫기
    document.getElementById('cal-toggle').addEventListener('click', function () {
      var card = document.getElementById('cal-card');
      var open = card.classList.toggle('open');
      this.textContent = open ? '달력 닫기' : '달력 보기';
      this.setAttribute('aria-expanded', String(open));
    });

    // 목록 내부 클릭 위임 (체크 · 정답 · 섹션 접기 · 더 보기 · 재시도 · 초기화)
    document.getElementById('sections').addEventListener('click', function (e) {
      var check = e.target.closest('[data-check]');
      if (check) { toggleDone(check.getAttribute('data-check')); return; }

      var ans = e.target.closest('[data-ans]');
      if (ans) {
        var id = ans.getAttribute('data-ans');
        var box = document.getElementById('ans-' + id);
        if (box) {
          var open = box.classList.toggle('open');
          ans.textContent = open ? '정답 닫기' : '정답 보기';
          ans.setAttribute('aria-expanded', String(open));
        }
        return;
      }

      var secToggle = e.target.closest('[data-toggle-section]');
      if (secToggle) { toggleSection(secToggle.getAttribute('data-toggle-section')); return; }

      var more = e.target.closest('[data-more]');
      if (more) {
        state.moreOpen.add(more.getAttribute('data-more'));
        renderSections();
        return;
      }

      if (e.target.closest('[data-retry]')) { loadEvents(); return; }
      if (e.target.closest('[data-reset]')) { resetFilters(); return; }
    });
  }

  // ── 데이터 로드 ───────────────────────────────────────────
  function loadEvents() {
    state.error = '';
    state.loaded = false;
    renderSections();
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
        state.loaded = true;
        renderAll();
      })
      .catch(function (err) {
        state.loaded = true;
        state.error = (err && err.message) ? err.message : String(err);
        state.events = [];
        renderAll();
      });
  }

  function init() {
    document.getElementById('hero-date').textContent = fmtKoreanFull(TODAY);
    bindEvents();
    renderAll();
    loadEvents();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
