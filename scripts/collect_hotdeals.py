#!/usr/bin/env python3
"""쌀먹 캘린더 — 오늘의 핫딜 수집기 (arca.live / clien.net / dealbada.com).

표준 라이브러리만으로 동작하며(GitHub Actions 호환), Pillow가 설치되어 있으면
썸네일을 300px JPEG로 정사각 크롭·압축해 `data/img/<deal_id>.jpg`로 저장한다.
Pillow가 없으면 원본 소형 썸네일을 그대로 저장한다(.jpg/.webp/.png).

- 여러 페이지를 수집해 arca.live 초핫딜(mode=best)·최신글, clien.net 알뜰구매,
  dealbada.com 국내(deal_domestic)·해외(deal_oversea) 핫딜을 모은다.
- 기존 `data/hotdeals.json`과 합쳐(누적) 7일이 지난 딜·품절/종료 딜은 거른다.
- 점수가 높은 딜이 앞(스포트라이트)에 오도록 정렬한다.
- arca.live 상세 페이지에서 원본 구매 링크(original_url)를 가져오고,
  목록 썸네일(1시간 서명 URL)은 즉시 내려받아 로컬에 저장한다.

사용:
    python3 scripts/collect_hotdeals.py
    python3 scripts/collect_hotdeals.py --no-images --arca-new-pages 2   # 빠른 점검
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import html as H
import io
import json
import re
import sys
import time
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib import error as urlerror
from urllib import request as urlrequest

KST = timezone(timedelta(hours=9))
UA = "Mozilla/5.0 (compatible; SsalmeokCalendarBot/1.0; +https://todayssal.pages.dev/)"
ROOT = Path(__file__).resolve().parent.parent
MAX_AGE_HOURS = 168          # 7일
IMG_SIZE = 300               # 저장 썸네일 한 변(px)
IMG_QUALITY = 82
DETAIL_MAX_AGE_HOURS = 72    # 원본 링크 조회 기록 재사용 기간

# ── HTTP ────────────────────────────────────────────────────────────────

def http_get(url, timeout=25, accept=None):
    req = urlrequest.Request(url, headers={
        "User-Agent": UA,
        "Accept": accept or "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.5",
        "Accept-Encoding": "gzip, deflate",
        "Connection": "close",
    })
    t0 = time.time()
    try:
        with urlrequest.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            status = resp.status
            final = resp.geturl()
    except urlerror.HTTPError as e:
        try:
            raw = e.read()
        except Exception:
            raw = b""
        status = e.code
        final = url
    if raw[:2] == b"\x1f\x8b":
        try:
            raw = gzip.decompress(raw)
        except Exception:
            pass
    elif raw[:1] == b"\x78":
        try:
            raw = zlib.decompress(raw)
        except Exception:
            pass
    return {"url": url, "final": final, "status": status, "bytes": len(raw),
            "sec": round(time.time() - t0, 2), "raw": raw,
            "text": raw.decode("utf-8", errors="replace")}


def http_get_retry(url, timeout=30, accept=None, tries=2):
    last = None
    for i in range(tries):
        try:
            r = http_get(url, timeout=timeout, accept=accept)
            if r["status"] == 200 or i == tries - 1:
                return r
        except Exception as e:  # noqa: BLE001
            last = e
        time.sleep(1.5)
    if last:
        raise last
    return r  # noqa: F821


def http_get_bytes(url, timeout=25):
    r = http_get(url, timeout=timeout, accept="image/avif,image/webp,image/apng,image/*,*/*;q=0.8")
    if r["status"] != 200 or not r["raw"]:
        raise RuntimeError(f"image HTTP {r['status']}")
    return r["raw"]


# ── 파서 (원문 HTML → 원시 딜) ─────────────────────────────────────────

def clean(s):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def won(s):
    m = re.search(r"([\d,]+)\s*원", s or "")
    return int(m.group(1).replace(",", "")) if m else None


def split_title_store_price(title):
    """클리앙·딜바다 제목 '[쇼핑몰] 상품명 (12,345원/무료)' 에서 쇼핑몰·가격 추출."""
    t = title.strip()
    store = None
    m = re.match(r"^[\[\(]([^\]\)]{1,24})[\]\)]\s*", t)
    if m:
        store = m.group(1).strip()
        t = t[m.end():].strip()
    if t.startswith("[끌올]"):
        t = t[4:].strip()
        m2 = re.match(r"^[\[\(]([^\]\)]{1,24})[\]\)]\s*", t)
        if m2 and not store:
            store = m2.group(1).strip()
    pm = re.search(r"\(([^()]*\d[\d,]*\s*원[^()]*)\)\s*$", title)
    price_text = pm.group(1).strip() if pm else None
    price = won(price_text or title)
    delivery = None
    if price_text:
        for tok in price_text.split("/"):
            tok = tok.strip()
            if "원" in tok and not re.search(r"\d[\d,]*\s*원", tok):
                delivery = tok
        if "무배" in price_text or "무료" in price_text or "무료배송" in price_text:
            delivery = delivery or "무료"
    return store, price, price_text, delivery


def parse_clien_views(s):
    s = (s or "").strip().replace(",", "")
    m = re.match(r"([\d.]+)\s*([kKmM])", s)
    if m:
        n = float(m.group(1))
        return int(n * (1000 if m.group(2).lower() == "k" else 1_000_000))
    return int(s) if s.isdigit() else None


def parse_arca(text, kind):
    out = []
    for r in re.split(r'<div class="vrow hybrid">', text)[1:]:
        r = r.split('<div class="vrow hybrid">')[0]
        m_title = re.search(r'class="title hybrid-title" href="([^"]+)">(.*?)</a>', r, re.S)
        if not m_title:
            continue
        href = H.unescape(m_title.group(1))
        url = ("https://arca.live" + href) if href.startswith("/") else href
        m_id = re.search(r"/b/hotdeal/(\d+)", url)
        if m_id:
            url = "https://arca.live/b/hotdeal/" + m_id.group(1)
        th = m_title.group(2)
        m_store = re.search(r'class="deal-store">([^<]+)<', r)
        m_cat = re.search(r'category=([^"]+)">([^<]+)<', r)
        cm = re.search(r'class="comment-count">\[(\d+)\]', th)
        title = clean(re.sub(r'<span class="info">.*', '', th, flags=re.S))
        m_price = re.search(r'class="deal-price">([^<]+)<', r)
        m_deliv = re.search(r'class="deal-delivery">([^<]+)<', r)
        m_time = re.search(r'<time datetime="([^"]+)"', r)
        m_view = re.search(r'class="vcol col-view">([^<]*)<', r)
        m_rate = re.search(r'class="vcol col-rate[^"]*">([^<]*)<', r)
        m_thumb = re.search(r'class="title preview-image"[^>]*>\s*<div class="vrow-preview">\s*<img src="([^"]+)"', r, re.S)
        thumb = None
        if m_thumb:
            thumb = H.unescape(m_thumb.group(1))
            if thumb.startswith("//"):
                thumb = "https:" + thumb
        posted = None
        if m_time:
            try:
                posted = datetime.fromisoformat(m_time.group(1).replace("Z", "+00:00")).astimezone(KST)
            except Exception:
                posted = None
        out.append({
            "source": "arca", "feed": kind, "raw_title": title,
            "thumb": thumb,
            "thumb_large": (thumb.replace("&type=list", "") if thumb else None),
            "store": clean(m_store.group(1)) if m_store else None,
            "category": m_cat.group(2) if m_cat else None,
            "price_text": clean(m_price.group(1)) if m_price else None,
            "price_krw": won(m_price.group(1)) if m_price else None,
            "delivery": clean(m_deliv.group(1)) if m_deliv else None,
            "url": url, "comments": int(cm.group(1)) if cm else 0,
            "upvotes": int(m_rate.group(1)) if m_rate and m_rate.group(1).strip().isdigit() else 0,
            "views": int(m_view.group(1).strip()) if m_view and m_view.group(1).strip().isdigit() else None,
            "fire": "deal_channel_fire.svg" in th,
            "posted_at": posted.isoformat() if posted else None,
            "sold_out": False,
        })
    return out


def parse_clien(text):
    out = []
    for r in re.split(r'<div class="list_item symph_row jirum', text)[1:]:
        r = r.split('<div class="list_item symph_row jirum')[0]
        m_link = re.search(r'<a href="(/service/board/jirum/\d+)[^"]*"[^>]*data-role="list-title-text"', r)
        m_sub = re.search(r'<span class="list_subject"[^>]*title="([^"]*)"', r)
        if not m_link or not m_sub:
            continue
        m_cm = re.search(r'data-comment-count=(\d+)', r)
        m_like = re.search(r'data-role="list-like-count"[^>]*>(.*?)</(?:em|span)>', r, re.S)
        likes = 0
        if m_like:
            mm = re.search(r'(\d+)', clean(m_like.group(1)))
            likes = int(mm.group(1)) if mm else 0
        m_hit = re.search(r'class="hit">([^<]+)<', r)
        m_time = re.search(r'<span class="timestamp">([^<]+)</span>', r)
        m_cat = re.search(r'class="icon_keyword[^"]*">([^<]+)<', r)
        m_sold = re.search(r'class="icon_info">([^<]+)<', r)
        title = clean(m_sub.group(1))
        store, price, price_text, delivery = split_title_store_price(title)
        m_thumb = re.search(r'class="list_thumbnail"[^>]*>\s*<img src="([^"]+)"', r, re.S)
        thumb = H.unescape(m_thumb.group(1)) if m_thumb else None
        if thumb and "jirum_noimage" in thumb:
            thumb = None
        posted = None
        if m_time:
            try:
                posted = datetime.strptime(m_time.group(1).strip(), "%Y-%m-%d %H:%M:%S").replace(tzinfo=KST)
            except Exception:
                posted = None
        out.append({
            "source": "clien", "feed": "jirum", "raw_title": title, "thumb": thumb, "thumb_large": None,
            "store": store, "category": clean(m_cat.group(1)) if m_cat else None,
            "price_text": price_text, "price_krw": price, "delivery": delivery,
            "url": "https://www.clien.net" + m_link.group(1),
            "comments": int(m_cm.group(1)) if m_cm else 0, "upvotes": likes,
            "views": parse_clien_views(m_hit.group(1)) if m_hit else None, "fire": False,
            "posted_at": posted.isoformat() if posted else None,
            "sold_out": bool(m_sold and "품절" in m_sold.group(1)),
        })
    return out


def parse_dealbada(text, board="deal_domestic"):
    out = []
    now = datetime.now(KST)
    for r in re.findall(r'<tr class="[^"]*">.*?</tr>', text, flags=re.S):
        if "td_subject" not in r:
            continue
        m_link = re.search(r'<a href="([^"]*bo_table=' + board + r'&amp;wr_id=\d+[^"]*)"\s*>', r)
        m_sub = re.search(r'<td class="td_subject">\s*.*?<a[^>]*>(.*?)</a>', r, re.S)
        if not m_link or not m_sub:
            continue
        title = clean(m_sub.group(1))
        if "핫딜 게시판 이용안내" in title or "이용안내" in title:
            continue
        m_cat = re.search(r'class="bo_cate_link">([^<]+)<', r)
        m_date = re.search(r'class="td_date">([^<]*)<', r)
        nums = re.findall(r'<td class="td_num">\s*([\d,]+)', r)
        m_votes = re.search(r'class="td_num_g"[^>]*>(.*?)</td>', r, re.S)
        up = down = 0
        if m_votes:
            vv = re.findall(r'>(\d+)<', m_votes.group(1))
            if len(vv) >= 2:
                up, down = int(vv[0]), int(vv[1])
            elif len(vv) == 1:
                up = int(vv[0])
        d = (m_date.group(1).strip() if m_date else "")
        posted = None
        if re.match(r"^\d{2}:\d{2}$", d):
            hh, mm = d.split(":")
            posted = now.replace(hour=int(hh), minute=int(mm), second=0, microsecond=0)
            if posted > now:
                posted -= timedelta(days=1)
        elif re.match(r"^\d{2}-\d{2}$", d):
            mo, dd = map(int, d.split("-"))
            posted = now.replace(month=mo, day=dd, hour=12, minute=0, second=0, microsecond=0)
            if posted > now:
                posted = posted.replace(year=posted.year - 1)
        m_thumb = re.search(r"<td class=\"td_img\">.*?<img src='([^']+)'", r, re.S)
        thumb = m_thumb.group(1) if m_thumb else None
        if thumb:
            if thumb.startswith("//"):
                thumb = "https:" + thumb
            elif thumb.startswith("http://"):
                thumb = "https://" + thumb[len("http://"):]
        store, price, price_text, delivery = split_title_store_price(title)
        href = H.unescape(m_link.group(1))
        url = ("https:" + href) if href.startswith("//") else href
        url = re.sub(r"&page=\d+", "", url)  # 페이지별 ?page 파라미터는 같은 글이므로 제거
        out.append({
            "source": "dealbada", "feed": board, "raw_title": title, "thumb": thumb, "thumb_large": None,
            "store": store, "category": m_cat.group(1).strip() if m_cat else None,
            "price_text": price_text, "price_krw": price, "delivery": delivery,
            "url": url, "comments": None, "upvotes": up, "downvotes": down,
            "views": int(nums[-1].replace(",", "")) if nums else None, "fire": False,
            "posted_at": posted.isoformat() if posted else None,
            "sold_out": False,
        })
    return out


# ── 진짜 핫딜 판별 ─────────────────────────────────────────────────────

AD_PAT = re.compile(r"(정보\s*안내|할인\s*코드|쿠폰\s*모음|체험단|협찬|제휴|바이럴|상품\s*홍보|제휴\s*링크|파트너스)")
END_PAT = re.compile(r"(품절|판매\s*종료|종료됨|절판|종료\s*\]|\[종료)")
FREE_RE = re.compile(r"(?<![\d,])(?:0|1|100)\s*원|공짜|무료\s*체험|무료배포|무료나눔|체험가")


def evaluate(d, now, window_hours=MAX_AGE_HOURS):
    """프로토타입 검증 규칙(REPORT.md §6). 나이 기준만 48h → 7일(window_hours)로 확장."""
    reasons = []
    posted = datetime.fromisoformat(d["posted_at"]) if d.get("posted_at") else None
    age_h = round((now - posted).total_seconds() / 3600, 1) if posted else None
    d["age_hours"] = age_h
    title = d.get("raw_title") or ""
    is_ad = bool(AD_PAT.search(title)) or d.get("category") == "바이럴🤬"
    if d["source"] == "clien" and d.get("category") == "이벤트정보":
        is_ad = True  # 앱 무료/리딤·게임 무료 — '핫딜'이 아니라 이벤트 정보
    ended = bool(d.get("sold_out")) or bool(END_PAT.search(title))
    d["is_ad"] = is_ad
    d["is_ended"] = ended
    up = d.get("upvotes") or 0
    cm = d.get("comments") or 0
    vw = d.get("views") or 0
    score = 3 * min(up, 50) + 0.5 * min(cm, 100) + min(vw, 20000) / 1000 + (3 if d.get("fire") else 0)
    d["score"] = round(score, 1)
    ok = True
    if is_ad:
        ok = False
        reasons.append("광고/이벤트 정보")
    if ended:
        ok = False
        reasons.append("품절/종료")
    if age_h is None:
        ok = False
        reasons.append("작성시각 없음")
    elif age_h > window_hours:
        ok = False
        reasons.append(f"{window_hours}시간 초과")
    if not d.get("price_krw"):
        ok = False
        reasons.append("가격 없음(0원/정보글)")
    if d["source"] == "arca":
        if not (up >= 5 or d.get("fire") or cm >= 15):
            ok = False
            reasons.append("추천 5·댓글 15 미만")
        if cm < 3:
            ok = False
            reasons.append("댓글 3 미만")
    elif d["source"] == "clien":
        if not (up >= 3 or cm >= 5):
            ok = False
            reasons.append("추천 3·댓글 5 미만")
    elif d["source"] == "dealbada":
        if vw < 500:
            ok = False
            reasons.append("조회 500 미만")
    d["genuine"] = ok
    d["reject_reasons"] = reasons
    return d


def arca_detail(url):
    r = http_get(url)
    if r["status"] != 200:
        return None
    t = r["text"]

    def field(label):
        m = re.search(r'<td class="displayName">\s*<span>\s*' + label + r'\s*</span>.*?<td>\s*(.*?)</td>', t, re.S)
        return clean(m.group(1)) if m else None

    link_m = re.search(r'<td class="displayName">\s*<span>\s*링크\s*</span>.*?<a href="([^"]+)"', t, re.S)
    link = H.unescape(link_m.group(1)) if link_m else None
    if link and link.startswith("https://unsafelink.com/"):
        link = link[len("https://unsafelink.com/"):]
    if link:
        link = H.unescape(link).strip()
    # 상대경로·arca 내부 경고 페이지·비(http) 링크는 원본 구매 링크로 쓰지 않는다.
    if link and (not re.match(r"^https?://", link, re.I) or "unsafe-internal-urls" in link
                 or re.search(r"^https?://(www\.|m\.)?arca\.live", link, re.I)):
        link = None
    return {"original_url": link, "detail_store": field("쇼핑몰"), "detail_price": field("가격"),
            "detail_delivery": field("배송비"), "detail_name": field("상품명")}


# ── 정규화: 쇼핑몰명 · 제목 · 카테고리 ────────────────────────────────

STORE_ALIASES = {
    "쿠창": "쿠팡", "쿠팡닷컴": "쿠팡", "coupang": "쿠팡",
    "네이버쇼핑": "네이버", "네이버": "네이버", "스마트스토어": "네이버", "브랜드스토어": "네이버",
    "네이버페이": "네이버", "네이버플러스": "네이버", "naver": "네이버",
    "지마켓": "지마켓", "g마켓": "지마켓", "G마켓": "지마켓", "gmarket": "지마켓",
    "11번가": "11번가", "11st": "11번가", "위메프": "위메프", "티몬": "티몬", "옥션": "옥션",
    "알리": "알리익스프레스", "알리익스프레스": "알리익스프레스", "aliexpress": "알리익스프레스",
    "테무": "테무", "temu": "테무", "아마존": "아마존", "amazon": "아마존",
    "큐텐": "큐텐", "qoo10": "큐텐", "쉬인": "쉬인", "shein": "쉬인",
    "무신사": "무신사", "올리브영": "올리브영", "다이소": "다이소", "이마트": "이마트",
    "롯데마트": "롯데마트", "컬리": "컬리", "마켓컬리": "컬리", "ssg": "SSG", "쓱닷컴": "SSG",
    "하이마트": "하이마트", "롯데하이마트": "롯데하이마트", "전자랜드": "전자랜드",
    "스팀": "스팀", "steam": "스팀", "맥도날드": "맥도날드", "맥도날드 앱": "맥도날드",
    "배달의민족": "배달의민족", "요기요": "요기요", "쿠팡이츠": "쿠팡이츠",
    "오늘의집": "오늘의집", "abcmart": "ABC마트", "abc마트": "ABC마트", "ABC마트": "ABC마트",
    "토스쇼핑": "토스쇼핑", "인터파크": "인터파크", "교보문고": "교보문고", "예스24": "예스24",
    "쿠팡플레이": "쿠팡플레이", "지그재그": "지그재그", "에이블리": "에이블리",
}

STORE_INFER = [
    ("알리익스프레스", ("알리익스프레스", "알리")), ("테무", ("테무",)), ("아마존", ("아마존",)),
    ("쿠팡", ("쿠팡", "로켓배송", "로켓특가")), ("네이버", ("네이버",)), ("지마켓", ("지마켓", "G마켓")),
    ("11번가", ("11번가",)), ("위메프", ("위메프",)), ("티몬", ("티몬",)), ("무신사", ("무신사",)),
    ("올리브영", ("올리브영",)), ("다이소", ("다이소",)), ("이마트", ("이마트",)), ("컬리", ("컬리",)),
    ("스팀", ("스팀", "steam")), ("SSG", ("SSG", "쓱")), ("롯데온", ("롯데온",)), ("하이마트", ("하이마트",)),
]


def norm_store(raw_store, title):
    s = clean(raw_store or "")
    if s:
        key = s.strip()
        if key in STORE_ALIASES:
            return STORE_ALIASES[key]
        low = key.lower().replace(" ", "")
        for k, v in STORE_ALIASES.items():
            if k.lower().replace(" ", "") == low:
                return v
    t = title or ""
    for name, keys in STORE_INFER:
        if any(k.lower() in t.lower() for k in keys):
            return name
    return s or None


def clean_title(raw_title, store):
    t = clean(raw_title or "")
    # `[끌올]` 접두사 제거
    if t.startswith("[끌올]"):
        t = t[4:].strip()
    # 끝의 `(12,345원/무료)` 가격 꼬리 제거 (클리앙·딜바다)
    t = re.sub(r"\s*\(([^()]*\d[\d,]*\s*원[^()]*)\)\s*$", "", t).strip()
    # 앞의 `[쇼핑몰]` / `쇼핑몰)` / `[쿠팡]` 등 매장 접두사 제거
    m = re.match(r"^[\[\(]([^\]\)]{1,20})[\]\)]\s*", t)
    if m and (not store or m.group(1).strip().lower() in (store.lower(),) or m.group(1).strip() in STORE_ALIASES
              or STORE_ALIASES.get(m.group(1).strip()) == store):
        t = t[m.end():].strip()
    m = re.match(r"^([가-힣A-Za-z0-9]{1,12})\)\s+", t)
    if m and store and (m.group(1) == store or STORE_ALIASES.get(m.group(1)) == store
                        or m.group(1) in ("쿠팡", "쿠창", "네이버", "알리", "지마켓", "G마켓")):
        t = t[m.end():].strip()
    return re.sub(r"\s+", " ", t).strip() or clean(raw_title or "")


def shipping_text(delivery):
    d = clean(delivery or "")
    if not d:
        return ""
    if "무료" in d or "무배" in d:
        return "무료배송"
    m = re.search(r"([\d,]+)\s*원", d)
    if m:
        return "배송비 " + m.group(1) + "원"
    return d


OVERSEAS_RE = re.compile(r"(알리익스프레스|알리|테무|아마존|큐텐|쉬인|타오바오|1688|아이허브|iherb|aliexpress|temu|amazon|qoo10|shein)", re.I)
OVERSEAS_HOST_RE = re.compile(r"(aliexpress\.|temu\.|amazon\.|qoo10\.|shein\.|taobao\.|1688\.|iherb\.)", re.I)

KW = {
    "food": ["커피", "음료", "콜라", "사이다", "생수", "우유", "두유", "라면", "과자", "치킨", "피자", "버거",
             "햄버거", "빵", "베이커리", "케이크", "초콜릿", "초코", "아이스크림", "빙수", "밀키트", "소고기",
             "돼지고기", "삼겹살", "한돈", "한우", "등심", "계란", "달걀", "대란", "김치", "햇반", "참치", "스팸",
             "오뚜기", "농심", "비비고", "파스타", "스파게티", "소스", "견과", "아몬드", "스타벅스", "투썸",
             "메가커피", "빽다방", "컴포즈", "배달의민족", "식품", "간식", "맥주", "소주", "막걸리", "와인",
             "위스키", "젤리", "사탕", "어묵", "만두", "떡볶이", "두부", "홍삼", "비타민", "유산균", "프로틴",
             "단백질", "올리브유", "참기름", "간장", "고추장", "된장", "닭강정", "훈제", "베이컨", "치즈", "버터",
             "요거트", "요구르트", "주스", "탄산", "에너지드링크", "아메리카노", "라떼", "쿠키", "도넛",
             "샌드위치", "김밥", "초밥", "육회", "목살", "닭가슴살", "영양제", "마그네슘", "오메가3", "콜라겐",
             "샐러드", "국수", "우동", "짜장", "갈비", "불고기", "과일", "감귤", "디저트", "포카칩", "스낵",
             "시리얼", "식용유", "미역", "멸치", "버섯", "반찬", "조미김", "음료수", "생맥", "닭갈비", "교촌",
             "비비큐", "bhc", "빙그레", "롯데웰푸드", "해태", "크라운", "오리온", "매일우유", "서울우유", "남양",
             "동원", "청정원", "해찬들", "백설", "큐원", "간편식", "도시락", "컵밥", "핫도그", "육수", "정육",
             "수산", "건어물", "견과류", "티백", "녹차", "홍차", "헛개", "숙취", "고기", "케이준", "너겟",
             "핫윙", "치즈볼", "떡", "한과", "약과", "전통주", "청", "잼", "꿀", "시럽", "두쫀쿠", "약국"],
    "digital": ["모니터", "노트북", "컴퓨터", "키보드", "마우스", "스피커", "이어폰", "헤드폰", "헤드셋", "애플",
                "아이폰", "아이패드", "에어팟", "맥북", "워치", "갤럭시", "삼성", "샤오미", "충전기", "케이블",
                "보조배터리", "배터리", "ssd", "hdd", "usb", "메모리", "외장하드", "라우터", "공유기", "tv",
                "텔레비전", "빔프로젝터", "프로젝터", "냉장고", "세탁기", "건조기", "에어컨", "청소기", "가습기",
                "공기청정기", "전자레인지", "전자렌지", "밥솥", "커피머신", "블렌더", "믹서기", "토스터",
                "에어프라이어", "인덕션", "전기포트", "정수기", "식기세척기", "그래픽카드", "cpu", "rtx", "gtx",
                "라데온", "라이젠", "인텔", "램", "콘솔", "플레이스테이션", "플스", "닌텐도", "스위치", "스팀",
                "게임", "스마트워치", "밴드", "카메라", "렌즈", "드론", "셋톱박스", "태블릿", "스마트폰",
                "휴대폰", "폰케이스", "마우스패드", "허브", "멀티탭", "어댑터", "리모컨", "전자제품", "가전",
                "pc", "사운드바", "웹캠", "마이크", "스캐너", "프린터", "복합기", "잉크", "토너", "가민",
                "샤오신", "레노버", "로지텍", "앤커", "iptime", "한성컴퓨터", "완본체", "글카", "본체", "쿨러",
                "수랭", "nas", "미니pc", "스마트글라스", "vr", "메타퀘스트", "무선충전", "젠더", "카드리더",
                "태블릿pc", "휴대용선풍기", "선풍기", "제습기", "가스레인지", "오븐", "광파오븐", "전기밥솥",
                "핸드폰", "스마트기기", "태양광", "충전", "파워뱅크", "ssd외장", "공유"],
    "living": ["휴지", "화장지", "물티슈", "세제", "섬유유연제", "샴푸", "린스", "바디워시", "치약", "칫솔",
               "비누", "핸드워시", "주방세제", "락스", "청소", "걸레", "수세미", "봉투", "쓰레기봉투", "건전지",
               "전구", "커튼", "이불", "베개", "매트", "수건", "타월", "우산", "양산", "기저귀", "분유", "젖병",
               "유모차", "아기", "키즈", "유아", "육아", "장난감", "레고", "텀블러", "물병", "도시락통", "주방",
               "식기", "후라이팬", "프라이팬", "냄비", "도마", "수납", "정리함", "옷걸이", "빨래", "세탁볼",
               "마스크", "반려동물", "사료", "고양이", "강아지", "펫", "방향제", "디퓨저", "양초", "생활용품",
               "주방용품", "욕실", "샤워", "물걸레", "밀대", "빗자루", "제습", "탈취", "건조대", "바구니",
               "화분", "텐트", "캠핑", "등산", "침낭", "매트리스", "침대", "보온병", "아이스박스", "쿨러백",
               "계량", "주전자", "머그컵", "접시", "그릇", "수저", "젓가락", "행주", "키친타월", "호일",
               "위생", "면도", "가위", "테이프", "접착", "공구", "드라이버", "문구", "노트", "다이어리",
               "스티커", "선물포장", "리본", "파우치", "주방가전", "수납장", "서랍", "행거", "신발장",
               "소파", "책상", "의자", "스툴", "조명", "무드등", "스탠드", "선물", "컵", "텀블", "보틀",
               "칫솔모", "구강", "가글", "제모", "손톱", "필터", "호흡기", "마스크팩" ],
    "fashion": ["의류", "옷", "자켓", "재킷", "후드", "티셔츠", "맨투맨", "셔츠", "니트", "가디건", "코트",
                "패딩", "다운", "바지", "팬츠", "청바지", "데님", "스커트", "원피스", "드레스", "신발",
                "운동화", "스니커즈", "부츠", "슬리퍼", "샌들", "가방", "백팩", "크로스백", "지갑", "시계",
                "모자", "캡모자", "버킷햇", "벨트", "속옷", "브라", "팬티", "양말", "스타킹", "수영복",
                "래시가드", "무신사", "유니클로", "자라", "나이키", "아디다스", "뉴발란스", "컨버스", "아식스",
                "푸마", "리복", "크록스", "mlb", "폴로", "챔피언", "스파오", "탑텐", "abc마트", "화장품", "뷰티",
                "스킨", "토너", "로션", "에센스", "세럼", "앰플", "크림", "시트마스크", "마스크팩", "립",
                "립스틱", "틴트", "쿠션", "파운데이션", "아이섀도", "섀도우", "선크림", "선스틱", "자외선차단",
                "향수", "헤어", "드라이기", "고데기", "네일", "왁싱", "화장", "메이크업", "올리브영", "아누아",
                "라운드랩", "닥터지", "설화수", "이니스프리", "에뛰드", "미샤", "더페이스샵", "키스미", "페리페라",
                "클리오", "웨이크메이크", "컬러그램", "토리든", "코스알엑스", "조선미녀", "달바", "리쥬란",
                "마녀공장", "넘버즈인", "식물나라", "해피바스", "도브", "니베아", "폰즈", "비오레", "페리오",
                "2080", "죽염", "렌즈", "선글라스", "주얼리", "목걸이", "귀걸이", "반지", "팔찌", "스카프",
                "머플러", "장갑", "향", "코트", "트렌치", "블라우스", "트레이닝", "조거", "레깅스", "요가복",
                "란제리", "잠옷", "파자마", "브래지어", "언더웨어", "운동복", "등산복", "골프웨어", "아우터",
                "슈즈", "로퍼", "힐", "웨지", "클로그", "선캡", "비니", "헤어밴드", "헤어핀", "선글", "아이웨어"],
}
KW["living"] = [k for k in KW["living"] if k != "마스크팩"]  # 화장품과 중복 제거

CAT_RAW_HINT = {
    "식품": "food", "식품/건강": "food", "건강/식품": "food", "농수산물": "food", "주류": "food",
    "전자제품": "digital", "pc/하드웨어": "digital", "디지털": "digital", "가전": "digital",
    "sw/게임": "digital", "게임": "digital", "카메라/음향": "digital", "휴대폰/통신": "digital",
    "생활용품": "living", "생활/주방": "living", "주방용품": "living", "육아/출산": "living",
    "유아동": "living", "반려동물": "living", "문구/오피스": "living", "가구/인테리어": "living",
    "등산/캠핑": "living", "스포츠/레저": "living", "기타": "",
    "의류/잡화": "fashion", "의류": "fashion", "화장품": "fashion", "뷰티/미용": "fashion",
    "패션/잡화": "fashion", "잡화": "fashion", "명품": "fashion",
    "상품권/쿠폰": "", "서적": "", "도서": "", "임박": "", "무료": "",
}
CAT_KEYS = ("won100", "food", "living", "digital", "fashion", "overseas")


def classify_deal(store, title, url, raw_cat, feed, price, original_url=None):
    """7개 카테고리 중 하나로 분류 — 해외직구·알리 > 100원·무료체감 > 키워드 점수(+원문 카테고리 힌트)."""
    text = f"{store or ''} {title or ''}"
    low = text.lower()
    if feed == "deal_oversea" or OVERSEAS_RE.search(store or "") or (store or "") in ("알리익스프레스", "테무", "아마존", "큐텐", "쉬인"):
        return "overseas"
    if original_url and OVERSEAS_HOST_RE.search(original_url):
        return "overseas"
    if url and OVERSEAS_HOST_RE.search(url):
        return "overseas"
    if price is not None and price <= 2000:
        return "won100"
    if FREE_RE.search(title or ""):
        return "won100"
    hint = ""
    if raw_cat:
        hint = CAT_RAW_HINT.get(raw_cat.strip().lower(), "") or CAT_RAW_HINT.get(raw_cat.strip(), "")
    scores = {"food": 0, "living": 0, "digital": 0, "fashion": 0}
    for cat, words in KW.items():
        s = 0
        for w in words:
            if w.lower() in low:
                s += 1
        scores[cat] = s
    if hint:
        scores[hint] += 2
    best = max(scores.values())
    if best == 0:
        return hint or "living"
    # 동점 시 우선순위: 힌트 → 식품 → 디지털 → 생활 → 패션
    order = [hint] if hint else []
    order += [c for c in ("food", "digital", "living", "fashion") if c not in order]
    for c in order:
        if scores[c] == best:
            return c
    return "living"


# ── 썸네일 ─────────────────────────────────────────────────────────────

try:  # Pillow 있으면 300px JPEG로 정사각 크롭 · 압축
    from PIL import Image, ImageOps  # type: ignore
    HAS_PIL = True
except Exception:  # noqa: BLE001
    Image = None  # type: ignore
    ImageOps = None  # type: ignore
    HAS_PIL = False


def make_thumb_jpeg(raw):
    """세로로 긴 쇼핑몰 스크린샷은 '상단 정사각'을 잘라 상품이 잘 보이게 한다."""
    im = Image.open(io.BytesIO(raw))
    im = ImageOps.exif_transpose(im)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, mask=im.split()[-1])
        im = bg
    elif im.mode != "RGB":
        im = im.convert("RGB")
    w, h = im.size
    if w <= 0 or h <= 0:
        raise ValueError("empty image")
    if h > w:
        im = im.crop((0, 0, w, w))
    elif w > h:
        left = (w - h) // 2
        im = im.crop((left, 0, left + h, h))
    if im.size[0] > IMG_SIZE:
        im = im.resize((IMG_SIZE, IMG_SIZE), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=IMG_QUALITY, optimize=True, progressive=True)
    return buf.getvalue()


def sniff_ext(raw):
    if raw[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return ".webp"
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    return ".jpg"


def thumb_urls_for(d):
    """(고화질 썸네일 URL, 저화질 대체 URL) — 소스별로 알려진 규칙 사용."""
    src = d.get("source")
    thumb = d.get("thumb")
    large = d.get("thumb_large")
    if src == "dealbada" and thumb and "cdn.dealbada.com/data/" in thumb:
        small = "https://cdn.dealbada.com/restapi/image/resizeForce/200/200/" + thumb.split("cdn.dealbada.com/", 1)[1]
        return large or thumb, small
    if src == "arca":
        return large or thumb, thumb
    return large or thumb, thumb


def save_thumbnail(d, img_dir):
    """딜 썸네일을 data/img/<id>.jpg 로 저장하고 상대경로를 돌려준다. 실패 시 None."""
    img_dir.mkdir(parents=True, exist_ok=True)
    big, small = thumb_urls_for(d)
    # 기존 파일이 있으면 그대로 사용
    for ext in (".jpg", ".webp", ".png"):
        p = img_dir / (d["id"] + ext)
        if p.is_file() and p.stat().st_size > 0:
            return "data/img/" + p.name
    urls = [big, small] if HAS_PIL else [small, big]
    raw = None
    for u in urls:
        if not u:
            continue
        try:
            raw = http_get_bytes(u)
            if raw:
                break
        except Exception:  # noqa: BLE001
            raw = None
    if not raw:
        return None
    if HAS_PIL:
        try:
            jpeg = make_thumb_jpeg(raw)
            p = img_dir / (d["id"] + ".jpg")
            p.write_bytes(jpeg)
            return "data/img/" + p.name
        except Exception:  # noqa: BLE001
            pass  # Pillow 실패 → 원본 그대로 저장
    ext = sniff_ext(raw)
    p = img_dir / (d["id"] + ext)
    p.write_bytes(raw)
    return "data/img/" + p.name


# ── 메인 수집 ──────────────────────────────────────────────────────────

def deal_id(url):
    return "hd-" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:10]


def build_feeds(args):
    feeds = []
    for p in range(1, args.arca_best_pages + 1):
        feeds.append(("arca", "best", "https://arca.live/b/hotdeal?mode=best" + (f"&p={p}" if p > 1 else ""), p))
    for p in range(1, args.arca_new_pages + 1):
        feeds.append(("arca", "new", "https://arca.live/b/hotdeal" + (f"?p={p}" if p > 1 else ""), p))
    for p in range(1, args.clien_pages + 1):
        # clien robots.txt: Disallow /*?* → 쿼리 없는 1페이지 URL만 사용
        feeds.append(("clien", "jirum", "https://www.clien.net/service/board/jirum" + (f"/{p}" if p > 1 else ""), p))
    for p in range(1, args.dealbada_pages + 1):
        feeds.append(("dealbada", "deal_domestic",
                      "https://www.dealbada.com/bbs/board.php?bo_table=deal_domestic" + (f"&page={p}" if p > 1 else ""), p))
    for p in range(1, args.oversea_pages + 1):
        feeds.append(("dealbada", "deal_oversea",
                      "https://www.dealbada.com/bbs/board.php?bo_table=deal_oversea" + (f"&page={p}" if p > 1 else ""), p))
    return feeds


def main(argv=None):
    ap = argparse.ArgumentParser(description="쌀먹 캘린더 오늘의 핫딜 수집기")
    ap.add_argument("--out", default=str(ROOT / "data" / "hotdeals.json"))
    ap.add_argument("--img-dir", default=str(ROOT / "data" / "img"))
    ap.add_argument("--window-hours", type=int, default=MAX_AGE_HOURS)
    ap.add_argument("--arca-best-pages", type=int, default=6)
    ap.add_argument("--arca-new-pages", type=int, default=8)
    ap.add_argument("--clien-pages", type=int, default=1)
    ap.add_argument("--dealbada-pages", type=int, default=5)
    ap.add_argument("--oversea-pages", type=int, default=2)
    ap.add_argument("--detail-limit", type=int, default=150)
    ap.add_argument("--delay", type=float, default=1.0)
    ap.add_argument("--no-images", action="store_true")
    ap.add_argument("--no-detail", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    now = datetime.now(KST)
    out_path = Path(args.out)
    img_dir = Path(args.img_dir)
    existing = {"deals": []}
    if out_path.is_file():
        try:
            existing = json.loads(out_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            existing = {"deals": []}
    ex_by_id = {d["id"]: d for d in existing.get("deals", []) if isinstance(d, dict) and d.get("id")}

    def log(*a):
        if not args.quiet:
            print(*a, flush=True)

    # 1) 목록 수집(다중 페이지)
    sources = []
    raw_deals = []
    parsers = {
        "arca": lambda text, kind: parse_arca(text, kind),
        "clien": lambda text, kind: parse_clien(text),
        "dealbada": lambda text, kind: parse_dealbada(text, kind),
    }
    first_req = True
    skipped = set()
    for src, kind, url, page in build_feeds(args):
        if (src, kind) in skipped:
            continue
        if not first_req:
            time.sleep(args.delay)
        first_req = False
        try:
            r = http_get_retry(url, timeout=40 if src == "dealbada" else 25)
            got = parsers[src](r["text"], kind) if r["status"] == 200 else []
            sources.append({"source": src, "feed": kind, "page": page, "url": url, "status": r["status"],
                            "sec": r["sec"], "bytes": r["bytes"], "parsed": len(got)})
            raw_deals.extend(got)
            log(f"[list] {src:8s} {kind:12s} p{page} status={r['status']} parsed={len(got)} ({r['sec']}s)")
            # 이 페이지의 모든 글이 수집 기간보다 오래됐으면 이 피드의 다음 페이지는 요청하지 않는다.
            posted = []
            for g in got:
                if g.get("posted_at"):
                    try:
                        posted.append(datetime.fromisoformat(g["posted_at"]))
                    except Exception:
                        pass
            if got and posted and page >= 2 and all((now - p).total_seconds() / 3600 > args.window_hours for p in posted):
                log(f"       ↳ {kind} p{page} 전부 {args.window_hours}시간 초과 — 이 피드는 여기서 중단")
                skipped.add((src, kind))
        except Exception as e:  # noqa: BLE001
            sources.append({"source": src, "feed": kind, "page": page, "url": url, "error": repr(e), "parsed": 0})
            log(f"[list] {src:8s} {kind:12s} p{page} ERROR {e!r}")

    # 2) 중복 제거(같은 글이 best/new에 모두 있으면 지표를 합침)
    merged = {}
    for d in raw_deals:
        d["url"] = d["url"].split("#")[0]
        d["posted_at"] = d.get("posted_at")
        d["upvotes"] = d.get("upvotes") or 0
        d["comments"] = d.get("comments") or 0
        d["views"] = d.get("views") or 0
        k = d["source"] + "|" + d["url"]
        if k not in merged:
            merged[k] = d
        else:
            a = merged[k]
            if d.get("feed") == "best":
                a["feed"] = "best"
            a["upvotes"] = max(a.get("upvotes") or 0, d.get("upvotes") or 0)
            a["comments"] = max(a.get("comments") or 0, d.get("comments") or 0)
            a["views"] = max(a.get("views") or 0, d.get("views") or 0)
            a["fire"] = bool(a.get("fire") or d.get("fire"))
            if d.get("thumb_large") and not a.get("thumb_large"):
                a["thumb_large"] = d["thumb_large"]
            if not a.get("store") and d.get("store"):
                a["store"] = d["store"]
            if not a.get("category") and d.get("category"):
                a["category"] = d["category"]
            if not a.get("price_krw") and d.get("price_krw"):
                a["price_krw"] = d["price_krw"]; a["price_text"] = d.get("price_text")
            if d.get("posted_at") and (not a.get("posted_at") or d["posted_at"] > a["posted_at"]):
                # 더 최근 작성시각(끌올) 기준으로 나이 계산
                a["posted_at"] = d["posted_at"]

    evaluated = [evaluate(d, now, args.window_hours) for d in merged.values()]
    fresh = [d for d in evaluated if d["genuine"]]

    # 3) 기존 누적분 병합 (7일 이내 + 품절/종료 아님)
    final = {}
    for d in existing.get("deals", []):
        if not isinstance(d, dict) or not d.get("id") or not d.get("url"):
            continue
        if d.get("sold_out") or d.get("is_ended") or END_PAT.search(d.get("title") or ""):
            continue
        try:
            posted = datetime.fromisoformat(d["posted_at"])
        except Exception:
            continue
        age = (now - posted).total_seconds() / 3600
        if age > args.window_hours or age < -24:
            continue
        d["age_hours"] = round(age, 1)
        final[d["id"]] = d
    # 새 수집분이 기존 항목을 갱신(단 first_seen 등 기존 메타데이터 유지)
    for d in fresh:
        store = norm_store(d.get("store"), d.get("raw_title")) or "기타"
        title = clean_title(d.get("raw_title"), store)
        feed = d.get("feed") or ""
        if feed == "best":
            feed = "best"
        price = d.get("price_krw")
        price_text = (f"{price:,}원" if price else (clean(d.get("price_text") or "") or None))
        url = d["url"]
        did = deal_id(url)
        cat = classify_deal(store, title, url, d.get("category"), feed, price, None)
        ex = ex_by_id.get(did) or {}
        rec = {
            "id": did,
            "source": d["source"],
            "feed": feed,
            "url": url,
            "source_label": {"arca": "아카라이브", "clien": "클리앙", "dealbada": "딜바다"}.get(d["source"], d["source"]),
            "title": title or d.get("raw_title") or "",
            "store": store,
            "price": price,
            "price_text": price_text,
            "delivery": clean(d.get("delivery") or "") or None,
            "shipping": shipping_text(d.get("delivery")) or None,
            "category_raw": d.get("category"),
            "cat": cat,
            "original_url": ex.get("original_url"),
            "detail_at": ex.get("detail_at"),
            "image": ex.get("image") if ex.get("image") else None,
            "posted_at": d.get("posted_at"),
            "first_seen": ex.get("first_seen") or now.isoformat(timespec="seconds"),
            "last_seen": now.isoformat(timespec="seconds"),
            "score": d.get("score", 0),
            "upvotes": d.get("upvotes") or 0,
            "comments": d.get("comments") or 0,
            "views": d.get("views") or 0,
            "fire": bool(d.get("fire")),
        }
        rec["_thumb"] = d.get("thumb_large") or d.get("thumb")
        rec["_thumb_large"] = d.get("thumb_large")
        rec["_thumb_small"] = d.get("thumb")
        final[did] = rec

    # 내부용 임시 필드 정리용 사본
    temp = {k: v for k, v in final.items()}
    fresh_ids = {deal_id(x["url"]) for x in fresh}

    # 4) 원본 구매 링크(original_url) — arca 상세 페이지 (기존에 성공한 링크는 재사용)
    def sort_key(x):
        return (-float(x.get("score") or 0), x.get("posted_at") or "")

    detail_n = 0
    if not args.no_detail:
        for did, d in sorted(temp.items(), key=lambda kv: sort_key(kv[1])):
            if d.get("source") != "arca":
                continue
            fresh_item = did in fresh_ids
            need = False
            if not d.get("original_url"):
                have_try = d.get("detail_at")
                if not have_try:
                    need = True
                else:
                    try:
                        if (now - datetime.fromisoformat(have_try)).total_seconds() / 3600 > DETAIL_MAX_AGE_HOURS:
                            need = True
                    except Exception:
                        need = True
            if not need:
                continue
            if not fresh_item and detail_n >= 20:
                break  # 이번에 새로 수집되지 않은 오래된 항목은 상세조회 제한
            if detail_n >= args.detail_limit:
                break
            time.sleep(args.delay)
            detail_n += 1
            try:
                det = arca_detail(d["url"])
            except Exception as e:  # noqa: BLE001
                log(f"[detail] {d['url']} ERROR {e!r}")
                continue
            d["detail_at"] = now.isoformat(timespec="seconds")
            if det:
                if det.get("original_url"):
                    d["original_url"] = det["original_url"]
                if det.get("detail_name") and len(det["detail_name"]) > len(d.get("title") or ""):
                    # 상품명이 더 완전하면 참고용으로만 보관 (제목은 커뮤니티 제목 유지)
                    d["detail_name"] = det["detail_name"]
                if det.get("detail_store") and (not d.get("store") or d.get("store") == "기타"):
                    d["store"] = norm_store(det["detail_store"], d.get("title")) or d.get("store")
                if det.get("detail_delivery") and not d.get("delivery"):
                    d["delivery"] = det["detail_delivery"]
                    d["shipping"] = shipping_text(d["delivery"])
                if det.get("detail_price") and not d.get("price"):
                    d["price"] = won(det["detail_price"])
                    if d["price"]:
                        d["price_text"] = f"{d['price']:,}원"
            log(f"[detail] {detail_n:3d} {d['url']} -> {d.get('original_url')}")
            # 해외 호스트가 original_url로 확인되면 카테고리 재분류
            d["cat"] = classify_deal(d.get("store"), d.get("title"), d.get("url"), d.get("category_raw"),
                                     d.get("feed"), d.get("price"), d.get("original_url"))
    log(f"[detail] fetched={detail_n}")

    # 5) 썸네일 로컬 저장 (data/img/<id>.jpg) — 이미지 다운로드는 4개 워커로 병렬 처리
    img_n = img_fail = 0
    site_root = out_path.resolve().parent.parent
    if not args.no_images:
        img_dir.mkdir(parents=True, exist_ok=True)
        jobs = []
        for did, d in sorted(temp.items(), key=lambda kv: sort_key(kv[1])):
            if d.get("image") and (site_root / d["image"]).is_file() and (site_root / d["image"]).stat().st_size > 0:
                continue
            # 이번 실행에서 수집된 항목만 서명된 썸네일 URL을 갖고 있다. 기존 항목 중 파일이 사라진 경우는 건너뜀
            if not (d.get("_thumb_small") or d.get("_thumb_large") or d.get("_thumb")):
                continue
            fake = {"id": did, "source": d.get("source"), "thumb": d.get("_thumb_small") or d.get("_thumb"),
                    "thumb_large": d.get("_thumb_large") or d.get("_thumb")}
            jobs.append((did, fake))
        if jobs:
            from concurrent.futures import ThreadPoolExecutor, as_completed

            def _work(job):
                did, fake = job
                try:
                    return did, save_thumbnail(fake, img_dir), None
                except Exception as e:  # noqa: BLE001
                    return did, None, repr(e)

            with ThreadPoolExecutor(max_workers=4) as pool:
                for fut in as_completed([pool.submit(_work, j) for j in jobs]):
                    did, rel, err = fut.result()
                    if rel:
                        temp[did]["image"] = rel
                        img_n += 1
                    else:
                        img_fail += 1
                        if err:
                            log(f"[img] {did} ERROR {err}")
        log(f"[img] saved={img_n} failed={img_fail} (queued={len(jobs)})")

    # 6) 임시 필드 제거 + 정렬 + 카운트
    deals = []
    for d in temp.values():
        for k in ("_thumb", "_thumb_large", "_thumb_small"):
            d.pop(k, None)
        # image 경로가 실제 파일과 다르면 제거
        if d.get("image") and not (site_root / d["image"]).is_file():
            d["image"] = None
        deals.append(d)
    deals.sort(key=lambda x: (-float(x.get("score") or 0), x.get("posted_at") or "", x["id"]))

    # 7) 참조하지 않는 이미지 정리
    removed_imgs = 0
    if img_dir.is_dir():
        ref = {Path(d["image"]).name for d in deals if d.get("image")}
        for p in img_dir.iterdir():
            if p.is_file() and p.name not in ref and not p.name.startswith("."):
                try:
                    p.unlink()
                    removed_imgs += 1
                except Exception:
                    pass

    # 8) 통계 · 저장
    from collections import Counter
    by_cat = Counter(d.get("cat") for d in deals)
    by_src = Counter(d.get("source") for d in deals)
    out = {
        "generated_at": now.isoformat(timespec="seconds"),
        "window_hours": args.window_hours,
        "count": len(deals),
        "genuine_count": len(deals),
        "counts": {
            "by_category": {k: by_cat.get(k, 0) for k in CAT_KEYS},
            "by_source": dict(by_src),
            "with_image": sum(1 for d in deals if d.get("image")),
            "with_original_url": sum(1 for d in deals if d.get("original_url")),
        },
        "sources": sources,
        "deals": deals,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_name(out_path.name + ".tmp")
    tmp_path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp_path.replace(out_path)  # 중간에 끊겨도 기존 JSON은 그대로 남도록 원자적 교체
    summary = {"count": out["count"], "by_category": out["counts"]["by_category"], "by_source": out["counts"]["by_source"],
               "with_image": out["counts"]["with_image"], "with_original_url": out["counts"]["with_original_url"],
               "detail_fetched": detail_n, "images_saved": img_n, "images_removed": removed_imgs}
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
