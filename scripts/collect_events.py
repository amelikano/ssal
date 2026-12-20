#!/usr/bin/env python3
"""쌀먹 캘린더 — 무료 경품·설문·퀴즈 이벤트 수집기.

여러 공개 소스에서 "마감 전 무료 이벤트"를 모아 data/events.json 으로 정규화한다.
표준 라이브러리만 사용하므로 GitHub Actions 에서 별도 설치 없이 바로 실행된다.

수집 소스
  1. 유틸픽 경품픽   https://utilpick.com/api/events       (JSON)
  2. 오늘역대가      https://yeokdaega.pages.dev/events/   (events.js + 상세 카드 HTML)
  3. 줍줍노트        https://event.lalatap.kr/ai.json      (JSON, 실패 시 llms.txt)
  4. 날마다.이벤트   https://event.nalmada.net/            (HTML, 확인된 정답 포함)
  5. 직접 확인 시드  scripts/seed_events.json              (직접 확인한 정답·응모 링크 보강)

출력: data/events.json
  {
    "generated_at": "2026-12-19T19:10:00+09:00",
    "today": "2026-12-19",
    "count": 290,
    "counts": {"noLogin": ..., "sns": ..., "quick": ..., "highValue": ..., "withAnswer": ...},
    "sources": [...],
    "events": [
      {"id","title","org","prize","deadline","time","announce",
       "noLogin","sns","quick","highValue","answer","url","category","source","sources"}
    ]
  }

사용법:
    python scripts/collect_events.py
    python scripts/collect_events.py --today 2026-12-19 --output data/events.json
"""
from __future__ import annotations

import argparse
import difflib
import gzip
import hashlib
import html as htmllib
import json
import os
import re
import sys
import time
import unicodedata
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib import error as urlerror
from urllib import request as urlrequest
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

KST = timezone(timedelta(hours=9))
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DEFAULT_OUTPUT = ROOT / "data" / "events.json"
SEED_PATH = HERE / "seed_events.json"

USER_AGENT = (
    "Mozilla/5.0 (compatible; SsalmeokCalendarBot/1.0; "
    "+https://todayssal.pages.dev/)"
)

SOURCE_META = {
    "utilpick": {
        "label": "유틸픽 경품픽",
        "page": "https://utilpick.com/events",
        "endpoint": "https://utilpick.com/api/events",
    },
    "yeokdaega": {
        "label": "오늘역대가",
        "page": "https://yeokdaega.pages.dev/events/",
        "endpoint": "https://yeokdaega.pages.dev/data/events.js",
    },
    "lalatap": {
        "label": "줍줍노트",
        "page": "https://event.lalatap.kr/",
        "endpoint": "https://event.lalatap.kr/ai.json",
    },
    "nalmada": {
        "label": "날마다.이벤트",
        "page": "https://event.nalmada.net/",
        "endpoint": "https://event.nalmada.net/",
    },
    "seed": {
        "label": "직접 확인 시드",
        "page": "",
        "endpoint": "scripts/seed_events.json",
    },
}

# 필드 우선순위(앞에 있을수록 우선). 시드는 사람이 확인한 값이라 title/url/answer/announce 에서 우선한다.
PRIORITY = ["seed", "utilpick", "nalmada", "yeokdaega", "lalatap"]

CATEGORY_LABELS = {
    "survey": "설문",
    "quiz": "퀴즈",
    "vote": "투표",
    "sns": "SNS",
    "event": "이벤트",
    "apptech": "출석·앱테크",
    "coupon": "쿠폰",
    "trial": "체험단",
    "contest": "공모",
}


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------

def http_get(url: str, timeout: int = 25, retries: int = 2) -> str:
    """공개 페이지를 가져온다. gzip 응답과 인코딩을 처리하고 실패 시 재시도한다."""
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = urlrequest.Request(
                url,
                headers={
                    "User-Agent": USER_AGENT,
                    "Accept": "application/json, text/plain, text/html, */*;q=0.8",
                    "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.5",
                    "Accept-Encoding": "gzip, identity",
                },
            )
            with urlrequest.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                if (resp.headers.get("Content-Encoding") or "").lower() == "gzip":
                    raw = gzip.decompress(raw)
                charset = resp.headers.get_content_charset() or "utf-8"
                return raw.decode(charset, errors="replace")
        except Exception as exc:  # noqa: BLE001 - 어떤 실패든 다음 소스로 넘어가도록
            last_err = exc
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"GET {url} failed: {last_err}")


# ---------------------------------------------------------------------------
# 텍스트 · 날짜 유틸
# ---------------------------------------------------------------------------

WS_RE = re.compile(r"\s+")


HTML_TAG_RE = re.compile(r"</?[a-zA-Z][a-zA-Z0-9]*(?:\s[^<>]*)?>")


def clean_text(value) -> str:
    if value is None:
        return ""
    text = htmllib.unescape(str(value))
    # 실제 HTML 태그만 지운다. '<내 곁에 국민연금>' 같은 제목의 꺾쇠는 살린다.
    text = HTML_TAG_RE.sub(" ", text)
    return WS_RE.sub(" ", text).strip()


def strip_tags(fragment: str) -> str:
    return clean_text(fragment)


DATE_RE = re.compile(r"(20\d{2})\s*[.\-/]\s*(\d{1,2})\s*[.\-/]\s*(\d{1,2})")


def extract_date(text: str) -> str:
    """'2026. 12. 20.' / '2026-12-20' / '2026년 12월 20일' 등에서 YYYY-MM-DD 추출."""
    if not text:
        return ""
    m = DATE_RE.search(text)
    if not m:
        m = re.search(r"(20\d{2})\s*년\s*(\d{1,2})\s*월\s*(\d{1,2})\s*일", text)
    if not m:
        return ""
    y, mo, d = (int(x) for x in m.groups())
    try:
        return date(y, mo, d).isoformat()
    except ValueError:
        return ""


def parse_kr_time(ampm: str | None, hour: str | None, minute: str | None) -> str:
    if not hour or not minute:
        return ""
    h, mi = int(hour), int(minute)
    if ampm == "오후" and h < 12:
        h += 12
    if ampm == "오전" and h == 12:
        h = 0
    if 0 <= h <= 23 and 0 <= mi <= 59:
        return f"{h:02d}:{mi:02d}"
    return ""


def normalize_url(url: str) -> str:
    """중복 비교용 URL 정규화(스킴·www·추적 파라미터 제거)."""
    url = (url or "").strip()
    if not url:
        return ""
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    try:
        parts = urlsplit(url)
    except ValueError:
        return url.lower()
    host = parts.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    path = re.sub(r"/{2,}", "/", parts.path).rstrip("/")
    query = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if not re.match(r"^(utm_|fbclid|gclid|igshid|ref|share)", k.lower())
    ]
    query.sort()
    return urlunsplit(("", host, path, urlencode(query), ""))


def normalize_title(title: str) -> str:
    """중복 비교용 제목 키. 대괄호·괄호 부연, ' — 부제', 연도, 기호 제거."""
    text = unicodedata.normalize("NFKC", title or "")
    text = re.sub(r"\[[^\]]*\]", " ", text)
    text = re.split(r"\s+[—–]\s+", text)[0]
    text = re.sub(r"\([^)]*\)", " ", text)
    text = text.lower()
    text = re.sub(r"20\d{2}\s*년도?", " ", text)
    text = re.sub(r"20\d{2}", " ", text)
    text = re.sub(r"[^0-9a-z가-힣]", "", text)
    return text


def normalize_org(org: str) -> str:
    text = unicodedata.normalize("NFKC", org or "").lower()
    text = re.sub(r"\(사\)|\(주\)|\(재\)|\(사단법인\)|\(재단법인\)", "", text)
    text = re.sub(r"[^0-9a-z가-힣]", "", text)
    return text


# 맞춤법 정규화 — 퀴즈 정답을 맞히는 문맥의 '맞추고' → '맞히고' ('퍼즐 맞추고' 같은 물건 맞추기는 유지)
SPELLING_FIXES = (
    (re.compile(r"(?<!퍼즐 )(?<!퍼즐)맞추고"), "맞히고"),
)


def fix_spelling(text: str) -> str:
    out = str(text or "")
    for pat, repl in SPELLING_FIXES:
        out = pat.sub(repl, out)
    return out


PRIZE_PAREN_COUNT_RE = re.compile(r"\(\s*추첨\s*(\d{1,4})\s*명\s*\)")
PRIZE_DASH_COUNT_RE = re.compile(r"\s*[-–—]\s*(\d{1,4})\s*명")
PRIZE_UNKNOWN_DASH_RE = re.compile(r"\s*[-–—]\s*00\s*명")
PRIZE_UNKNOWN_RE = re.compile(r"(?<!\d)00\s*명")
PRIZE_PAREN_COUNT_DONE_RE = re.compile(r"명\s*추첨\s*\)\s*추첨")
PRIZE_BARE_COUNT_RE = re.compile(r"(?<!추첨 )(?<!추첨)(\d{1,4})\s*명(?!\s*(?:추첨|추가))")
PRIZE_DASH_ALL_RE = re.compile(r"\s*[-–—]\s*(전원)")


def normalize_prize_display(prize: str) -> str:
    """경품 인원 표기 통일 — `-30명`, `(추첨 200명)`, `200명` → `30명 추첨` / `(200명 추첨)` / `200명 추첨`.

    `-00명`·`00명` 처럼 인원이 비어 있는 출처 표기는 `(인원 미정)`으로 정리한다.
    이미 `N명 추첨`으로 적힌 값은 그대로 두어 여러 번 적용해도 결과가 같다(멱등).
    """
    out = clean_text(prize)
    if not out:
        return ""
    out = PRIZE_UNKNOWN_DASH_RE.sub(" (인원 미정)", out)
    out = PRIZE_UNKNOWN_RE.sub("(인원 미정)", out)
    out = PRIZE_PAREN_COUNT_RE.sub(r"(\1명 추첨)", out)
    out = PRIZE_DASH_COUNT_RE.sub(lambda m: f" {m.group(1)}명 추첨", out)
    out = PRIZE_DASH_ALL_RE.sub(lambda m: f" {m.group(1)}", out)
    out = PRIZE_BARE_COUNT_RE.sub(lambda m: f"{m.group(1)}명 추첨", out)
    out = PRIZE_PAREN_COUNT_DONE_RE.sub("명 추첨)", out)
    out = re.sub(r"명\s*추첨\s+추첨", "명 추첨", out)
    out = WS_RE.sub(" ", out).strip()
    return out


PRIZE_AMOUNT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(만|천)?\s*원")
PRIZE_COUNT_RE = re.compile(r"(\d{1,4})\s*명")


def prize_dedupe_signature(prize: str) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """중복 이벤트 비교용 경품 서명 — 금액(원 환산)·추첨 인원 숫자 조합만 뽑는다.

    `네이버페이 1만원권-70명` / `네이버페이 1만원 (70명 추첨)` / `네이버페이 포인트 5,000원권 200명` /
    `네이버페이 포인트 5천원-200명` 처럼 표기만 다른 같은 경품을 같게 묶는다.
    """
    text = unicodedata.normalize("NFKC", prize or "").lower()
    amounts: set[int] = set()
    for m in PRIZE_AMOUNT_RE.finditer(text):
        value = float(m.group(1))
        unit = m.group(2)
        if unit == "만":
            value *= 10000
        elif unit == "천":
            value *= 1000
        amounts.add(int(round(value)))
    counts = sorted(int(m.group(1)) for m in PRIZE_COUNT_RE.finditer(text))
    return tuple(sorted(amounts)), tuple(counts)


def dedupe_signature(rec: dict) -> tuple | None:
    """(기관, 마감일, 경품 금액·인원) 정규화 키. 제목만 다른 중복 이벤트를 잡는다."""
    org = normalize_org(rec.get("org") or "")
    deadline = extract_date(rec.get("deadline") or "")
    amounts, counts = prize_dedupe_signature(rec.get("prize") or "")
    if not org or not deadline or (not amounts and not counts):
        return None
    return (org, deadline, amounts, counts)


def clean_display_title(title: str) -> str:
    """화면 표시용 제목. '— 경품 100명' 같은 부제는 떼어낸다."""
    title = fix_spelling(clean_text(title))
    if not title:
        return ""
    parts = re.split(r"\s+[—–]\s+", title, maxsplit=1)
    if len(parts) == 2:
        head, tail = parts[0].strip(), parts[1].strip()
        if (
            len(head) >= 6
            and re.search(r"(\d+\s*명|추첨|기프티콘|상품권|커피|쿠폰|경품|세트|패키지)", tail)
            and not re.search(r"(이벤트|event)\s*0?\d", tail, re.I)
        ):
            return head
    return title


def title_tokens(title: str) -> set[str]:
    text = unicodedata.normalize("NFKC", title or "").lower()
    text = re.split(r"\s+[—–]\s+", text)[0]
    tokens = re.findall(r"[0-9a-z가-힣]+", text)
    stop = {"이벤트", "event", "안내", "공지", "진행", "참여", "하면", "and", "the"}
    return {t for t in tokens if len(t) >= 2 and t not in stop}


CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩"


def event_numbers(title: str) -> set[int]:
    """'이벤트 01', ① 같은 회차 표시(같은 캠페인 URL의 다른 코너를 구분)."""
    nums: set[int] = set()
    for m in re.finditer(r"(?:이벤트|event)\s*0?(\d+)", title or "", re.I):
        nums.add(int(m.group(1)))
    for ch in title or "":
        if ch in CIRCLED:
            nums.add(CIRCLED.index(ch) + 1)
    return nums


# ---------------------------------------------------------------------------
# 파생 필드 추정 (로그인 여부 · SNS · 10초 컷 · 고액 경품)
# ---------------------------------------------------------------------------

SNS_KW_RE = re.compile(
    r"(인스타|인스타그램|SNS|팔로우|좋아요|댓글|구독|친구\s*추가|친구\s*태그|태그하고|"
    r"소문내|공유하고|카톡\s*채널|카카오톡\s*채널|채널\s*친구|인증샷|릴스|쇼츠|스레드|"
    r"X\s*게시물|트위터)",
    re.I,
)

SNS_HOSTS = (
    "instagram.com",
    "youtu.be",
    "youtube.com",
    "x.com",
    "twitter.com",
    "facebook.com",
    "tiktok.com",
    "pf.kakao.com",
)

QUICK_KW_RE = re.compile(
    r"(OX|오엑스|초성|낱말|십자말|가로세로|숨은\s*글자|4행시|삼행시|오행시|능력고사|"
    r"타입\s*테스트|타입테스트|퍼즐|한\s*문항|1문항|1분\s*컷|1분컷|알짜|스탬프)",
    re.I,
)

HIGH_VALUE_KW_RE = re.compile(
    r"(치킨|BBQ|BHC|교촌|굽네|도미노|피자|맘스터치|케이크|골드바|순금|금\s*[0-9.]+\s*g|"
    r"아이폰|갤럭시|에어팟|스마트워치|워치|닌텐도|스위치|맥북|노트북|태블릿|아이패드|"
    r"스탠바이미|오즈모|다이슨|에어랩|안마의자|자동차|항공권|숙박|호텔|리조트|마사지기|"
    r"프로젝터|청소기|헤드폰|스피커|아웃백|CGV|영화관람권|문화상품권|신세계|백화점|"
    r"해피콘|배달의민족|배민)",
    re.I,
)

AMOUNT_WON_RE = re.compile(r"(\d{1,3}(?:,\d{3})+|\d+)\s*원")
AMOUNT_MAN_RE = re.compile(r"(\d+(?:\.\d+)?)\s*만\s*(?:원|포인트|p\b|캐시)", re.I)

# 출석체크형 상시 이벤트 · 리퍼럴/추천인 유도 · 민감 개인정보 과다 요구 문구 제외
LOW_QUALITY_EVENT_RE = re.compile(
    r"(출석\s*체크|출첵|매일\s*출석|연속\s*출석|주간\s*출석|개근\s*출석|"
    r"추천인|초대\s*코드|초대코드|레퍼럴|referral|친구\s*초대|추천\s*코드|가입\s*코드|"
    r"주민등록번호|주민번호|계좌번호|카드\s*번호|비밀번호|\bOTP\b|신분증|여권번호|운전면허)",
    re.I,
)
# 안전하지 않은 http 링크·단축 URL·익명 초대 링크 등 개인정보 수집 우려가 있는 응모 링크
SUSPICIOUS_EVENT_URL_RE = re.compile(
    r"(^http://|bit\.ly|tinyurl\.com|t\.co/|me2\.do|url\.kr|vo\.la|linktr\.ee|beacons\.ai|"
    r"open\.kakao\.com|t\.me/|discord\.gg)",
    re.I,
)


def is_low_quality_event(rec: dict) -> bool:
    """출석체크 상시 이벤트·리퍼럴 유도·민감 정보 요구·불분명한 링크를 걸러낸다."""
    blob = " ".join(str(rec.get(k) or "") for k in ("title", "prize", "note", "answer"))
    if LOW_QUALITY_EVENT_RE.search(blob):
        return True
    url = str(rec.get("url") or "").strip()
    if url and SUSPICIOUS_EVENT_URL_RE.search(url):
        return True
    return False


def detect_sns(title: str, prize: str, url: str, extra: str = "") -> bool:
    host = urlsplit(url if re.match(r"^https?://", url or "") else "https://" + (url or "")).netloc.lower()
    if any(h in host for h in SNS_HOSTS):
        return True
    blob = " ".join([title or "", prize or "", extra or ""])
    return bool(SNS_KW_RE.search(blob))


def detect_quick(title: str, category: str = "", tags: list[str] | None = None) -> bool:
    tags = tags or []
    if any(t in tags for t in ("1분컷", "2분컷", "3분컷", "OX퀴즈", "초성퀴즈", "가로세로퀴즈", "알짜", "투표", "퀴즈")):
        return True
    if category in ("quiz", "vote"):
        return True
    return bool(QUICK_KW_RE.search(title or ""))


def max_prize_amount(prize: str, title: str = "") -> int:
    blob = f"{prize or ''} {title or ''}"
    best = 0
    for m in AMOUNT_WON_RE.finditer(blob):
        try:
            best = max(best, int(m.group(1).replace(",", "")))
        except ValueError:
            pass
    for m in AMOUNT_MAN_RE.finditer(blob):
        try:
            best = max(best, int(round(float(m.group(1)) * 10000)))
        except ValueError:
            pass
    return best


def detect_high_value(prize: str, title: str = "") -> bool:
    if max_prize_amount(prize, title) >= 10000:
        return True
    return bool(HIGH_VALUE_KW_RE.search(f"{prize or ''} {title or ''}"))


# ---------------------------------------------------------------------------
# 소스별 수집기 — 모두 공통 레코드(dict) 리스트를 돌려준다.
# 공통 키: source, source_id, title, org, prize, deadline, time, announce, url,
#          noLogin(True/False/None), sns, quick, answer, category, tags, note
# ---------------------------------------------------------------------------

def _rec(**kwargs) -> dict:
    base = {
        "source": "",
        "source_id": "",
        "title": "",
        "org": "",
        "prize": "",
        "deadline": "",
        "time": "",
        "announce": "",
        "url": "",
        "noLogin": None,
        "sns": None,
        "quick": None,
        "answer": "",
        "category": "event",
        "tags": [],
        "note": "",
    }
    base.update(kwargs)
    return base


def collect_utilpick() -> list[dict]:
    url = SOURCE_META["utilpick"]["endpoint"]
    data = json.loads(http_get(url))
    events = data.get("events") or []
    out: list[dict] = []
    for e in events:
        if e.get("status") and e.get("status") != "active":
            continue
        if e.get("expired"):
            continue
        deadline_kst = clean_text(e.get("deadline_kst") or "")
        deadline = extract_date(deadline_kst)
        if not deadline and e.get("deadline_at"):
            # ISO UTC → KST 날짜로 변환
            try:
                dt = datetime.fromisoformat(str(e["deadline_at"]).replace("Z", "+00:00")).astimezone(KST)
                deadline = dt.date().isoformat()
            except ValueError:
                deadline = ""
        dtime = ""
        tm = re.search(r"(\d{1,2}):(\d{2})", deadline_kst[10:]) if len(deadline_kst) > 10 else None
        if tm:
            dtime = f"{int(tm.group(1)):02d}:{tm.group(2)}"

        category = (e.get("category") or "other").strip().lower()
        title = clean_text(e.get("title"))
        if category == "other":
            if "공모" in title:
                category = "contest"
            elif "출석" in title:
                category = "apptech"
            elif "체험" in title:
                category = "trial"
            else:
                category = "event"

        out.append(
            _rec(
                source="utilpick",
                source_id=clean_text(e.get("slug")),
                title=title,
                org=clean_text(e.get("organizer")),
                prize=clean_text(e.get("prize")),
                deadline=deadline,
                time=dtime,
                announce=extract_date(clean_text(e.get("announcement_at"))),
                url=clean_text(e.get("url")),
                noLogin=not bool(e.get("auth_required", False)),
                category=category,
                note=clean_text(e.get("source_note")),
            )
        )
    return out


def _parse_yeok_events_js(text: str) -> list[dict]:
    m = re.search(r"window\.EVENTS\s*=\s*(\[.*?\])\s*;", text, re.S)
    if not m:
        m = re.search(r"(\[\s*\{.*\}\s*\])", text, re.S)
    if not m:
        raise ValueError("events.js 에서 EVENTS 배열을 찾지 못했습니다")
    return json.loads(m.group(1))


def _parse_yeok_detail_html(page: str) -> dict[str, dict]:
    """상세 카드에서 참여 조건(로그인 여부)·발표일을 보강한다."""
    details: dict[str, dict] = {}
    for m in re.finditer(r'<article\b([^>]*\bev-card\b[^>]*)>(.*?)</article>', page, re.S):
        attrs, body = m.group(1), m.group(2)
        idm = re.search(r'data-id="([^"]+)"', attrs)
        if not idm:
            continue
        ev_id = idm.group(1)
        conds_m = re.search(r'<ul class="ev-conds">(.*?)</ul>', body, re.S)
        conds = strip_tags(conds_m.group(1)) if conds_m else ""
        note_m = re.search(r'<p class="ev-note">(.*?)</p>', body, re.S)
        note = strip_tags(note_m.group(1)) if note_m else ""
        announce = ""
        meta_m = re.search(r"<dt>\s*발표\s*</dt>\s*<dd>(.*?)</dd>", body, re.S)
        if meta_m:
            dd = strip_tags(meta_m.group(1))
            if "미정" not in dd and "개별" not in dd:
                announce = extract_date(dd)
        details[ev_id] = {"conds": conds, "note": note, "announce": announce}
    return details


def _infer_nologin_text(text: str) -> bool | None:
    if not text:
        return None
    t = clean_text(text)
    if re.search(r"로그인[^.\n]{0,12}없", t) or "로그인 불필요" in t or "로그인 필요 없" in t:
        return True
    if re.search(r"회원가입[^.\n]{0,12}없", t) or "가입 없이" in t or "가입 불필요" in t:
        return True
    if re.search(r"로그인\s*(?:이\s*)?필요", t) or re.search(r"로그인\s*후", t):
        return False
    if re.search(r"회원가입\s*후", t) or re.search(r"본인인증\s*(?:이\s*)?필요", t):
        return False
    return None


def collect_yeokdaega() -> list[dict]:
    base = SOURCE_META["yeokdaega"]["endpoint"]
    try:
        js_text = http_get(base)
    except Exception:
        page = http_get(SOURCE_META["yeokdaega"]["page"])
        m = re.search(r'src="(/data/events\.js[^"]*)"', page)
        if not m:
            raise
        js_text = http_get("https://yeokdaega.pages.dev" + htmllib.unescape(m.group(1)))

    events = _parse_yeok_events_js(js_text)

    details: dict[str, dict] = {}
    try:
        details = _parse_yeok_detail_html(http_get(SOURCE_META["yeokdaega"]["page"]))
    except Exception as exc:  # noqa: BLE001 - 상세 페이지 보강은 실패해도 계속
        print(f"  [warn] yeokdaega 상세 페이지 보강 실패: {exc}", file=sys.stderr)

    out: list[dict] = []
    for e in events:
        ev_id = clean_text(e.get("id"))
        etype = clean_text(e.get("type")).lower()
        title = clean_text(e.get("title"))
        prize = clean_text(e.get("prize"))
        # 제목 끝 '— 투썸 아메리카노 100명' 에서 인원이 있으면 경품 문구에 보강
        tail = ""
        parts = re.split(r"\s+[—–]\s+", title, maxsplit=1)
        if len(parts) == 2 and prize and ("명" in parts[1]) and ("명" not in prize):
            tail = parts[1].strip()
            prize = f"{prize} — {tail}"

        category = {
            "survey": "survey",
            "quiz": "quiz",
            "apptech": "apptech",
            "coupon": "coupon",
            "trial": "trial",
        }.get(etype, "event")

        detail = details.get(ev_id, {})
        cond_text = " ".join(x for x in (detail.get("conds"), detail.get("note")) if x)
        no_login = _infer_nologin_text(cond_text)
        url = clean_text(e.get("url"))
        if etype == "apptech":
            no_login = False
        if no_login is None and any(h in url for h in SNS_HOSTS):
            no_login = False

        out.append(
            _rec(
                source="yeokdaega",
                source_id=ev_id,
                title=title,
                org=clean_text(e.get("host")),
                prize=prize,
                deadline=extract_date(clean_text(e.get("end"))),
                announce=detail.get("announce", ""),
                url=url,
                noLogin=no_login,
                category=category,
                note=detail.get("note", ""),
            )
        )
    return out


def _parse_lalatap_llms(text: str) -> list[dict]:
    items: list[dict] = []
    blocks = re.split(r"\n(?=### )", text)
    for block in blocks:
        if not block.lstrip().startswith("### "):
            continue
        lines = block.strip().splitlines()
        header = lines[0][4:].strip()
        if " — " in header:
            org, title = header.split(" — ", 1)
        elif " - " in header:
            org, title = header.split(" - ", 1)
        else:
            org, title = "", header
        prize = deadline = url = ev_id = needs = ""
        for line in lines[1:]:
            line = line.strip()
            if line.startswith("- 경품:"):
                prize = line.split(":", 1)[1].strip()
            elif line.startswith("- 마감:"):
                deadline = extract_date(line)
            elif line.startswith("- 응모:"):
                url = line.split(":", 1)[1].strip()
            elif line.startswith("- id:"):
                ev_id = line.split(":", 1)[1].strip()
            elif line.startswith("- 필요한 것:"):
                needs = line.split(":", 1)[1].strip()
            elif line.startswith("- 참고:"):
                needs = (needs + " " + line.split(":", 1)[1].strip()).strip()
        items.append(
            {
                "id": ev_id,
                "org": org.strip(),
                "title": title.strip(),
                "prize": prize,
                "deadline": deadline,
                "url": url,
                "needs": needs,
            }
        )
    return items


def collect_lalatap() -> list[dict]:
    events = None
    try:
        data = json.loads(http_get(SOURCE_META["lalatap"]["endpoint"]))
        events = data.get("events") or []
    except Exception:  # noqa: BLE001 - ai.json 실패 시 llms.txt 로 폴백
        llms = http_get("https://event.lalatap.kr/llms.txt")
        events = _parse_lalatap_llms(llms)

    out: list[dict] = []
    for e in events:
        title = clean_text(e.get("title"))
        prize = clean_text(e.get("prize"))
        winners = clean_text(e.get("winners"))
        if winners:
            prize = f"{prize} / {winners}".strip(" /")
        needs = clean_text(e.get("needs") or e.get("note") or "")
        no_login: bool | None = None
        if needs:
            if re.search(r"로그인\s*필요", needs) and "필요할 수" not in needs and "필요 없" not in needs:
                no_login = False
            elif re.search(r"로그인\s*(?:없이|불필요)", needs):
                no_login = True
        if "퀴즈" in title or "퀴즈" in prize:
            category = "quiz"
        elif "투표" in title:
            category = "vote"
        elif "설문" in title or "조사" in title:
            category = "survey"
        else:
            category = "event"
        out.append(
            _rec(
                source="lalatap",
                source_id=clean_text(e.get("id")),
                title=title,
                org=clean_text(e.get("org")),
                prize=prize,
                deadline=extract_date(clean_text(e.get("deadline"))),
                url=clean_text(e.get("url")),
                noLogin=no_login,
                category=category,
                note=needs,
            )
        )
    return out


def collect_nalmada() -> list[dict]:
    page = http_get(SOURCE_META["nalmada"]["endpoint"])
    cards = re.findall(r"<li>\s*<article[^>]*>(.*?)</article>\s*</li>", page, re.S)
    if not cards:
        cards = re.findall(r"<article[^>]*>(.*?)</article>", page, re.S)

    out: list[dict] = []
    for card in cards:
        tm = re.search(r"<h2[^>]*>(.*?)</h2>", card, re.S)
        if not tm:
            continue
        title = strip_tags(tm.group(1))
        meta_m = re.search(r'<p class="meta">(.*?)</p>', card, re.S)
        meta = strip_tags(meta_m.group(1)) if meta_m else ""
        org = meta.split("·")[0].strip() if meta else ""

        dm = re.search(
            r"마감\s*(20\d{2})\.\s*(\d{1,2})\.\s*(\d{1,2})\.?\s*(?:(오전|오후)\s*(\d{1,2}):(\d{2}))?",
            meta,
        )
        deadline = ""
        dtime = ""
        if dm:
            deadline = f"{int(dm.group(1)):04d}-{int(dm.group(2)):02d}-{int(dm.group(3)):02d}"
            dtime = parse_kr_time(dm.group(4), dm.group(5), dm.group(6))
        am = re.search(r"발표\s*(20\d{2})\.\s*(\d{1,2})\.\s*(\d{1,2})", meta)
        announce = f"{int(am.group(1)):04d}-{int(am.group(2)):02d}-{int(am.group(3)):02d}" if am else ""

        prize_m = re.search(r'<p class="reward">(.*?)</p>', card, re.S)
        prize = strip_tags(prize_m.group(1)) if prize_m else ""
        prize = re.sub(r"^경품·시상\s*:?\s*", "", prize).strip()

        tip_m = re.search(r'<p class="tip">(.*?)</p>', card, re.S)
        tip = strip_tags(tip_m.group(1)) if tip_m else ""
        tip = re.sub(r"^특이사항\s*:?\s*", "", tip).strip()

        ans_m = re.search(r'<p class="answer"[^>]*>(.*?)</p>', card, re.S)
        answer = strip_tags(ans_m.group(1)) if ans_m else ""
        answer = re.sub(r"^확인된\s*정답\s*:?\s*", "", answer).strip()

        href_m = re.search(r'<a[^>]+href="([^"]+)"', card)
        url = htmllib.unescape(href_m.group(1)).strip() if href_m else ""

        tags = re.findall(r'<span class="(?:tag|badge)">#?([^<]+)</span>', card)
        tags = [t.strip() for t in tags]
        badge = ""
        bm = re.search(r'<span class="badge">#?([^<]+)</span>', card)
        if bm:
            badge = bm.group(1).strip()

        cat_map = {
            "설문": "survey",
            "퀴즈": "quiz",
            "OX퀴즈": "quiz",
            "초성퀴즈": "quiz",
            "가로세로퀴즈": "quiz",
            "투표": "vote",
            "이벤트": "event",
        }
        category = cat_map.get(badge, "event")
        if "퀴즈" in tags and category == "event":
            category = "quiz"
        if "투표" in tags and category == "event":
            category = "vote"
        if "설문" in tags and category == "event":
            category = "survey"

        no_login: bool | None = None
        if "무로그인" in tags:
            no_login = True
        elif "SNS팔로우" in tags:
            no_login = False

        out.append(
            _rec(
                source="nalmada",
                source_id="",
                title=title,
                org=org,
                prize=prize,
                deadline=deadline,
                time=dtime,
                announce=announce,
                url=url,
                noLogin=no_login,
                answer=answer,
                category=category,
                tags=tags,
                note=tip,
            )
        )
    return out


def load_seed() -> list[dict]:
    if not SEED_PATH.exists():
        return []
    data = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    rows = data.get("events") if isinstance(data, dict) else data
    out: list[dict] = []
    for e in rows or []:
        out.append(
            _rec(
                source="seed",
                source_id=clean_text(e.get("id")),
                title=clean_text(e.get("title")),
                org=clean_text(e.get("org")),
                prize=clean_text(e.get("prize")),
                deadline=extract_date(e.get("deadline") or ""),
                time=clean_text(e.get("time")),
                announce=extract_date(e.get("announce") or ""),
                url=clean_text(e.get("url")),
                noLogin=e.get("noLogin"),
                sns=e.get("sns"),
                quick=e.get("quick"),
                answer=clean_text(e.get("answer")),
                category=clean_text(e.get("category")) or "event",
                tags=[],
                note=clean_text(e.get("note")),
            )
        )
    return out


# ---------------------------------------------------------------------------
# 정규화 · 중복 제거 · 병합
# ---------------------------------------------------------------------------

def finalize_record(rec: dict) -> dict:
    """파생 필드(제목 정리, SNS/10초 컷/로그인 여부)를 채운다."""
    r = dict(rec)
    title = clean_display_title(r["title"])
    r["title"] = title
    r["org"] = clean_text(r.get("org"))
    r["prize"] = normalize_prize_display(fix_spelling(clean_text(r.get("prize")))) or "경품 정보는 공식 페이지 참고"
    if r.get("answer"):
        r["answer"] = fix_spelling(clean_text(r["answer"]))
    r["url"] = clean_text(r.get("url"))
    r["deadline"] = extract_date(r.get("deadline") or "")
    r["announce"] = extract_date(r.get("announce") or "")
    r["time"] = (r.get("time") or "").strip()[:5]

    sns = r.get("sns")
    if sns is None:
        sns = detect_sns(title, r["prize"], r["url"], r.get("note") or "")
    r["sns"] = bool(sns)

    quick = r.get("quick")
    if quick is None:
        quick = detect_quick(title, r.get("category") or "", r.get("tags"))
    r["quick"] = bool(quick)

    no_login = r.get("noLogin")
    if no_login is None:
        guessed = _infer_nologin_text(r.get("note") or "")
        if guessed is not None:
            no_login = guessed
        elif r["sns"] and any(h in r["url"] for h in SNS_HOSTS):
            no_login = False
        elif (r.get("category") or "") == "apptech":
            no_login = False
        else:
            no_login = True
    if r["sns"] and any(h in r["url"] for h in ("instagram.com", "pf.kakao.com")):
        no_login = False
    r["noLogin"] = bool(no_login)
    return r


def title_similarity(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def org_similarity(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if len(min(a, b, key=len)) >= 3 and (a in b or b in a):
        return 0.85
    return difflib.SequenceMatcher(None, a, b).ratio()


def _is_root_url(norm_url: str) -> bool:
    # 호스트만 있거나 첫 경로가 1단계인 일반 홈페이지는 URL만으로 같은 이벤트라 보지 않는다.
    parts = urlsplit("https://" + norm_url)
    path = parts.path.strip("/")
    return path == "" or path in ("events", "event", "index.html")


class Cluster:
    __slots__ = ("records", "titles", "orgs", "urls", "raw_titles", "sigs")

    def __init__(self, rec: dict):
        self.records: list[dict] = []
        self.titles: list[str] = []
        self.orgs: list[str] = []
        self.urls: set[str] = set()
        self.raw_titles: list[str] = []
        self.sigs: set[tuple] = set()
        self.add(rec)

    def add(self, rec: dict) -> None:
        self.records.append(rec)
        nt = normalize_title(rec["title"])
        if nt:
            self.titles.append(nt)
        no = normalize_org(rec["org"])
        if no:
            self.orgs.append(no)
        nu = normalize_url(rec["url"])
        if nu and not _is_root_url(nu):
            self.urls.add(nu)
        sig = dedupe_signature(rec)
        if sig:
            self.sigs.add(sig)
        self.raw_titles.append(rec["title"])


def same_event(cluster: Cluster, rec: dict) -> float:
    """같은 이벤트면 양수 점수(클수록 확실), 아니면 0."""
    nt = normalize_title(rec["title"])
    if not nt:
        return 0.0
    no = normalize_org(rec["org"])
    nu = normalize_url(rec["url"])
    rec_nums = event_numbers(rec["title"])
    if not cluster.titles:
        return 0.0

    # 같은 캠페인의 다른 회차(이벤트 01/02, ①②③)는 합치지 않는다.
    for raw in cluster.raw_titles:
        cnums = event_numbers(raw)
        if rec_nums and cnums and rec_nums.isdisjoint(cnums):
            return 0.0

    best_sim = 0.0
    best_org = 0.0
    for ct, co in zip(cluster.titles, [normalize_org(r["org"]) for r in cluster.records]):
        sim = title_similarity(nt, ct)
        if sim > best_sim:
            best_sim = sim
        if no and co:
            best_org = max(best_org, org_similarity(no, co))

    # 1) 같은 응모 링크 + 제목이 어느 정도 비슷
    if nu and not _is_root_url(nu) and nu in cluster.urls and best_sim >= 0.30:
        return 0.55 + best_sim

    # 2) 제목이 사실상 같은 경우
    if best_sim >= 0.90:
        return 0.70 + best_sim * 0.2

    # 3) 제목 유사 + 기관 유사 (0.80 은 'KCA 국정과제' vs 'KCA 혁신과제' 같은 오탐이 생겨 0.82 로 둔다)
    if best_sim >= 0.82 and best_org >= 0.45:
        return 0.60 + best_sim * 0.2

    # 4) 짧은 제목이 긴 제목에 포함 + 기관 유사 (예: "2026 나만의 전시 어워즈" vs "국립현대미술관 2026 나만의 전시 어워즈")
    short, long_ = (nt, max(cluster.titles, key=len)) if len(nt) <= max(len(x) for x in cluster.titles) else (max(cluster.titles, key=len), nt)
    if len(short) >= 8 and short in long_ and (best_org >= 0.45 or best_sim >= 0.70):
        return 0.60 + best_sim * 0.1

    # 5) 토큰 겹침이 높고 제목·기관이 모두 비슷
    toks_a, toks_b = title_tokens(rec["title"]), title_tokens(cluster.raw_titles[0])
    if toks_a and toks_b:
        jac = len(toks_a & toks_b) / len(toks_a | toks_b)
        if jac >= 0.62 and best_sim >= 0.55 and best_org >= 0.45:
            return 0.55 + jac * 0.2

    # 6) 제목만 다르고 (주최 기관, 마감일, 경품 금액·인원) 조합이 같은 중복
    #    예: '국가유산돌봄 SNS 만족도조사 EVENT' ↔ 'SNS 만족도 설문하고 교촌치킨 챙기자'
    #        (둘 다 국가유산돌봄 · 2026-12-22 · 교촌치킨 반마리 15명)
    rsig = dedupe_signature(rec)
    if rsig and rsig in cluster.sigs:
        return 0.75

    return 0.0


def cluster_records(records: list[dict]) -> list[Cluster]:
    clusters: list[Cluster] = []
    for rec in records:
        matched: list[tuple[float, int]] = []
        for idx, cl in enumerate(clusters):
            score = same_event(cl, rec)
            if score > 0:
                matched.append((score, idx))
        if not matched:
            clusters.append(Cluster(rec))
            continue
        matched.sort(reverse=True)
        target = clusters[matched[0][1]]
        target.add(rec)
        # 여러 클러스터에 동시에 걸리면(전이 중복) 하나로 합친다.
        merged_idx = sorted((idx for _, idx in matched[1:]), reverse=True)
        for idx in merged_idx:
            other = clusters[idx]
            for r in other.records:
                target.add(r)
            del clusters[idx]
    return clusters


def _first_by_priority(items: list[tuple[str, str]], default: str = "") -> str:
    by_src: dict[str, str] = {}
    for src, val in items:
        val = (val or "").strip()
        if val and src not in by_src:
            by_src[src] = val
    for src in PRIORITY:
        if src in by_src:
            return by_src[src]
    return default


def _most_common(values: list[str], fallback: str = "") -> str:
    values = [v for v in values if v]
    if not values:
        return fallback
    return Counter(values).most_common(1)[0][0]


def build_event(cluster: Cluster) -> dict:
    recs = sorted(cluster.records, key=lambda r: PRIORITY.index(r["source"]) if r["source"] in PRIORITY else 99)

    title = _first_by_priority([(r["source"], r["title"]) for r in recs])
    org = _first_by_priority([(r["source"], r["org"]) for r in recs])
    prize = _first_by_priority([(r["source"], r["prize"]) for r in recs])
    url = _first_by_priority([(r["source"], r["url"]) for r in recs])
    answer = _first_by_priority([(r["source"], r["answer"]) for r in recs])

    # 마감일: 여러 소스가 다르면 가장 많이 나온 값을, 동률이면 우선순위 높은 값을 쓴다.
    deadlines = [r["deadline"] for r in recs if r["deadline"]]
    deadline = ""
    if deadlines:
        counts = Counter(deadlines)
        top = counts.most_common()
        best_count = top[0][1]
        tied = {d for d, c in top if c == best_count}
        for r in recs:
            if r["deadline"] in tied:
                deadline = r["deadline"]
                break
        deadline = deadline or top[0][0]
    time_str = _first_by_priority([(r["source"], r.get("time") or "") for r in recs])
    if time_str == "23:59":
        # 대부분의 폼 마감이 23:59 라서 표시가 과해지지 않게 빈 값으로 둔다.
        time_str = ""
    announce = _first_by_priority([(r["source"], r["announce"]) for r in recs])

    # 불리언: 값이 정해진 소스를 우선순위대로. 없으면 휴리스틱.
    no_login = None
    for r in recs:
        if r.get("noLogin") is not None:
            no_login = bool(r["noLogin"])
            break
    sns = any(bool(r.get("sns")) for r in recs) if any(r.get("sns") is not None for r in recs) else None
    quick = any(bool(r.get("quick")) for r in recs) if any(r.get("quick") is not None for r in recs) else None

    category = _first_by_priority([(r["source"], r.get("category") or "") for r in recs], "event")
    if category in ("", "other"):
        category = "event"

    merged = _rec(
        source=recs[0]["source"],
        title=title,
        org=org,
        prize=prize,
        deadline=deadline,
        time=time_str,
        announce=announce,
        url=url,
        noLogin=no_login,
        sns=sns,
        quick=quick,
        answer=answer,
        category=category,
        note=_first_by_priority([(r["source"], r.get("note") or "") for r in recs]),
    )
    final = finalize_record(merged)

    # 고액 경품은 최종 경품·제목 문구로 판정한다.
    final["highValue"] = bool(detect_high_value(final["prize"], final["title"]))
    # '10초 컷'은 퀴즈·투표이거나 짧은 참여 키워드가 있을 때
    final["quick"] = bool(final["quick"] or detect_quick(final["title"], category))

    # 안정적인 id: 제목 키 기반 해시(매일 같은 이벤트면 같은 id)
    key = normalize_title(final["title"]) or normalize_url(final["url"]) or final["title"]
    final["id"] = "ev-" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:10]

    sources = sorted({r["source"] for r in recs}, key=lambda s: PRIORITY.index(s) if s in PRIORITY else 99)
    final["sources"] = sources
    final["categoryLabel"] = CATEGORY_LABELS.get(final["category"], "이벤트")

    # 내부 전용 필드 정리
    final.pop("tags", None)
    final.pop("note", None)
    return final


def dedupe_ids(events: list[dict]) -> None:
    seen: Counter[str] = Counter()
    for ev in events:
        base = ev["id"]
        seen[base] += 1
        if seen[base] > 1:
            ev["id"] = f"{base}-{seen[base]}"


# ---------------------------------------------------------------------------
# 메인
# ---------------------------------------------------------------------------

COLLECTORS = [
    ("utilpick", collect_utilpick),
    ("yeokdaega", collect_yeokdaega),
    ("lalatap", collect_lalatap),
    ("nalmada", collect_nalmada),
]


def load_previous_events(path: Path) -> list[dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        events = data.get("events") if isinstance(data, dict) else data
        return events if isinstance(events, list) else []
    except Exception:  # noqa: BLE001
        return []


def collect_all(today: str, verbose: bool = True) -> dict:
    raw: list[dict] = []
    source_stats: list[dict] = []
    failed: set[str] = set()

    for name, fn in COLLECTORS:
        started = time.time()
        try:
            records = fn()
            for r in records:
                raw.append(finalize_record(r))
            ok = True
            err = ""
        except Exception as exc:  # noqa: BLE001
            records = []
            ok = False
            err = str(exc)
            failed.add(name)
        source_stats.append(
            {
                "name": name,
                "label": SOURCE_META[name]["label"],
                "url": SOURCE_META[name]["page"],
                "fetched": len(records),
                "ok": ok,
                "error": err,
                "seconds": round(time.time() - started, 2),
            }
        )
        if verbose:
            state = "ok" if ok else f"FAILED ({err})"
            print(f"[source] {name:10s} {len(records):4d}건  {state}")

    # 시드
    seed_records = [finalize_record(r) for r in load_seed()]
    raw.extend(seed_records)
    source_stats.append(
        {
            "name": "seed",
            "label": SOURCE_META["seed"]["label"],
            "url": "",
            "fetched": len(seed_records),
            "ok": True,
            "error": "",
            "seconds": 0.0,
        }
    )
    if verbose:
        print(f"[source] {'seed':10s} {len(seed_records):4d}건  ok")

    # 날짜 필터 (마감일 >= 오늘, KST 기준) + 저품질·홍보성 이벤트 제외
    dated = [r for r in raw if (r.get("deadline") or "") >= today]
    alive = [r for r in dated if not is_low_quality_event(r)]
    if verbose and len(dated) - len(alive):
        print(f"[filter] 저품질·홍보성·의심 링크 이벤트 {len(dated) - len(alive)}건 제외")

    # 직전 data/events.json — 실패 소스 대체 + 신규 이벤트 첫 수집일(first_seen) 추적에 함께 쓴다.
    prev_events = load_previous_events(OUTPUT_OVERRIDE or DEFAULT_OUTPUT)
    prev_generated_date = ""
    try:
        _prev_raw = json.loads((OUTPUT_OVERRIDE or DEFAULT_OUTPUT).read_text(encoding="utf-8"))
        if isinstance(_prev_raw, dict):
            prev_generated_date = str(_prev_raw.get("generated_at") or "")[:10]
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", prev_generated_date):
                prev_generated_date = ""
            if not prev_generated_date and str(_prev_raw.get("today") or ""):
                prev_generated_date = str(_prev_raw.get("today"))[:10]
    except Exception:  # noqa: BLE001
        prev_generated_date = ""

    # 실패한 소스가 있으면 직전 data/events.json 의 해당 소스 이벤트를 임시 유지한다.
    stale_events: list[dict] = []
    if failed:
        for ev in prev_events:
            if ev.get("source") in failed and (ev.get("deadline") or "") >= today:
                stale_events.append(ev)
        if verbose and stale_events:
            print(f"[warn] 실패 소스({', '.join(sorted(failed))})의 이전 데이터 {len(stale_events)}건을 유지합니다.")

    for r in alive:
        r["_today_ok"] = True

    clusters = cluster_records(alive)
    events = [build_event(cl) for cl in clusters]
    dedupe_ids(events)

    # 이전 데이터로 메운 이벤트 병합(같은 id·같은 제목 제외)
    known_titles = {normalize_title(e["title"]) for e in events}
    for ev in stale_events:
        if ev.get("id") and ev["id"] not in {e["id"] for e in events} and normalize_title(ev.get("title", "")) not in known_titles:
            ev = dict(ev)
            ev["stale"] = True
            events.append(ev)

    # ── 최종 안전 점검 ──────────────────────────────────────────────
    valid_categories = set(CATEGORY_LABELS)
    cleaned: list[dict] = []
    for ev in events:
        if not ev.get("title") or not ev.get("deadline") or not ev.get("url"):
            continue
        if not ev["url"].startswith(("http://", "https://")):
            continue
        if ev.get("category") not in valid_categories:
            ev["category"] = "event"
            ev["categoryLabel"] = CATEGORY_LABELS["event"]
        cleaned.append(ev)

    # first_seen: 직전 데이터에 있던 이벤트는 그 값을 유지하고, 없으면 직전 수집일(없으면 오늘)로 채운다.
    # → 오늘 새로 들어온 이벤트만 first_seen == today 가 되어 프론트의 NEW 배지가 정확해진다.
    prev_by_id = {str(ev.get("id")): ev for ev in prev_events if isinstance(ev, dict) and ev.get("id")}
    for ev in cleaned:
        pe = prev_by_id.get(str(ev.get("id")))
        fs = str((pe or {}).get("first_seen") or "")[:10]
        if re.match(r"^\d{4}-\d{2}-\d{2}$", fs):
            ev["first_seen"] = fs
        elif pe:
            ev["first_seen"] = prev_generated_date or today
        else:
            ev["first_seen"] = today

    cleaned.sort(
        key=lambda e: (
            e["deadline"],
            e.get("time") or "23:59",
            not e.get("highValue", False),
            e["title"],
        )
    )

    counts = {
        "noLogin": sum(1 for e in cleaned if e.get("noLogin")),
        "sns": sum(1 for e in cleaned if e.get("sns")),
        "quick": sum(1 for e in cleaned if e.get("quick")),
        "highValue": sum(1 for e in cleaned if e.get("highValue")),
        "withAnswer": sum(1 for e in cleaned if e.get("answer")),
        "newToday": sum(1 for e in cleaned if e.get("first_seen") == today),
    }

    final_sources = [
        {"name": s["name"], "label": s["label"], "url": s["url"], "fetched": s["fetched"], "ok": s["ok"], "error": s["error"]}
        if not s["ok"]
        else {"name": s["name"], "label": s["label"], "url": s["url"], "fetched": s["fetched"], "ok": s["ok"]}
        for s in source_stats
    ]

    return {
        "generated_at": datetime.now(KST).isoformat(timespec="seconds"),
        "today": today,
        "count": len(cleaned),
        "counts": counts,
        "sources": final_sources,
        "events": cleaned,
    }


OUTPUT_OVERRIDE: Path | None = None


def main(argv: list[str] | None = None) -> int:
    global OUTPUT_OVERRIDE
    parser = argparse.ArgumentParser(description="쌀먹 캘린더 이벤트 수집기")
    parser.add_argument("--today", default="", help="기준일 YYYY-MM-DD (기본: 오늘 KST)")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="출력 JSON 경로")
    parser.add_argument("--min-count", type=int, default=1, help="이 건수 미만이면 실패(기본 1)")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    today = args.today or datetime.now(KST).date().isoformat()
    extract_date(today)  # 형식 검증
    output = Path(args.output).resolve()
    OUTPUT_OVERRIDE = output

    verbose = not args.quiet
    if verbose:
        print(f"쌀먹 캘린더 수집 시작 · 기준일 {today} (KST)")

    result = collect_all(today, verbose=verbose)

    output.parent.mkdir(parents=True, exist_ok=True)
    tmp = output.with_suffix(output.suffix + ".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(output)

    if verbose:
        c = result["counts"]
        print(
            f"[done] {result['count']}건 저장 → {output}\n"
            f"       로그인X {c['noLogin']} · 인스타·SNS {c['sns']} · 10초컷 {c['quick']} · "
            f"고액 {c['highValue']} · 정답 {c['withAnswer']}"
        )

    if result["count"] < args.min_count:
        print(f"[error] 수집 건수 {result['count']} < 최소 {args.min_count}", file=sys.stderr)
        return 1
    _maybe_collect_hotdeals(verbose)
    return 0


def _maybe_collect_hotdeals(verbose: bool = True) -> None:
    """GitHub Actions 안전장치: 워크플로에 핫딜 수집 단계가 아직 없으면 여기서 이어 실행한다.

    `.github/workflows/update-events.yml`이 `collect_hotdeals.py` 단계를 포함하도록
    바뀌면(템플릿: scripts/update-events.workflow.yml) 이 함수는 아무 것도 하지 않는다.
    로컬 실행(`GITHUB_ACTIONS` 아님)에서는 동작하지 않는다.
    """
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    workflow = Path(__file__).resolve().parent.parent / ".github" / "workflows" / "update-events.yml"
    try:
        if workflow.is_file() and "collect_hotdeals" in workflow.read_text(encoding="utf-8"):
            return
    except Exception:  # noqa: BLE001
        pass
    try:
        import collect_hotdeals  # 같은 scripts/ 폴더
    except Exception as e:  # noqa: BLE001
        print(f"[hotdeals] 건너뜀(모듈 로드 실패): {e!r}", file=sys.stderr)
        return
    try:
        if verbose:
            print("[hotdeals] 워크플로에 핫딜 단계가 없어 collect_events.py에서 이어서 수집합니다.")
        collect_hotdeals.main([])  # 기존 data/hotdeals.json과 합쳐 갱신 · 실패 시 예외는 아래에서 흡수
    except SystemExit as e:
        if e.code not in (0, None):
            print(f"[hotdeals] 비정상 종료({e.code}) — 기존 data/hotdeals.json 유지", file=sys.stderr)
    except Exception as e:  # noqa: BLE001
        print(f"[hotdeals] 실패 — 기존 data/hotdeals.json 유지: {e!r}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
