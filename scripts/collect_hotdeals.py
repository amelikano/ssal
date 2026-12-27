#!/usr/bin/env python3
"""쌀먹 캘린더 — 오늘의 핫딜 수집기 (arca.live / clien.net / dealbada.com / bbasak.com).

표준 라이브러리만으로 동작하며(GitHub Actions 호환), Pillow가 설치되어 있으면
썸네일을 300px JPEG로 정사각 크롭·압축해 `data/img/<deal_id>.jpg`로 저장한다.
Pillow가 없으면 원본 소형 썸네일을 그대로 저장한다(.jpg/.webp/.png).

- 여러 페이지를 수집해 arca.live 초핫딜(mode=best 15p)·최신글(25p), clien.net 알뜰구매(2p),
  dealbada.com 국내(deal_domestic 15p)·해외(deal_oversea 6p), bbasak.com 국내빠삭·해외빠삭(각 8p)
  핫딜을 모은다. 개드립(dogdrip)은 금융·적금·이벤트 잡글 유입이 커서 수집하지 않는다.
- 기존 `data/hotdeals.json`과 합쳐(누적) 14일이 지난 딜·품절/종료 딜은 거른다.
- 피규어·굿즈·프라모델·TCG 등 서브컬처/니치 수집품은 제외(대중 수요 중심).
- 스팀(Steam)·PC/콘솔 게임·게임/SW 할인글(게임 번들·DLC·기프트카드형 게임캐시 포함)은 제외한다.
- 할인율/가격 메리트가 약한 딜은 제외한다: 정가 대비 할인율 15% 미만, 또는 할인 근거가 없으면서
  초저가(3,000원 이하)·꿀딜 키워드·커뮤니티 반응(추천 8/댓글 15 이상) 중 하나도 없는 딜.
  (대란·무료·100원·초저가 생필품 등 커뮤니티 추천이 높은 진짜 특가는 유지)
- 맥북 업데이터가 직접 수집하는 쇼핑몰 특가(`coupang_goldbox`·`gmarket_superdeal`·
  `11st_shockingdeal`·`aliexpress_deals`)는 36시간 신선도 기준으로 자연 만료된다.
- 추천수가 적어도 할인율·키워드(100원/무료/역대가/대란/선착순)·최신성으로 '숨은 꿀딜'을 살린다.
- 진짜 상품 특가만 남긴다: 꽁으로·꽁돈·적금·계좌·개설·체크카드·신용카드 발급·가입 이벤트·응모·
  무료나눔·추천인·초대코드·설문, 오프라인 추첨·래플·타겟/개인화 쿠폰·항공권/숙박·체험단/모집·
  사전예약 등 비할인/낚시성 제목은 제외하고, 화이트리스트 공식 쇼핑몰 직행 `original_url`이 없는 딜
  (커뮤니티 원문으로만 연결되는 딜)은 최종 결과에서 전면 제외한다.
- 제휴 딜(`affiliate_links.json` 매칭 또는 쿠팡·링크프라이스 승인 몰 상품)도 최소 품질 하한선을
  충족할 때만 포함한다: 추천 2 이상 OR 댓글 4 이상 OR (할인율 15% 이상 & 정가>판매가)
  OR (딜바다·빠삭처럼 추천·댓글이 없는 게시판 & 조회 1,500 이상). 통과분은 랭킹 점수 +15로 상단 우선 배치.
  비제휴 쇼핑몰 딜(네이버·카카오·스팀·11번가·알리·컬리 등 아직 제휴 미승인 몰)은 추천 8 이상 OR
  댓글 15 이상 OR (할인율 15% 이상 & 정가>판매가) 중 하나 이상을 충족하는 검증된 진짜 특가만 유지하고,
  투표 없는 게시판에서 할인율만으로 통과하는 글은 조회 1,500 이상도 함께 요구한다.
- 상세 페이지(아카라이브·딜바다·빠삭·클리앙)에서 원본 구매 링크(original_url)·할인율·정가 근거를 가져오고,
- 점수가 높은 딜이 앞(스포트라이트)에 오도록 정렬한다.
  링크프라이스 오픈 API로 승인 몰 URL을 제휴 링크(`data/affiliate_links.json`)로 자동 변환한다
  (기존 수동 매핑은 절대 덮어쓰지 않음, `result == 'S'`만 저장).
- original_url은 검증된 주요 쇼핑몰/공식 브랜드/플랫폼 화이트리스트(`ORIGINAL_URL_WHITELIST`) 호스트만 허용한다.
  단축 URL(bit.ly·me2.do 등)이나 낯선 개인 도메인은 `original_url = ""`로 비워 원문 커뮤니티 글에서 확인하게 한다.
  화이트리스트 도메인의 하위라도 포인트 적립·앱테크 정보 페이지(`ORIGINAL_URL_BLACKLIST` — point.pay.naver.com 등),
  블로그·카페·항공권·쇼핑라이브·기획전·카테고리·로그인 게이트·홈페이지 같은 비상품 페이지
  (blog/cafe/flight/shoppinglive.naver.com, rpp.gmarket.co.kr, event.*·promotion.* 호스트, 루트 경로 등)는
  상품 구매 링크가 아니므로 original_url로 허용하지 않는다.
- 각 딜에 original_price(정가, 원)·discount_rate(할인율, %)를 보강한다. 근거 없는 숫자는 지어내지 않으며
  ① 커뮤니티 제목·본문의 정가/가격쌍 패턴 ② price↔할인율 상호 계산 ③ 차단 없이 열리는 쇼핑몰
  상품 페이지의 정가/소비자가/할인전가격(JSON-LD·OpenGraph·가격 DOM)
  ④ 네이버 쇼핑 검색 오픈API(Client ID/Secret, .env 또는 환경변수) — 상품명·모델·수량/용량이
  일치하는 일반 상품 최저가(lprice)만 채택(`price_source="naver_api"`)
  순으로 확인되는 값만 채운다. 키가 없으면 기존 HTML 쇼핑 검색(차단 시 즉시 중단)으로 대체한다.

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
import math
import os
import re
import sys
import time
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib import error as urlerror
from urllib import parse as urlparse
from urllib import request as urlrequest

KST = timezone(timedelta(hours=9))
UA = "Mozilla/5.0 (compatible; SsalmeokCalendarBot/1.0; +https://todayssal.pages.dev/)"
# 쇼핑몰 상품 페이지 정가 확인용 — 봇 UA를 차단하는 몰도 있어 일반 데스크톱 브라우저 UA로 요청한다.
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
ROOT = Path(__file__).resolve().parent.parent
MAX_AGE_HOURS = 336          # 14일
DEAL_LIST_DELAY = 0.2        # 목록·상세 요청 간격 — 서버 부담 최소화
IMG_SIZE = 300               # 저장 썸네일 한 변(px)
IMG_QUALITY = 82
# 배지·아이콘(Choice 110x42, 한국발송 222x64, 48x48 등)을 썸네일로 저장하지 않는다.
THUMB_MIN_SIDE = 100         # 짧은 변이 이보다 작으면 배지/아이콘으로 본다
THUMB_MAX_ASPECT = 2.2       # 가로세로 비율이 이보다 크면 배너/배지로 본다
# 직수집 쇼핑몰 상품은 실제 상품 사진만 썸네일로 쓰므로 규격 검증을 엄격히 적용한다.
# (커뮤니티 딜은 상세 캡처·배너처럼 정사각이 아닌 정상 썸네일이 있어 기존 동작 유지)
STRICT_THUMB_SOURCES = ("aliexpress_deals", "gmarket_superdeal", "11st_shockingdeal", "coupang_goldbox")
DETAIL_MAX_AGE_HOURS = 72    # 원본 링크 조회 기록 재사용 기간

# ── 링크프라이스 오픈 API (자동 제휴 링크 변환) ─────────────────────────
LINKPRICE_AID = "A100712541"
LINKPRICE_URL = "https://api.linkprice.com/ci/service/custom_link_xml"
# 승인 완료 몰 + 승인 대기 몰(11st/kurly/aliexpress — result=='S'일 때만 저장되므로 안전).
# 쿠팡(coupang.com)은 사용자가 쿠팡 파트너스 링크를 수동 매핑하므로 여기 넣지 않는다.
LINKPRICE_DOMAINS = (
    # 1차 승인
    "gmarket.co.kr", "auction.co.kr", "lotteon.com", "ssg.com", "emart.ssg.com",
    "e-himart.co.kr", "hmall.com", "cjthemarket.com", "yes24.com", "kyobobook.co.kr", "wconcept.co.kr",
    # 2026-12-20 추가 승인 (44개 머천트)
    "shopping.toss.im", "toss.shopping", "pulmuone.co.kr", "iherb.com", "lotteimall.com", "nsmall.com",
    "gongyoungshop.kr", "wingeat.com", "lenovo.com", "ypbooks.co.kr", "halfclub.com", "clubclio.co.kr",
    "shokz.co.kr", "marshall.co.kr", "fanatical.com", "klook.com", "agoda.com", "yanolja.com", "kkday.com",
    "myrealtrip.com", "socar.kr", "soomgo.com", "kr.shein.com", "shein.com",
    # 승인 대기(호출은 하되 성공('S')만 저장)
    "11st.co.kr", "kurly.com", "aliexpress.com",
)

# ── 대중 수요 중심 필터 · 숨은 꿀딜 신호 ───────────────────────────────
# 피규어/굿즈/프라모델/TCG 등 서브컬처·니치 수집품은 대중 핫딜 목록에서 제외한다.
NICHE_PAT = re.compile(
    r"(피규어|넨도로이드|넨도|아크릴\s*스탠드|아크릴\s*키링|아크릴\s*코롯토|굿즈|프라모델|건프라|포토카드|포토\s*카드|"
    r"포카(?!칩)|TCG|스태츄|스테츄|블루\s*아카이브|원신|홀로라이브|가샤폰|가챠|트레이딩\s*카드|피그마|메가하우스|"
    r"굿스마일|반다이\s*남코|응원봉|랜덤\s*박스|랜박|전지\s*피규어|조립\s*모형)",
    re.I,
)
# 숨은 꿀딜 키워드 — 추천수가 적어도 이 신호가 있으면 상단·카테고리에 노출
GEM_PAT = re.compile(
    r"(100원|1\s*천원|천원\s*딜|무료\s*체험|무료\s*배포|무료\s*나눔|공짜|역대가|역대급|사상\s*최저|올타임|"
    r"대란|선착순|떨이|반값(?!\s*택배)|가격\s*오류|오류\s*딜|1\s*\+\s*1|최저가|핫딜가|체감가|초특가|"
    r"타임\s*세일|깜짝\s*특가|한정\s*수량|품절\s*임박|오늘\s*끝|오늘의\s*특가)",
    re.I,
)
# 대중 수요 가산 카테고리(식품·음료, 생필품·육아, 100원·무료체감, 대중 디지털·가전)
POPULAR_CAT_MULT = {"food": 1.15, "living": 1.12, "won100": 1.20, "digital": 1.07, "fashion": 1.0, "overseas": 0.95}
# 제휴 가능 몰 가산점
AFFILIATE_STORES = {
    "쿠팡", "지마켓", "G마켓", "옥션", "롯데온", "이마트", "SSG", "11번가", "하이마트", "롯데하이마트",
    "토스쇼핑", "톡딜", "CJ더마켓", "CJ온스타일", "네이버", "알리익스프레스", "알리", "위메프", "티몬",
    "iHerb", "하프클럽", "이랜드몰", "오늘의집", "무신사", "네이버쇼핑", "교보문고", "예스24",
}
SOURCE_LABELS = {"arca": "아카라이브", "clien": "클리앙", "dealbada": "딜바다", "dogdrip": "개드립", "bbasak": "빠삭",
                 "coupang_goldbox": "쿠팡 골드박스",
                 "gmarket_superdeal": "지마켓 슈퍼딜",
                 "11st_shockingdeal": "11번가 쇼킹딜",
                 "aliexpress_deals": "알리익스프레스 특가"}
# 맥북 업데이터가 실제 크롬(chrome_profile)으로 직접 추출해 넣는 쇼핑몰 특가 소스.
# 커뮤니티 수집기가 다시 긁어오지 않으므로, 기존 누적분은 이 신선도 기준으로 자연 만료시킨다
# (영구 고착 방지 · 업데이터가 새로 추출하면 같은 id 를 최신 posted_at 으로 교체).
GOLDBOX_SOURCE = "coupang_goldbox"
GMARKET_SUPERDEAL_SOURCE = "gmarket_superdeal"
ELEVENST_SHOCKINGDEAL_SOURCE = "11st_shockingdeal"
ALIEXPRESS_DEALS_SOURCE = "aliexpress_deals"
GOLDBOX_MAX_AGE_HOURS = 36
DIRECT_MAX_AGE_HOURS = {
    GOLDBOX_SOURCE: 36,
    GMARKET_SUPERDEAL_SOURCE: 36,
    ELEVENST_SHOCKINGDEAL_SOURCE: 36,
    ALIEXPRESS_DEALS_SOURCE: 36,
}


def is_goldbox_deal(d):
    """맥북 업데이터가 추출한 쿠팡 골드박스 상품인가."""
    return isinstance(d, dict) and d.get("source") == GOLDBOX_SOURCE


def is_direct_deal(d):
    """맥북 업데이터가 쇼핑몰에서 직접 수집한 특가(골드박스·지마켓·11번가·알리)인가."""
    return isinstance(d, dict) and d.get("source") in DIRECT_MAX_AGE_HOURS


def direct_max_age_hours(source):
    """직접 수집 소스의 신선도 만료 시간(시간). 직접 소스가 아니면 None."""
    return DIRECT_MAX_AGE_HOURS.get(source)


# ── 스팀·게임/SW 딜 제외 ───────────────────────────────────────────────────
# 일반 방문자용 생필품·식품·디지털 큐레이션에 맞지 않는 스팀(Steam)·PC/콘솔 게임·게임/SW 할인글.
# 게임 하드웨어(게임패드·게이밍 마우스·게임용 모니터 등)는 제외하지 않는다.
GAME_STORE_NAMES = (
    "스팀", "steam", "steam games", "에픽게임즈", "에픽 게임즈", "epic games", "gog", "gog.com",
    "닌텐도", "nintendo", "플레이스테이션", "playstation", "psn", "xbox", "엑스박스",
    "배틀넷", "battle.net", "인벤게임즈", "humble bundle", "humblebundle", "fanatical", "greenmangaming",
)
GAME_HOSTS = (
    "steampowered.com", "steamcommunity.com", "steamgames.com", "epicgames.com", "gog.com",
    "nintendo.com", "nintendo.co.kr", "playstation.com", "xbox.com", "battle.net", "blizzard.com",
    "humblebundle.com", "fanatical.com", "greenmangaming.com", "g2a.com", "itch.io", "inven.co.kr",
)
GAME_DEAL_PAT = re.compile(
    r"(?<![가-힣A-Za-z0-9])(?:"
    r"스팀(?:\s*덱|\s*딜|\s*세일|\s*게임|\s*링크)?|steam(?:\s*deck|\s*key|\s*game|\s*sale)?|"
    r"에픽\s*게임즈?|epic\s*games?|gog(?:\.com)?|닌텐도(?:\s*스위치|\s*e?샵|\s*스토어)?|nintendo\s*switch|"
    r"플레이\s*스테이션\s*[345]?|플스\s*[345]?|playstation\s*[345]?|ps[345](?:\s*프로|\s*pro)?|"
    r"xbox(?:\s*series\s*[xs])?|엑스박스|배틀\.?넷|battle\.net|게임\s*패스|game\s*pass|"
    r"인벤\s*게임즈|게임\s*(?:머니|캐시|코드|키|타이틀|패키지|구독)|게임\s*번들|스팀\s*번들|"
    r"pc\s*게임|콘솔\s*게임|패키지\s*게임|디지털\s*게임|인디\s*게임|"
    r"dlc|확장\s*팩|시즌\s*패스|얼리\s*액세스|early\s*access|"
    r"리그\s*오브\s*레전드|발로란트|오버워치|로스트\s*아크|던전\s*(?:앤|&)\s*파이터|메이플\s*스토리|"
    r"배틀그라운드|마인크래프트|포켓몬\s*(?:게임|스칼렛|바이올렛|소드|실드|레전드)|젤다의\s*전설|"
    r"마리오\s*(?:카트|파티|오디세이|원더|브라더스)|사이버펑크\s*2077|발더스\s*게이트|엘든\s*링|몬스터\s*헌터|"
    r"하늘의\s*궤적|용과\s*같이|바이오하자드|레지던트\s*이블|파이널\s*판타지|드래곤\s*퀘스트|킹덤컴|디비전\s*[12]|"
    r"dbd|데드\s*바이\s*데이라이트|gta\s*[5v]|레드\s*데드|위쳐\s*3|폴아웃|스카이림|문명\s*[67]|시티즈\s*스카이라인"
    r")(?![가-힣A-Za-z0-9])",
    re.I,
)


def is_game_deal(title=None, store=None, category=None, url=None, original_url=None):
    """스팀(Steam)·PC/콘솔 게임·게임/SW 할인글인가(제외 대상).

    게임 하드웨어(게임패드·게이밍 마우스/키보드·게임용 모니터 등)는 제외하지 않는다.
    """
    st = str(store or "").strip().lower()
    if st and (st in GAME_STORE_NAMES or any(g in st for g in ("스팀", "steam", "에픽게임즈", "epic games", "gog"))):
        return True
    cat = str(category or "").strip().lower()
    if cat and ("게임" in cat or cat in ("sw", "게임/sw", "sw/게임")):
        return True
    for u in (url, original_url):
        if not u:
            continue
        try:
            host = (urlparse.urlparse(str(u)).hostname or "").lower()
        except Exception:  # noqa: BLE001
            host = ""
        if host and any(host == dom or host.endswith("." + dom) for dom in GAME_HOSTS):
            return True
    return bool(GAME_DEAL_PAT.search(str(title or "")))


# ── 저할인·가격 메리트 약한 딜 컷 ──────────────────────────────────────────
# 정가 대비 할인율이 낮거나(15% 미만) 할인 근거 없이 가격 메리트가 약한 딜을 거른다.
# 단, 대란·무료·100원·초저가 생필품(3,000원 이하) 등 커뮤니티 추천이 높은 진짜 특가는 유지한다.
MIN_DEAL_DISCOUNT = 15          # 정가 대비 할인율 하한(%)
LOW_DISCOUNT_KEEP_PRICE = 2000  # 할인율이 낮아도 유지할 초저가 기준(원)
WEAK_DEAL_MAX_PRICE = 3000      # 할인 근거가 없어도 유지할 초저가 기준(원)
WEAK_DEAL_MIN_UPVOTES = 8       # 할인 근거 없는 딜을 커뮤니티 반응으로 유지할 추천 하한
WEAK_DEAL_MIN_COMMENTS = 15     # 할인 근거 없는 딜을 커뮤니티 반응으로 유지할 댓글 하한
LOW_DISCOUNT_MIN_UPVOTES = 30   # 할인율이 낮아도 아주 높은 추천이면 유지


def weak_deal_reason(d):
    """할인율이 낮거나 가격 메리트가 약해 거를 딜이면 사유 문자열, 아니면 None."""
    if not isinstance(d, dict):
        return None
    title = d.get("title") or d.get("raw_title") or ""
    price = d.get("price") if d.get("price") is not None else d.get("price_krw")
    try:
        price = int(price) if price is not None else None
    except Exception:  # noqa: BLE001
        price = None
    up = int(d.get("upvotes") or 0)
    cm = int(d.get("comments") or 0)
    fire = bool(d.get("fire"))
    cat = d.get("cat") or ""
    gem = bool(GEM_PAT.search(title)) or bool(FREE_RE.search(title))
    disc = d.get("discount_rate")
    orig = d.get("original_price")
    try:
        disc = int(round(float(disc))) if disc is not None else None
    except Exception:  # noqa: BLE001
        disc = None
    if disc is not None and disc >= MIN_DEAL_DISCOUNT and (price or 0) > 0:
        return None  # 정가 대비 충분한 할인 근거 있음
    if disc is not None and disc < MIN_DEAL_DISCOUNT:
        # 할인율이 낮은 딜 — 무료·초저가·높은 커뮤니티 추천의 진짜 특가만 유지
        if (price or 0) > 0 and price <= LOW_DISCOUNT_KEEP_PRICE:
            return None
        if cat == "won100" or FREE_RE.search(title):
            return None
        if gem and up >= 10:
            return None
        if up >= LOW_DISCOUNT_MIN_UPVOTES:
            return None
        return f"할인율 {disc}% (<{MIN_DEAL_DISCOUNT}%)으로 메리트 약함"
    # 할인 근거(정가·할인율) 없음 — 초저가·꿀딜 키워드·커뮤니티 반응 중 하나는 필요
    if (price or 0) > 0 and price <= WEAK_DEAL_MAX_PRICE:
        return None
    if cat == "won100" or gem:
        return None
    if up >= WEAK_DEAL_MIN_UPVOTES or cm >= WEAK_DEAL_MIN_COMMENTS or fire:
        return None
    return "할인 근거 없음·가격 메리트 약함"


def is_weak_deal(d):
    """할인율이 낮거나 가격 메리트가 약한 딜인가(제외 대상)."""
    return weak_deal_reason(d) is not None

# ── 비할인/낚시성 글 제외 (금융·적금·이벤트·홍보 잡글) ─────────────────────
# 실제 상품 할인이 아니라 꽁돈·적금·계좌개설·카드발급·가입 이벤트·응모·무료나눔 같은 글을 거른다.
JUNK_DEAL_PAT = re.compile(
    r"(꽁으로|꽁돈|적금|예금|계좌|개설|체크카드|신용\s*카드\s*발급|카드\s*발급|가입\s*이벤트|"
    r"응모|무료\s*나눔|추천인|초대\s*코드|설문|앱테크|리워드|출석\s*체크|출첵|포인트\s*적립|"
    r"페이\s*적립|쇼핑\s*라이브|종합\s*차트|적립\s*차트|"
    r"페이백|캐시백|대출|청약|당첨자\s*발표|"
    # 2026-12-20 전수 감사 보강 — 바로 살 수 없거나 상품 특가가 아닌 글
    # 오프라인 추첨·래플 / 타겟·개인화 쿠폰("타겟 아닙니다"는 정상 딜이라 매칭하지 않는다) /
    # 항공권·숙박 / 체험단·모집 / 사전예약
    r"오프라인\s*추첨|추첨\s*판매|추첨\s*응모|응모\s*추첨|래플|"
    r"타[겟켓]\s*(?:쿠폰|[)_\]])|개인화\s*(?:쿠폰|할인|딜)|"
    r"항공권|항공\s*운임|숙박|"
    r"체험단|모집|"
    r"사전\s*예약|"
    # 2026-12-21 보강 — 미완성·임시 제목, 아직 출시되지 않은 차세대 기종 허구/노이즈 게시물,
    # 출석체크형 상시 이벤트·리퍼럴/추천인 유도·민감 개인정보 요구 글
    r"업데이트\s*예정|"
    r"(?:가격|상품명?|제목|내용)\s*미정|"
    r"(?:아이폰|iphone)\s*1[89](?:\s*(?:pro|max|plus|미니|e))?(?![\d.])|"
    r"출석\s*체크|출첵|매일\s*출석|연속\s*출석|"
    r"레퍼럴|referral|친구\s*초대|추천\s*코드|가입\s*코드|내\s*코드|"
    r"주민등록번호|주민번호|계좌번호|비밀번호|\bOTP\b|신분증|"
    # 2026-12-26 보강 — 네이버페이 등 '클릭 10원'·'클릭 15원' 같은 클릭·단순 적립 잡딜
    # (실제 상품 특가가 아니라 클릭·적립 보상만 안내하는 글)
    r"클릭\s*[\d,]+\s*원|^\s*클릭(?:\b|\s)|클릭\s*적립|클릭\s*당\s*[\d,]+\s*원|"
    r"네페\s*[\d,]+\s*원|적립\s*[\d,]+\s*원|[\d,]+\s*원\s*적립)",
    re.I,
)

# 실제 상품 특가가 아닌 초저가(100원 미만) 딜 기준 — '클릭 10원'·'클릭 15원' 같은 클릭·적립 보상 글.
# 100원·1,000원 특가 딜은 유지하고, 0원(가격 없음)은 수집 단계에서 이미 제외된다.
MIN_REAL_PRODUCT_PRICE = 100


def is_bogus_cheap_deal(d):
    """실제 상품이 아니라 100원 미만의 클릭·포인트 적립 잡딜인가(제외 대상)."""
    if not isinstance(d, dict):
        return False
    price = d.get("price")
    if price is None:
        price = d.get("price_krw")
    if price is None:
        return False
    try:
        price = int(float(str(price).replace(",", "").strip()))
    except (TypeError, ValueError):
        return False
    return 0 <= price < MIN_REAL_PRODUCT_PRICE

# ── 제휴(어필리에이트) 몰 — 쿠팡 파트너스 + 링크프라이스 승인 44개 몰 ──────────
# (아직 승인 대기 중인 11번가·컬리·알리익스프레스는 비제휴로 취급한다.)
AFFILIATE_APPROVED_DOMAINS = (
    "coupang.com",
    "gmarket.co.kr", "auction.co.kr", "lotteon.com", "ssg.com", "e-himart.co.kr",
    "hmall.com", "cjthemarket.com", "yes24.com", "kyobobook.co.kr", "wconcept.co.kr",
    "shopping.toss.im", "toss.shopping", "pulmuone.co.kr", "iherb.com", "lotteimall.com", "nsmall.com",
    "gongyoungshop.kr", "wingeat.com", "lenovo.com", "ypbooks.co.kr", "halfclub.com", "clubclio.co.kr",
    "shokz.co.kr", "marshall.co.kr", "fanatical.com", "klook.com", "agoda.com", "yanolja.com",
    "kkday.com", "myrealtrip.com", "socar.kr", "soomgo.com", "kr.shein.com", "shein.com",
)
# 비제휴 쇼핑몰 딜 엄격 컷 — 아래 중 하나 이상을 충족하는 검증된 진짜 특가만 유지
NON_AFFILIATE_MIN_UPVOTES = 8
NON_AFFILIATE_MIN_COMMENTS = 15
NON_AFFILIATE_MIN_DISCOUNT = 15
# 2026-12-20 전수 감사 — 제휴 딜에도 최소 품질 하한선.
# 추천 0~1·댓글 0~2인 반응 없는 글은 할인율 정보만으로 통과시키지 않는다.
AFFILIATE_MIN_UPVOTES = 2
AFFILIATE_MIN_COMMENTS = 4
AFFILIATE_MIN_DISCOUNT = 15
# 딜바다·빠삭처럼 추천·댓글 반응이 사실상 없는 집계 게시판은 조회수로 반응을 대신 본다.
# (368건 감사: 딜바다 중앙값 1,612회·빠삭 317회 — 1,500회 이상만 유지)
VOTE_LESS_SOURCES = ("dealbada", "bbasak")
VOTE_LESS_MIN_VIEWS = 1500
# 제휴 딜 랭킹 우선 가산점
AFFILIATE_RANK_BONUS = 15

# ── HTTP ────────────────────────────────────────────────────────────────

def http_get(url, timeout=25, accept=None, ua=None):
    req = urlrequest.Request(url, headers={
        "User-Agent": ua or UA,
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


def http_get_bytes(url, timeout=15):
    r = http_get(url, timeout=timeout, accept="image/avif,image/webp,image/apng,image/*,*/*;q=0.8")
    if r["status"] != 200 or not r["raw"]:
        raise RuntimeError(f"image HTTP {r['status']}")
    return r["raw"]


# ── 파서 (원문 HTML → 원시 딜) ─────────────────────────────────────────

def clean(s):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


# 커뮤니티 글 제목에 붙는 잡태그: (사진있음)·[끌올]·(스압)·(수정)·(재업) 등
_JUNK_TAG_WORD = (
    r"사진\s*있음|사진\s*첨부|사진\s*많음|사진\s*多|끌올|끌어올림|"
    r"스압(?:\s*주의)?|수정(?:\s*됨|\s*완료|\s*본)?|재업(?:\s*로드)?"
)
JUNK_TAG_RE = re.compile(r"\s*[\(\[\{（【]\s*(?:" + _JUNK_TAG_WORD + r")\s*[\)\]\}）】]\s*")


def strip_junk_tags(title):
    """제목에 섞인 커뮤니티 잡태그((사진있음)·[끌올]·(스압)·(수정)·(재업) 등)를 제거한다."""
    t = JUNK_TAG_RE.sub(" ", title or "")
    return re.sub(r"\s+", " ", t).strip()


def won(s):
    m = re.search(r"([\d,]+)\s*원", s or "")
    return int(m.group(1).replace(",", "")) if m else None


def split_title_store_price(title):
    """클리앙·딜바다 제목 '[쇼핑몰] 상품명 (12,345원/무료)' 에서 쇼핑몰·가격 추출."""
    t = strip_junk_tags(title)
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
    pm = re.search(r"\(([^()]*\d[\d,]*\s*원[^()]*)\)\s*$", t)
    price_text = pm.group(1).strip() if pm else None
    price = won(price_text or t)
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


TITLE_PRICE_RE = re.compile(r"(?<![\d,])(\d{1,3}(?:,\d{3})+|\d{3,7})\s*원")


def infer_store_price(title):
    """제목에서 쇼핑몰 접두사([G마켓] 등)·가격·배송비 힌트를 추출한다(개드립·빠삭)."""
    t = (title or "").strip()
    store = None
    m = re.match(r"^[\[\(]([^\]\)]{1,24})[\]\)]\s*", t)
    if m:
        cand = m.group(1).strip()
        # '[오늘끝딜 3800원]', '[골드박스 13090원]', '[최대 85%]' 같은 프로모션 문구는 쇼핑몰이 아니다
        if re.search(r"\d\s*원|%|할인|특가|세일|쿠폰|오늘|골드박스|핫딜|최대|~|!|만원", cand):
            store = None
        else:
            store = cand
        rest = t[m.end():]
    else:
        rest = t
    price = None
    for pm in TITLE_PRICE_RE.finditer(rest):
        pre = rest[max(0, pm.start() - 8):pm.start()]
        if re.search(r"(당|per)\s*$", pre):
            continue  # (100g당 5,262원) 같은 단가 표기는 제외
        price = int(pm.group(1).replace(",", ""))
        break
    delivery = None
    if re.search(r"\(\s*무배\s*\)|\(\s*무료\s*\)|무료\s*배송|배송\s*무료", title or ""):
        delivery = "무료"
    else:
        dm = re.search(r"배송비\s*([\d,]+)\s*원", title or "")
        if dm:
            delivery = dm.group(1) + "원"
    return store, price, delivery


def parse_kr_time(s, now):
    """'11 시간 전', '2 일 전', '10:54:47', '26-12-19' 같은 시각 표기를 KST datetime으로."""
    s = (s or "").strip()
    if not s:
        return None
    try:
        if "방금" in s:
            return now
        m = re.match(r"(\d+)\s*초\s*전", s)
        if m:
            return now - timedelta(seconds=int(m.group(1)))
        m = re.match(r"(\d+)\s*분\s*전", s)
        if m:
            return now - timedelta(minutes=int(m.group(1)))
        m = re.match(r"(\d+)\s*시간\s*전", s)
        if m:
            return now - timedelta(hours=int(m.group(1)))
        m = re.match(r"(\d+)\s*일\s*전", s)
        if m:
            return now - timedelta(days=int(m.group(1)))
        m = re.match(r"(\d{4})[.\-/](\d{2})[.\-/](\d{2})", s)
        if m:
            return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), 12, 0, tzinfo=KST)
        m = re.match(r"(\d{2})[.\-/](\d{2})[.\-/](\d{2})", s)
        if m:
            y = 2000 + int(m.group(1))
            return datetime(y, int(m.group(2)), int(m.group(3)), 12, 0, tzinfo=KST)
        m = re.match(r"(\d{2})[.\-/](\d{2})$", s)
        if m:
            dt = datetime(now.year, int(m.group(1)), int(m.group(2)), 12, 0, tzinfo=KST)
            if dt > now + timedelta(days=1):
                dt = dt.replace(year=now.year - 1)
            return dt
        m = re.match(r"(\d{1,2}):(\d{2})(?::(\d{2}))?$", s)
        if m:
            dt = now.replace(hour=int(m.group(1)), minute=int(m.group(2)),
                             second=int(m.group(3) or 0), microsecond=0)
            if dt > now + timedelta(minutes=5):
                dt -= timedelta(days=1)
            return dt
    except Exception:  # noqa: BLE001
        return None
    return None


def parse_dogdrip(text, kind="deal"):
    """개드립 핫딜 게시판(dogdrip.net/hotdeal) 목록 — 웹진형 li 항목."""
    out = []
    now = datetime.now(KST)
    for r in re.split(r'<li class="ed flex flex-left flex-middle webzine', text)[1:]:
        r = r.split("</li>")[0]
        m = re.search(r'<a href="(?:https?://www\.dogdrip\.net)?/?(?:hotdeal/)?(\d+)[^"]*"[^>]*class="ed title-link"[^>]*>(.*?)</a>', r, re.S)
        if not m:
            continue
        did = m.group(1)
        title = clean(m.group(2))
        if not title or "핫딜 게시판" in title:
            continue
        m_cat = re.search(r'text-muted"[^>]*>\s*\[([^\]]+)\]', r)
        m_up = re.search(r'fa-thumbs-up"></i></span>\s*<span[^>]*>(\d+)', r)
        m_cm = re.search(r'class="ed title-link"[^>]*>.*?</a>\s*<span[^>]*>(\d+)</span>', r, re.S)
        m_tm = re.search(r'fa-clock"></i>\s*([^<]+)', r)
        m_thumb = re.search(r'<img src="([^"]+)"[^>]*webzine-thumbnail', r) or re.search(r'<img src="([^"]+)"', r)
        thumb = H.unescape(m_thumb.group(1)) if m_thumb else None
        if thumb and thumb.startswith("//"):
            thumb = "https:" + thumb
        store, price, delivery = infer_store_price(title)
        posted = parse_kr_time(m_tm.group(1), now) if m_tm else None
        out.append({
            "source": "dogdrip", "feed": kind, "raw_title": title, "thumb": thumb, "thumb_large": None,
            "store": store, "category": clean(m_cat.group(1)) if m_cat else None,
            "price_text": None, "price_krw": price, "delivery": delivery,
            "url": f"https://www.dogdrip.net/hotdeal/{did}",
            "comments": int(m_cm.group(1)) if m_cm else 0,
            "upvotes": int(m_up.group(1)) if m_up else 0,
            "views": None, "fire": False,
            "posted_at": posted.isoformat() if posted else None,
            "sold_out": False,
        })
    return out


def parse_bbasak(text, board="bbasak1"):
    """빠삭(bbasak.com) 국내빠삭(bbasak1)·해외빠삭(bbasak2) 핫딜 게시판 목록."""
    out = []
    now = datetime.now(KST)
    for rm in re.finditer(r"<tr[^>]*>(.*?)</tr>", text, re.S):
        row = rm.group(1)
        if "wr_id=" not in row or "color_primary" in row:
            continue
        tds = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
        if len(tds) < 7:
            continue
        tm = re.search(r'<td class="tit">.*?<a href="([^"]+)"[^>]*>(.*?)</a>', row, re.S)
        if not tm:
            continue
        url = H.unescape(tm.group(1)).replace(":443", "")
        title = clean(tm.group(2))
        if not title:
            continue
        category = clean(tds[1]) if len(tds) > 1 else None
        date_txt = clean(tds[5]) if len(tds) > 5 else ""
        up = clean(tds[6]) if len(tds) > 6 else ""
        vw = clean(tds[7]) if len(tds) > 7 else ""
        m_thumb = re.search(r'<img src="([^"]+)"', tds[3], re.S) if len(tds) > 3 else None
        thumb = H.unescape(m_thumb.group(1)) if m_thumb else None
        if thumb and thumb.startswith("/"):
            thumb = "https://bbasak.com" + thumb
        m_trail = re.search(r"showtrail\([^']*'([^']+)'", row)
        thumb_large = None
        if m_trail:
            tl = m_trail.group(1)
            thumb_large = tl if tl.startswith("http") else ("https://bbasak.com" + tl)
        store, price, delivery = infer_store_price(title)
        posted = parse_kr_time(date_txt, now)
        out.append({
            "source": "bbasak", "feed": board, "raw_title": title, "thumb": thumb, "thumb_large": thumb_large,
            "store": store, "category": category,
            "price_text": None, "price_krw": price, "delivery": delivery,
            "url": url, "comments": None,
            "upvotes": int(up) if up.isdigit() else 0,
            "views": int(vw) if vw.isdigit() else None, "fire": False,
            "posted_at": posted.isoformat() if posted else None,
            "sold_out": False,
        })
    return out


# ── 진짜 핫딜 판별 ─────────────────────────────────────────────────────

AD_PAT = re.compile(r"(정보\s*안내|할인\s*코드|쿠폰\s*모음|체험단|협찬|제휴|바이럴|상품\s*홍보|제휴\s*링크|파트너스|일일\s*적립|클릭\s*적립|출석\s*체크|출첵)")
END_PAT = re.compile(r"(품절|판매\s*종료|종료됨|절판|종료\s*\]|\[종료)")
FREE_RE = re.compile(r"(?<![\d,])(?:0|1|100)\s*원|공짜|무료\s*체험|무료배포|무료나눔|체험가")

# ── 할인율(%) 추출 — 제목/본문에서 실제로 확인되는 근거만 사용 ─────────────
DISC_PCT_RE = re.compile(r"(?<![\d.])(\d{1,2}(?:\.\d+)?)\s*%")
DISC_NEG_AFTER = re.compile(r"^\s*(?:적립|캐시백|페이백|포인트|마일리지|수수료|이자|할부|확률|당첨|쿠폰)")
DISC_NEG_BEFORE = re.compile(r"(?:적립|캐시백|페이백|포인트|마일리지|수수료|이자|할부|확률|당첨|쿠폰)\s*$")
DISC_CTX_RE = re.compile(r"(할인|세일|sale|\bdc\b|\boff\b|특가|최저가|가격|인하|떨이|반값|할인율)", re.I)
PRICE_PAIR_PATTERNS = (
    re.compile(r"(?:정가|원가|정상가|소비자가|출고가|시중가|기존\s*가격|기존가|정찰가)[^\d]{0,10}([\d,]{3,})\s*원[^\d]{0,30}?"
               r"(?:->|→|=>|▶|에서|할인(?:가|된)?|판매가|특가|최종|쿠폰\s*적용가|현재|지금)[^\d]{0,10}([\d,]{3,})\s*원"),
    re.compile(r"([\d,]{3,})\s*원\s*(?:->|→|=>|에서)\s*([\d,]{3,})\s*원"),
)


def is_niche_deal(title, category=None):
    """피규어·굿즈·프라모델·TCG 등 서브컬처/니치 수집품인가(제외 대상)."""
    text = f"{title or ''} {category or ''}"
    return bool(NICHE_PAT.search(text))


def _rate_from_price_pair(text):
    for pat in PRICE_PAIR_PATTERNS:
        for m in pat.finditer(text):
            try:
                orig = int(m.group(1).replace(",", ""))
                sale = int(m.group(2).replace(",", ""))
            except Exception:  # noqa: BLE001
                continue
            if sale <= 0 or orig <= sale or orig > sale * 20:
                continue
            rate = int(round((1 - sale / orig) * 100))
            if 5 <= rate <= 90:
                return rate
    return None


def _extract_discount(text, require_ctx=False):
    """한 텍스트에서 근거 있는 할인율 하나만 추출. 없으면 None."""
    t = str(text or "")
    if not t:
        return None
    if len(t) <= 160 and re.search(r"반값(?!\s*택배)", t):
        return 50
    r = _rate_from_price_pair(t)
    if r:
        return r
    for m in DISC_PCT_RE.finditer(t):
        rate = int(round(float(m.group(1))))
        if not (5 <= rate <= 90):
            continue
        after = t[m.end():m.end() + 10]
        before = t[max(0, m.start() - 10):m.start()]
        if DISC_NEG_AFTER.search(after) or DISC_NEG_BEFORE.search(before):
            continue
        if require_ctx and not DISC_CTX_RE.search(t[max(0, m.start() - 14):m.end() + 14]):
            continue
        return rate
    return None


def extract_discount_rate(title=None, body=None):
    """제목(완화된 규칙) → 본문(할인 문맥 필수) 순으로 확인되는 할인율만 반환. 지어내지 않음."""
    r = _extract_discount(title or "", require_ctx=False)
    if r:
        return r
    if body:
        r = _extract_discount(body, require_ctx=True)
        if r:
            return r
    return None


# ── 정가(원가) 추출 · 할인율 상호 계산 — 근거가 확인되는 경우만 ──────────────
# 라벨이 붙은 정가: "정가 18,900원", "원가 33,000원", "평소 12,000원" 등
ORIG_LABEL_RE = re.compile(
    r"(?:정가|원가|정상가|소비자가|출고가|시중가|기존\s*가격|기존가|정찰가|"
    r"평소(?:\s*(?:판매)?가(?:격)?)?|원래\s*가(?:격)?)[^0-9]{0,12}?([\d,]{3,})\s*원"
)
# '최대 85%~' 같은 상한 표기·'44,390원 부터' 같은 시작가는 특정 상품의 정가 근거로 쓰지 않는다.
DISC_UPPER_BEFORE_RE = re.compile(r"(?:최대|최고|up\s*to)\s*$", re.I)
DISC_UPPER_AFTER_RE = re.compile(r"^\s*(?:~|∼|이상)")
PRICE_FROM_RE = re.compile(r"\d[\d,]*\s*원\s*(?:부터|~|∼)")


def _discount_pct_info(text, require_ctx=False, price=None):
    """텍스트에서 할인율과 '최대/이상' 상한 표기 여부를 반환. (rate, is_upper)"""
    t = str(text or "")
    if not t:
        return None, False
    if not require_ctx and len(t) <= 160 and re.search(r"반값(?!\s*택배)", t):
        return 50, False
    for pat in PRICE_PAIR_PATTERNS:
        for m in pat.finditer(t):
            try:
                orig = int(m.group(1).replace(",", ""))
                sale = int(m.group(2).replace(",", ""))
            except Exception:  # noqa: BLE001
                continue
            if sale <= 0 or orig <= sale or orig > sale * 20:
                continue
            if price and sale != price:
                continue  # 딜의 판매가와 다른 가격쌍은 근거로 쓰지 않는다
            rate = int(round((1 - sale / orig) * 100))
            if 5 <= rate <= 90:
                return rate, False
    for m in DISC_PCT_RE.finditer(t):
        rate = int(round(float(m.group(1))))
        if not (5 <= rate <= 90):
            continue
        after = t[m.end():m.end() + 10]
        before = t[max(0, m.start() - 10):m.start()]
        if DISC_NEG_AFTER.search(after) or DISC_NEG_BEFORE.search(before):
            continue
        if require_ctx and not DISC_CTX_RE.search(t[max(0, m.start() - 14):m.end() + 14]):
            continue
        upper = bool(DISC_UPPER_BEFORE_RE.search(before) or DISC_UPPER_AFTER_RE.search(after))
        return rate, upper
    return None, False


def _price_pair_evidence(text, price=None):
    """'정가 X원 → Y원' / 'X원 -> Y원' 형태의 명시적 가격쌍. (original_price, discount_rate)"""
    t = str(text or "")
    for pat in PRICE_PAIR_PATTERNS:
        for m in pat.finditer(t):
            try:
                orig = int(m.group(1).replace(",", ""))
                sale = int(m.group(2).replace(",", ""))
            except Exception:  # noqa: BLE001
                continue
            if sale <= 0 or orig <= sale or orig > sale * 20:
                continue
            if price and sale != price:
                continue  # 딜의 판매가와 다른 가격쌍은 근거로 쓰지 않는다
            rate = int(round((1 - sale / orig) * 100))
            if 3 <= rate <= 90:
                return orig, rate
    return None, None


def original_price_from_rate(price, rate, text=None):
    """price와 할인율(%)이 모두 확인되면 정가를 백원 단위 반올림으로 역산. 근거가 약하면 None."""
    try:
        price = int(price or 0)
        rate = int(round(float(rate)))
    except Exception:  # noqa: BLE001
        return None
    if price <= 0 or not (3 <= rate <= 90):
        return None
    t = str(text or "")
    for m in DISC_PCT_RE.finditer(t):
        r = int(round(float(m.group(1))))
        if r != rate:
            continue
        before = t[max(0, m.start() - 10):m.start()]
        after = t[m.end():m.end() + 10]
        if DISC_UPPER_BEFORE_RE.search(before) or DISC_UPPER_AFTER_RE.search(after):
            return None  # '최대 N%~' 는 이 상품의 할인율이라는 보장이 없다
    if PRICE_FROM_RE.search(t):
        return None  # 'N원 부터' 시작가는 대표 가격이 아니다
    cand = int(round((price / (1 - rate / 100.0)) / 100.0)) * 100
    if cand <= price or cand > price * 20:
        return None
    calc = int(round((1 - price / cand) * 100))
    if 3 <= calc <= 90 and abs(calc - rate) <= 2:
        return cand
    return None


def extract_price_evidence(title=None, body=None, price=None):
    """제목 → 본문 순으로 근거 있는 (original_price, discount_rate) 반환. 지어내지 않음."""
    t_title = str(title or "")
    t_body = str(body or "")
    # 1) 명시적 가격쌍 (정가 X원 → Y원, X원 -> Y원)
    for t in (t_title, t_body):
        if not t:
            continue
        orig, rate = _price_pair_evidence(t, price)
        if orig:
            return orig, rate
    # 2) '정가/원가/정상가… X원' 라벨을 판매가와 대조
    for t in (t_title, t_body):
        if not t:
            continue
        for m in ORIG_LABEL_RE.finditer(t):
            try:
                orig = int(m.group(1).replace(",", ""))
            except Exception:  # noqa: BLE001
                continue
            if not price or orig <= price or orig > price * 20:
                continue
            rate = int(round((1 - price / orig) * 100))
            if 3 <= rate <= 90:
                return orig, rate
    # 3) 할인율(%) 근거 → 정가 역산 (제목 완화 → 본문 문맥 필수)
    rate, upper = _discount_pct_info(t_title, require_ctx=False, price=price)
    src = t_title
    if rate is None and t_body:
        rate, upper = _discount_pct_info(t_body, require_ctx=True, price=price)
        src = t_body
    if rate is not None:
        orig = None if upper else original_price_from_rate(price, rate, src)
        return orig, rate
    return None, None


def freshness_mult(age_h):
    """최근 24~48시간 내 따끈한 딜에 높은 최신성 가중치, 오래된 딜은 감쇠."""
    if age_h is None:
        return 0.7
    if age_h <= 6:
        return 1.65
    if age_h <= 12:
        return 1.55
    if age_h <= 24:
        return 1.40
    if age_h <= 36:
        return 1.25
    if age_h <= 48:
        return 1.12
    if age_h <= 72:
        return 0.95
    if age_h <= 96:
        return 0.78
    if age_h <= 120:
        return 0.60
    return 0.45


def deal_rank_score(d):
    """대중 수요(압축된 인기도) + 숨은 꿀딜 보너스(할인율·키워드·100원딜) × 최신성·대중 카테고리·제휴 몰 가중치."""
    up = d.get("upvotes") or 0
    cm = d.get("comments") or 0
    vw = d.get("views") or 0
    base = 3 * min(up, 50) + 0.5 * min(cm, 100) + min(vw, 20000) / 1000 + (3 if d.get("fire") else 0)
    # 인기도는 제곱근으로 압축 → 추천 3~5개 신생 딜도 상단 경쟁 가능
    pop = math.sqrt(max(base, 0.0)) * 13
    bonus = 0.0
    disc = d.get("discount_rate") or 0
    if disc >= 40:
        bonus += 26 + min(disc - 40, 45) * 0.4
    elif disc >= 20:
        bonus += 8 + (disc - 20) * 0.7
    elif disc >= 10:
        bonus += (disc - 10) * 0.6
    title = d.get("title") or ""
    hits = len({m.group(0).strip().lower() for m in GEM_PAT.finditer(title)})
    bonus += min(hits, 3) * 6
    if d.get("cat") == "won100":
        bonus += 10
    age = d.get("age_hours")
    if age is not None and age <= 12:
        bonus += 8
    mult = freshness_mult(age) * POPULAR_CAT_MULT.get(d.get("cat"), 1.0)
    if d.get("store") in AFFILIATE_STORES:
        mult *= 1.12
    d["base_score"] = round(base, 1)
    score = (pop + bonus) * mult
    if d.get("is_affiliate"):
        score += AFFILIATE_RANK_BONUS  # 제휴 딜 랭킹 우선 배치 (+15)
    return round(score, 1)


def evaluate(d, now, window_hours=MAX_AGE_HOURS):
    """프로토타입 검증 규칙(REPORT.md §6)에 니치 제외·숨은 꿀딜 완화 규칙을 더한다."""
    reasons = []
    posted = datetime.fromisoformat(d["posted_at"]) if d.get("posted_at") else None
    age_h = round((now - posted).total_seconds() / 3600, 1) if posted else None
    d["age_hours"] = age_h
    title = d.get("raw_title") or ""
    is_ad = bool(AD_PAT.search(title)) or d.get("category") == "바이럴🤬"
    if d["source"] == "clien" and d.get("category") == "이벤트정보":
        is_ad = True  # 앱 무료/리딤·게임 무료 — '핫딜'이 아니라 이벤트 정보
    ended = bool(d.get("sold_out")) or bool(END_PAT.search(title))
    niche = is_niche_deal(title, d.get("category"))
    junk = bool(JUNK_DEAL_PAT.search(title))
    d["is_ad"] = is_ad
    d["is_ended"] = ended
    d["is_niche"] = niche
    d["is_junk"] = junk
    up = d.get("upvotes") or 0
    cm = d.get("comments") or 0
    vw = d.get("views") or 0
    disc = extract_discount_rate(title)
    ev_orig, ev_rate = extract_price_evidence(title, None, d.get("price_krw"))
    if ev_orig:
        d["original_price"] = ev_orig
        if ev_rate is not None:
            disc = ev_rate
    else:
        d["original_price"] = None
        if ev_rate is not None and disc is None:
            disc = ev_rate
    d["discount_rate"] = disc
    d["score"] = round(3 * min(up, 50) + 0.5 * min(cm, 100) + min(vw, 20000) / 1000 + (3 if d.get("fire") else 0), 1)
    gem = (disc or 0) >= 30 or bool(GEM_PAT.search(title)) or bool(FREE_RE.search(title))
    fresh = age_h is not None and age_h <= 24
    ok = True
    if is_ad:
        ok = False
        reasons.append("광고/이벤트 정보")
    if ended:
        ok = False
        reasons.append("품절/종료")
    if niche:
        ok = False
        reasons.append("니치/서브컬처 수집품 제외")
    if junk:
        ok = False
        reasons.append("비할인/낚시성 글 제외(금융·이벤트·홍보)")
    game = is_game_deal(title, d.get("store"), d.get("category"), d.get("url"), d.get("original_url"))
    d["is_game"] = game
    if game:
        ok = False
        reasons.append("게임/SW 딜 제외")
    # 저할인·가격 메리트 약한 딜은 정가·할인율 보강 후 최종 apply_genuine_filter 에서 거른다
    # (여기서는 참고 플래그만 남긴다)
    d["is_weak"] = bool(weak_deal_reason(d))
    if age_h is None:
        ok = False
        reasons.append("작성시각 없음")
    elif age_h > window_hours:
        ok = False
        reasons.append(f"{window_hours}시간 초과")
    if not d.get("price_krw"):
        ok = False
        reasons.append("가격 없음(0원/정보글)")
    elif is_bogus_cheap_deal(d):
        ok = False
        reasons.append("100원 미만 초저가(클릭·포인트 적립 잡딜) 제외")
    if d["source"] == "arca":
        strong = (up >= 5 or d.get("fire") or cm >= 15) and cm >= 3
        hidden = (up >= 2 or cm >= 2) and age_h is not None and age_h <= 36 and (gem or (disc or 0) >= 40)
        if not (strong or hidden):
            ok = False
            reasons.append("추천 5·댓글 15 미만(숨은 딜 조건도 미달)")
    elif d["source"] == "clien":
        if not (up >= 3 or cm >= 5 or (up >= 2 and fresh) or (gem and up >= 1 and age_h is not None and age_h <= 36)):
            ok = False
            reasons.append("추천 3·댓글 5 미만")
    elif d["source"] == "dealbada":
        if not (vw >= 200 or gem or up >= 1):
            ok = False
            reasons.append("조회 200 미만")
    elif d["source"] == "dogdrip":
        # 인기글(추천) + 숨은 꿀딜(갓 올라온 알짜·할인율·키워드) 모두 수용
        hidden = age_h is not None and age_h <= 12
        if not (up >= 2 or cm >= 2 or hidden or (gem and age_h is not None and age_h <= 36) or up >= 1):
            ok = False
            reasons.append("개드립 인기·최신 기준 미달")
        if age_h is not None and age_h > 48 and up < 1:
            ok = False
            reasons.append("개드립 오래된 무추천 글")
    elif d["source"] == "bbasak":
        # 빠삭은 추천 표시가 없어 조회수·신선도·꿀딜 신호로 판단
        if not (vw >= 30 or gem or (age_h is not None and age_h <= 24)):
            ok = False
            reasons.append("빠삭 조회 30·최신 기준 미달")
    d["genuine"] = ok
    d["reject_reasons"] = reasons
    return d


def finalize_price_fields(d):
    """제목·정가·할인율을 서로 맞춘다(3~90%만 인정, 근거 없는 값 제거). 필터·출력 단계에서 같은 규칙으로 재적용."""
    price = d.get("price")
    title_text = d.get("title") or ""
    title_orig, title_ev_rate = extract_price_evidence(title_text, None, price)
    title_rate = extract_discount_rate(title_text)
    if title_orig:
        if d.get("price_source") and d.get("original_price") != title_orig:
            d.pop("price_source", None)  # 제목 원문 정가가 우선 — API·몰 출처 표시 제거
        d["original_price"] = title_orig
        if title_ev_rate is not None:
            title_rate = title_ev_rate
    if title_rate:
        d["discount_rate"] = title_rate
    elif "discount_rate" not in d:
        d["discount_rate"] = None
    # 정가·판매가가 모두 있으면 할인율을 다시 계산해 서로 맞춘다(3~90%만 인정)
    orig = d.get("original_price")
    if orig is not None and price:
        try:
            orig = int(orig)
        except Exception:  # noqa: BLE001
            orig = None
        if orig and orig > price and orig <= price * 20:
            calc = int(round((1 - price / orig) * 100))
            if 3 <= calc <= 90:
                d["original_price"] = orig
                d["discount_rate"] = calc
            else:
                d["original_price"] = None
                d.pop("price_source", None)
        else:
            d["original_price"] = None
            d.pop("price_source", None)
    else:
        d["original_price"] = None
        d.pop("price_source", None)
    # 할인율만 확인된 경우(제목·본문 %) price로 정가를 백원 단위 역산 — 상한/시작가 표기는 제외
    if d.get("original_price") is None and d.get("discount_rate") and price:
        cand = original_price_from_rate(price, d["discount_rate"], title_text)
        if cand:
            d["original_price"] = cand
            d["discount_rate"] = int(round((1 - price / cand) * 100))
            d.pop("price_source", None)
    if "original_price" not in d:
        d["original_price"] = None
    return d


def apply_genuine_filter(deals, aff_map=None):
    """진짜 상품 특가 정제 + 제휴 우선 필터.

    - 개드립(dogdrip) 소스 제외
    - 꽁으로·꽁돈·적금·계좌·개설·체크카드·신용카드 발급·가입 이벤트·응모·무료나눔·추천인·초대코드·설문,
      오프라인 추첨·래플·타겟/개인화 쿠폰·항공권/숙박·체험단/모집·사전예약 등 비할인/낚시성 제목 제외
    - 화이트리스트 공식 쇼핑몰 직행 original_url이 없는 딜(블랙리스트·홈·기획전·카테고리·게이트 URL 포함)은 전면 제외
    - 제휴 딜(affiliate_links.json 매칭 또는 쿠팡·링크프라이스 승인 몰)은 최소 품질 하한을 충족할 때만 유지:
      추천 2 이상 OR 댓글 4 이상 OR (할인율 15% 이상 & 정가>판매가)
      OR (딜바다·빠삭처럼 표결이 없는 게시판 & 조회 1,500 이상)  (filter_tier="affiliate")
    - 비제휴 쇼핑몰 딜은 추천 8 이상 OR 댓글 15 이상 OR (할인율 15% 이상 & 정가>판매가)만 유지.
      단, 투표 없는 게시판에서 할인율만으로 통과하는 글은 조회 1,500 이상도 함께 요구한다.
    """
    kept = []
    excluded = {"dogdrip_source": 0, "game_sw": 0, "junk_title": 0, "low_price": 0, "weak_deal": 0,
                "no_original_url": 0, "affiliate_low_quality": 0, "non_affiliate_strict_cut": 0}
    non_affiliate_passed = 0
    non_affiliate_by = {"upvotes": 0, "comments": 0, "discount": 0}
    affiliate_n = 0
    affiliate_by = {"upvotes": 0, "comments": 0, "discount": 0, "views": 0}
    for d in deals:
        title = d.get("title") or ""
        aff = is_affiliate_deal(d, aff_map)
        d["is_affiliate"] = aff
        if d.get("source") == "dogdrip":
            excluded["dogdrip_source"] += 1
            continue
        if is_game_deal(title, d.get("store"), d.get("category_raw"), d.get("url"), d.get("original_url")):
            excluded["game_sw"] += 1
            continue
        if JUNK_DEAL_PAT.search(title):
            excluded["junk_title"] += 1
            continue
        if is_bogus_cheap_deal(d):
            excluded["low_price"] += 1
            continue
        if not (d.get("original_url") and original_url_allowed(d.get("original_url"))):
            excluded["no_original_url"] += 1
            continue
        if weak_deal_reason(d):
            excluded["weak_deal"] += 1
            continue
        up = d.get("upvotes") or 0
        cm = d.get("comments") or 0
        vw = d.get("views") or 0
        disc = d.get("discount_rate") or 0
        orig = d.get("original_price")
        price = d.get("price")
        vote_less = d.get("source") in VOTE_LESS_SOURCES
        views_ok = vote_less and vw >= VOTE_LESS_MIN_VIEWS
        if aff:
            verified_discount = bool(disc >= AFFILIATE_MIN_DISCOUNT and orig and price and orig > price)
            by_up = up >= AFFILIATE_MIN_UPVOTES
            by_cm = cm >= AFFILIATE_MIN_COMMENTS
            if by_up:
                affiliate_by["upvotes"] += 1
            if by_cm:
                affiliate_by["comments"] += 1
            if verified_discount:
                affiliate_by["discount"] += 1
            if views_ok:
                affiliate_by["views"] += 1
            if by_up or by_cm or verified_discount or views_ok:
                d["filter_tier"] = "affiliate"
                affiliate_n += 1
                kept.append(d)
            else:
                excluded["affiliate_low_quality"] += 1
            continue
        verified_discount = bool(disc >= NON_AFFILIATE_MIN_DISCOUNT and orig and price and orig > price)
        by_up = up >= NON_AFFILIATE_MIN_UPVOTES
        by_cm = cm >= NON_AFFILIATE_MIN_COMMENTS
        # 투표·댓글이 없는 게시판에서 할인율만으로 통과하는 무반응 글은 조회수 최소선도 넘어야 한다
        by_disc = verified_discount and (not vote_less or views_ok)
        if by_up:
            non_affiliate_by["upvotes"] += 1
        if by_cm:
            non_affiliate_by["comments"] += 1
        if by_disc:
            non_affiliate_by["discount"] += 1
        if by_up or by_cm or by_disc:
            d["filter_tier"] = "non_affiliate"
            non_affiliate_passed += 1
            kept.append(d)
        else:
            excluded["non_affiliate_strict_cut"] += 1
    total = len(kept)
    stats = {
        "kept": total,
        "affiliate": affiliate_n,
        "non_affiliate": non_affiliate_passed,
        "affiliate_ratio": round(affiliate_n / total, 4) if total else 0.0,
        "affiliate_passed_by": affiliate_by,
        "non_affiliate_passed_by": non_affiliate_by,
        "excluded": excluded,
        "rules": {
            "requires_original_url_whitelist": True,
            "dogdrip_excluded": True,
            "game_sw_excluded": True,
            "min_deal_discount": MIN_DEAL_DISCOUNT,
            "low_discount_keep_price": LOW_DISCOUNT_KEEP_PRICE,
            "weak_deal_max_price": WEAK_DEAL_MAX_PRICE,
            "weak_deal_min_upvotes": WEAK_DEAL_MIN_UPVOTES,
            "weak_deal_min_comments": WEAK_DEAL_MIN_COMMENTS,
            "low_discount_min_upvotes": LOW_DISCOUNT_MIN_UPVOTES,
            "affiliate_min_upvotes": AFFILIATE_MIN_UPVOTES,
            "affiliate_min_comments": AFFILIATE_MIN_COMMENTS,
            "affiliate_min_discount_rate": AFFILIATE_MIN_DISCOUNT,
            "vote_less_sources": list(VOTE_LESS_SOURCES),
            "vote_less_min_views": VOTE_LESS_MIN_VIEWS,
            "non_affiliate_min_upvotes": NON_AFFILIATE_MIN_UPVOTES,
            "non_affiliate_min_comments": NON_AFFILIATE_MIN_COMMENTS,
            "non_affiliate_min_discount_rate": NON_AFFILIATE_MIN_DISCOUNT,
            "affiliate_rank_bonus": AFFILIATE_RANK_BONUS,
            "min_real_product_price": MIN_REAL_PRODUCT_PRICE,
        },
    }
    return kept, stats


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
    body = ""
    ci = t.find('class="article-content')
    if ci == -1:
        ci = t.find('class="fr-view')
    if ci != -1:
        tail = t[ci:ci + 24000]
        for stop in ("<div class=\"vote-area\"", "id=\"vote\"", "<div class=\"article-menu"):
            si = tail.find(stop)
            if si != -1:
                tail = tail[:si]
                break
        body = clean(tail)[:4000]
    return {"original_url": link, "detail_store": field("쇼핑몰"), "detail_price": field("가격"),
            "detail_delivery": field("배송비"), "detail_name": field("상품명"), "body": body}


def dogdrip_detail(url):
    """개드립 핫딜 상세 — extra-value 테이블(링크·쇼핑몰·상품명·가격·배송비)과 본문."""
    r = http_get(url)
    if r["status"] != 200:
        return None
    t = r["text"]

    def extra(label):
        m = re.search(r"<th[^>]*>\s*" + label + r"[^<]*</th>\s*<td[^>]*>(.*?)</td>", t, re.S)
        return clean(m.group(1)) if m else None

    m_link = re.search(r'<th[^>]*class="affiliate-link-th"[^>]*>.*?</th>\s*<td[^>]*>\s*<a href="([^"]+)"', t, re.S)
    if not m_link:
        m_link = re.search(r'<th[^>]*>\s*링크\b.*?</th>\s*<td[^>]*>\s*<a href="([^"]+)"', t, re.S)
    link = H.unescape(m_link.group(1)).strip() if m_link else None
    if link and not re.match(r"^https?://", link, re.I):
        link = None
    if link and re.search(r"^https?://(www\.)?dogdrip\.net", link, re.I):
        link = None
    body = ""
    m_body = re.search(r'<div class="document_\d+_\d+[^"]*">(.*?)</div>\s*<!--AfterDocument', t, re.S)
    if m_body:
        body = clean(m_body.group(1))[:4000]
    return {"original_url": link, "detail_store": extra("쇼핑몰"), "detail_price": extra("가격"),
            "detail_delivery": extra("배송비"), "detail_name": extra("상품명"), "body": body}


def bbasak_detail(url):
    """빠삭 상세 — '링크 :' 구매 링크와 view_content 본문·상품명·가격."""
    r = http_get(url)
    if r["status"] != 200:
        return None
    t = r["text"]
    m_link = re.search(r'<p class="link1"[^>]*>\s*링크\s*:\s*<a href="([^"]+)"', t, re.S)
    link = H.unescape(m_link.group(1)).strip() if m_link else None
    if link and not re.match(r"^https?://", link, re.I):
        link = None
    if link and re.search(r"^https?://(www\.)?bbasak\.com", link, re.I):
        link = None

    def field(label):
        m = re.search(r'<li><span class="titTxt">' + label + r'</span>(.*?)</li>', t, re.S)
        return clean(m.group(1)) if m else None

    body = ""
    ci = t.find('<div id="view_content">')
    if ci != -1:
        tail = t[ci:ci + 24000]
        tail = re.sub(r"<script.*?</script>", " ", tail, flags=re.S)
        body = clean(tail)[:4000]
    dprice = field("가격")
    return {"original_url": link, "detail_store": None, "detail_price": (dprice + "원") if dprice and dprice.isdigit() else dprice,
            "detail_delivery": None, "detail_name": field("상품명"), "body": body}


def dealbada_detail(url):
    """딜바다 상세 — 관련링크(section#bo_v_link)의 구매 링크와 본문."""
    r = http_get(url, timeout=30)
    if r["status"] != 200:
        return None
    t = r["text"]
    link = None
    m = re.search(r'<section id="bo_v_link">(.*?)</section>', t, re.S)
    if m:
        seg = m.group(1)
        # 실제 주소는 <strong>https://…</strong> 텍스트에 있고 href는 딜바다 link.php 프록시인 경우가 많다
        lm = re.search(r'<strong>\s*(https?://[^<\s]+)\s*</strong>', seg) or re.search(r'(https?://[^\s<>"\']+)', seg)
        if not lm:
            lm = re.search(r'href=["\']([^"\']+)["\']', seg)
        if lm:
            link = H.unescape(lm.group(1)).strip()
    if link and not re.match(r"^https?://", link, re.I):
        link = None
    if link and re.search(r"^https?://(www\.)?dealbada\.com", link, re.I):
        link = None
    body = ""
    i = t.find('id="bo_v_con"')
    if i != -1:
        tail = t[i:i + 24000]
        for stop in ("<!-- } 본문 내용 끝 -->", 'id="bo_v_link"', "class=\"share_container\""):
            si = tail.find(stop)
            if si != -1:
                tail = tail[:si]
                break
        body = clean(tail)[:4000]
    return {"original_url": link, "detail_store": None, "detail_price": None,
            "detail_delivery": None, "detail_name": None, "body": body}


def clien_detail(url):
    """클리앙 알뜰구매 상세 — '구매링크' 첨부(없으면 본문 첫 외부 링크)와 본문."""
    r = http_get(url)
    if r["status"] != 200:
        return None
    t = r["text"]
    link = None
    m = re.search(r'<p class="attached">(.*?)</p>', t, re.S)
    if m:
        lm = re.search(r'href="([^"]+)"', m.group(1))
        if lm:
            link = H.unescape(lm.group(1)).strip()
    if not link:
        ci = t.find('<div class="content">')
        if ci != -1:
            for lm in re.finditer(r'href="(https?://[^"]+)"', t[ci:ci + 20000]):
                cand = H.unescape(lm.group(1)).strip()
                if not re.search(r"^https?://([a-z0-9-]+\.)*clien\.net", cand, re.I):
                    link = cand
                    break
    if link and not re.match(r"^https?://", link, re.I):
        link = None
    if link and re.search(r"^https?://([a-z0-9-]+\.)*clien\.net", link, re.I):
        link = None
    body = ""
    ci = t.find('<div class="content">')
    if ci != -1:
        tail = t[ci:ci + 24000]
        tail = re.sub(r"<script.*?</script>", " ", tail, flags=re.S)
        body = clean(tail)[:4000]
    return {"original_url": link, "detail_store": None, "detail_price": None,
            "detail_delivery": None, "detail_name": None, "body": body}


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
    "카카오톡 톡딜": "톡딜", "톡딜": "톡딜", "카카오쇼핑": "카카오쇼핑", "CJ온스타일": "CJ온스타일",
    "네이버 스토어": "네이버", "공홈": "자사몰", "공식몰": "자사몰", "토스": "토스쇼핑", "iherb": "iHerb", "하프클럽": "하프클럽",
    "하프클럽닷컴": "하프클럽", "kt쇼핑라운지": "KT쇼핑라운지", "29cm": "29CM", "cjmall": "CJ온스타일",
}

STORE_INFER = [
    ("알리익스프레스", ("알리익스프레스", "알리")), ("테무", ("테무",)), ("아마존", ("아마존",)),
    ("쿠팡", ("쿠팡", "로켓배송", "로켓특가")), ("네이버", ("네이버",)), ("지마켓", ("지마켓", "G마켓")),
    ("11번가", ("11번가",)), ("위메프", ("위메프",)), ("티몬", ("티몬",)), ("무신사", ("무신사",)),
    ("올리브영", ("올리브영",)), ("다이소", ("다이소",)), ("이마트", ("이마트",)), ("컬리", ("컬리",)),
    ("스팀", ("스팀", "steam")), ("SSG", ("SSG", "쓱")), ("롯데온", ("롯데온",)), ("하이마트", ("하이마트",)),
    ("톡딜", ("톡딜",)), ("CJ온스타일", ("CJ온스타일",)), ("iHerb", ("iherb", "아이허브")), ("하프클럽", ("하프클럽",)),
    ("빠삭", ("빠삭",)), ("개드립", ("개드립",)),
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
    # 커뮤니티 잡태그 제거: (사진있음)·[사진있음]·(끌올)·[끌올]·(스압)·[스압]·(수정)·(재업) 등
    t = strip_junk_tags(t)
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
    return re.sub(r"\s+", " ", t).strip() or strip_junk_tags(clean(raw_title or ""))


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

# ── original_url 안전장치 — 검증된 쇼핑몰·공식 브랜드·플랫폼 화이트리스트 ──────────
# 피싱/사기 사이트가 original_url로 직접 연결되는 것을 막기 위해, 화이트리스트 호스트만
# original_url로 채운다. 단축 URL·낯선 개인 도메인은 비워서 사용자가 원문 커뮤니티 글과
# 댓글 검증을 거쳐 판단하게 한다.
ORIGINAL_URL_WHITELIST = (
    # 주요 쇼핑몰·플랫폼
    "coupang.com", "gmarket.co.kr", "auction.co.kr", "11st.co.kr", "lotteon.com", "ssg.com", "emart.ssg.com",
    "naver.com", "smartstore.naver.com", "brand.naver.com", "shopping.naver.com",
    "kakao.com", "shopping.toss.im", "toss.shopping", "aliexpress.com", "amazon.com", "amazon.co.jp",
    "steampowered.com", "cjthemarket.com", "e-himart.co.kr", "hmall.com", "kurly.com", "oliveyoung.co.kr",
    "musinsa.com", "ohou.se", "yes24.com", "kyobobook.co.kr", "ypbooks.co.kr", "wconcept.co.kr",
    "pulmuone.co.kr", "iherb.com", "lotteimall.com", "nsmall.com", "gongyoungshop.kr", "wingeat.com",
    "lenovo.com", "samsung.com", "lge.co.kr", "apple.com", "mcdonalds.co.kr", "kfc.com", "fanatical.com",
    "humblebundle.com", "epicgames.com", "nintendo.co.kr", "playstation.com", "klook.com", "agoda.com",
    "yanolja.com", "myrealtrip.com", "kkday.com", "shein.com", "qoo10.com",
    # 이미 제휴 변환된 링크
    "link.coupang.com", "click.linkprice.com", "s.click.aliexpress.com",
)
# 화이트리스트 도메인(naver.com 등)의 하위라도 상품 구매 링크가 아닌 포인트 적립·앱테크 정보 페이지는
# original_url로 허용하지 않는다. (예: 퀘이사존 '네이버페이 적립 …/쇼핑라이브/… 종합 차트' → point.pay.naver.com)
ORIGINAL_URL_BLACKLIST = (
    "point.pay.naver.com",
    # 2026-12-20 전수 감사 보강 — naver.com·gmarket.co.kr·samsung.com·apple.com 의 넓은 화이트리스트를
    # 타고 통과하던 비상품 페이지 (블로그·카페·항공권·쇼핑라이브·기획전·스트리밍 프론트)
    "blog.naver.com",          # m.blog.naver.com 포함 — 오프라인 추첨판매 안내
    "cafe.naver.com",          # m.cafe.naver.com 포함 — 카페 글
    "flight.naver.com",        # 항공권 검색
    "shoppinglive.naver.com",  # 쇼핑라이브 방송
    "rpp.gmarket.co.kr",       # G마켓 기획전(?exhib=)
    "tv.apple.com",            # Apple TV 스토어 프론트(단건 상품 페이지 아님)
    "shop.coupang.com",        # 2026-12-27 — 쿠팡 파트너스 브랜드숍 랜딩(shop.coupang.com/belkin 등). 뽐뿌 상세 배너가 상품 링크로 오수집됨
)
# 화이트리스트 도메인의 하위라도 호스트 라벨이 이벤트·기획전 전용이면 상품 페이지가 아니다.
# (event.gmarket.co.kr · promotion.11st.co.kr · m.event.naver.com 등)
ORIGINAL_URL_EVENT_LABELS = ("event", "promotion")
# 호스트는 화이트리스트여도 경로가 단건 상품 페이지가 아닌 경우(기획전·카테고리·로그인 게이트)
ORIGINAL_URL_BLACKLIST_PATH_FRAGMENTS = ("/display/shop/", "/member/gate/", "/category/")
# 정체불명 단축 URL — 화이트리스트에 없어도 명시적으로 차단한다.
SHORT_URL_HOSTS = {
    "bit.ly", "www.bit.ly", "me2.do", "tinyurl.com", "www.tinyurl.com", "t.co", "goo.gl", "is.gd", "cutt.ly",
    "vo.la", "han.gl", "buly.kr", "url.kr", "linktw.in", "ow.ly", "buff.ly", "rebrand.ly", "naver.me",
}
# 쿠팡 호스트라도 단건 상품 페이지(/vp/products/<id> · /vm/products/<id> · /products/<id>)만 original_url로
# 허용한다. 쿠팡 파트너스 브랜드숍·기획전·홈 랜딩(예: http://shop.coupang.com/belkin — 2026-12-23~25
# 뽐뿌 상세페이지 배너가 상품 링크로 잘못 저장된 사고)은 coupang.com 하위 도메인이라는 이유만으로
# 화이트리스트를 통과해 왔다. 제휴 변환 링크 link.coupang.com 은 이 검사에서 제외한다.
COUPANG_PRODUCT_PATH_RE = re.compile(r"/products/\d+", re.I)


def _host_blacklisted(host):
    """ORIGINAL_URL 블랙리스트 호스트(하위 도메인 포함) 또는 event./promotion. 전용 호스트인가."""
    h = (host or "").lower().rstrip(".")
    if _host_in(h, ORIGINAL_URL_BLACKLIST):
        return True
    labels = h.split(".")
    # 최상위 2개 라벨(예: gmarket.co.kr)을 뺀 서브도메인 라벨만 검사
    return any(lbl in ORIGINAL_URL_EVENT_LABELS for lbl in labels[:-2])


def original_url_allowed(url):
    """original_url로 써도 되는 검증된 호스트인가(화이트리스트 + 블랙리스트·단축 URL·비상품 경로 차단)."""
    try:
        p = urlparse.urlparse(str(url or "").strip())
    except Exception:  # noqa: BLE001
        return False
    if p.scheme.lower() not in ("http", "https"):
        return False
    host = (p.hostname or "").lower().rstrip(".")
    if not host or host in SHORT_URL_HOSTS or host in ("localhost",):
        return False
    if _host_blacklisted(host):
        return False
    path_low = (p.path or "").lower()
    if path_low in ("", "/"):
        return False  # 홈페이지(예: www.mcdonalds.co.kr/)는 단건 상품 페이지가 아니다
    if any(frag in path_low for frag in ORIGINAL_URL_BLACKLIST_PATH_FRAGMENTS):
        return False  # 기획전·카테고리·로그인 게이트 페이지
    if (host == "coupang.com" or host.endswith(".coupang.com")) and host != "link.coupang.com":
        if not COUPANG_PRODUCT_PATH_RE.search(path_low):
            return False  # 쿠팡 브랜드숍·기획전·홈 랜딩은 단건 상품 페이지가 아니다
    if "exhib=" in (p.query or "").lower():
        return False  # G마켓 기획전(exhib) 파라미터
    try:
        if p.port not in (None, 80, 443):
            return False
    except ValueError:
        return False
    return any(host == dom or host.endswith("." + dom) for dom in ORIGINAL_URL_WHITELIST)


def sanitize_original_url(url):
    """화이트리스트에 없는 original_url은 빈 문자열로 비운다."""
    return url if original_url_allowed(url) else ""


def _host_in(host, domains):
    h = (host or "").lower().rstrip(".")
    return any(h == d or h.endswith("." + d) for d in domains)


def is_affiliate_url(url, aff_map=None):
    """제휴 링크로 수익화할 수 있는 URL인가 — 매칭 존재, 쿠팡, 또는 링크프라이스 승인 몰."""
    u = str(url or "").strip()
    if not u:
        return False
    if aff_map and u in aff_map:
        return True
    try:
        host = (urlparse.urlparse(u).hostname or "").lower()
    except Exception:  # noqa: BLE001
        return False
    if _host_in(host, ("link.coupang.com", "click.linkprice.com")):
        return True
    return _host_in(host, AFFILIATE_APPROVED_DOMAINS)


def is_affiliate_deal(d, aff_map=None):
    """딜이 제휴 딜인가 — original_url이 제휴 매칭되거나 쿠팡·링크프라이스 승인 몰 상품."""
    if d.get("affiliate_url") or d.get("is_affiliate"):
        return True
    return is_affiliate_url(d.get("original_url") or "", aff_map)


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
    # 개드립·빠삭·인벤 등 추가 소스 카테고리
    "음식": "food", "식품": "food", "생활용품": "living", "전자제품": "digital", "전자": "digital",
    "pc/hw": "digital", "pc": "digital", "가전": "digital", "게임": "digital", "sw/게임": "digital",
    "화장품": "fashion", "상품권": "", "기타": "",
}
CAT_KEYS = ("won100", "food", "living", "digital", "fashion", "overseas")

# 기계식 키보드 스위치 이름(솜사탕축·딸기축 등)은 식품 키워드('사탕' 등)로 매칭하지 않는다.
KEY_SWITCH_RE = re.compile(
    r"(?:솜사탕|사탕|초코|초콜릿|딸기|바나나|우유|레몬|체리|복숭아|블루베리|포도|망고|사과|메론|수박|"
    r"아이스크림|밀크|카라멜|바닐라|요거트|커스터드|치즈|허니|꿀|민트|복분자|블랙베리|라즈베리|"
    r"코코넛|아몬드|피치|자몽|오렌지|청포도|샤인머스캣)\s*축(?![가-힣])",
    re.I,
)
# 컴퓨터·전자기기 대표 명사가 제목에 있으면 다른 카테고리 키워드(예: 커피머신의 '커피')보다 우선한다.
DIGITAL_STRONG_RE = re.compile(
    r"(키보드|키캡|마우스|모니터|노트북|컴퓨터|본체|그래픽카드|메인보드|\bcpu\b|\bram\b|\bssd\b|\bhdd\b|"
    r"공유기|라우터|스피커|사운드바|이어폰|헤드폰|헤드셋|충전기|보조배터리|태블릿|스마트폰|핸드폰|"
    r"스마트워치|스마트\s*워치|웹캠|마이크|프린터|스캐너|프로젝터|빔프로젝터|\btv\b|텔레비전|"
    r"냉장고|세탁기|건조기|에어컨|청소기|공기청정기|전자레인지|전자렌지|밥솥|커피머신|에어프라이어|"
    r"인덕션|제습기|가습기|선풍기|플레이스테이션|플스|닌텐도|스팀\s*덱)",
    re.I,
)


def classify_deal(store, title, url, raw_cat, feed, price, original_url=None):
    """7개 카테고리 중 하나로 분류 — 해외직구·알리 > 100원·무료체감 > 키워드 점수(+원문 카테고리 힌트)."""
    text = f"{store or ''} {title or ''}"
    low = text.lower()
    if feed in ("deal_oversea", "bbasak2") or OVERSEAS_RE.search(store or "") or (store or "") in ("알리익스프레스", "테무", "아마존", "큐텐", "쉬인"):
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
    # '솜사탕축' 같은 키보드 스위치 명칭은 식품 키워드('사탕')로 오분류되지 않게 먼저 지운다.
    kw_low = KEY_SWITCH_RE.sub(" ", low)
    for cat, words in KW.items():
        s = 0
        for w in words:
            if w.lower() in kw_low:
                s += 1
        scores[cat] = s
    if hint:
        scores[hint] += 2
    # 컴퓨터·전자기기 명사가 분명한 제목은 식품 키워드 1개와 동점이어도 디지털·가전으로 우선 분류한다.
    if DIGITAL_STRONG_RE.search(title or ""):
        scores["digital"] += 1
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
        # 모바일 캡처 상단 상태바가 썸네일에 남지 않도록 긴 스크린샷은 상단을 조금 덜어낸다.
        top = int(w * 0.04) if h > w * 1.15 else 0
        top = min(top, h - w)
        im = im.crop((0, top, w, top + w))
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


def _avif_dimensions(raw):
    """AVIF(ISOBMFF) 헤더의 ispe 박스에서 (width, height) 를 읽는다 — Pillow가 AVIF를 못 열 때 폴백."""
    if not raw or len(raw) < 32:
        return None
    if b"ftypavif" not in raw[:64]:
        return None
    i = raw.find(b"ispe")
    if i < 0 or i + 16 > len(raw):
        return None
    w = int.from_bytes(raw[i + 8:i + 12], "big")
    h = int.from_bytes(raw[i + 12:i + 16], "big")
    if 0 < w <= 20000 and 0 < h <= 20000:
        return w, h
    return None


def image_dimensions(raw):
    """이미지 바이트 → (width, height). 못 읽으면 None. (Pillow 우선, AVIF는 헤더 폴백)"""
    if not raw:
        return None
    if HAS_PIL:
        try:
            with Image.open(io.BytesIO(raw)) as im:
                return im.size
        except Exception:  # noqa: BLE001
            pass
    return _avif_dimensions(raw)


def thumbnail_dims_ok(raw, strict=True):
    """실제 해상도 검증 — 배지/아이콘 규격(짧은 변 100px 미만 또는 비율 2.2 초과)이면 False.

    해상을 읽을 수 없는 형식이면 기존 동작을 유지하도록 True(차단하지 않는다).
    """
    dims = image_dimensions(raw)
    if not dims:
        return True
    w, h = dims
    if w <= 0 or h <= 0:
        return False
    if not strict:
        return True
    if min(w, h) < THUMB_MIN_SIDE:
        return False
    if (max(w, h) / min(w, h)) > THUMB_MAX_ASPECT:
        return False
    return True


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
    """딜 썸네일을 data/img/<id>.jpg 로 저장하고 상대경로를 돌려준다. 실패 시 None.

    직수집 쇼핑몰(알리·지마켓·11번가·쿠팡 골드박스)은 내려받은 원본 이미지의 실제 해상도를
    Pillow(PIL.Image, AVIF는 헤더)로 검증해 짧은 변 100px 미만·비율 2.2 초과인 배지/아이콘
    이미지는 저장하지 않고 다음 후보 URL로 넘어간다. 통과하는 상품 사진이 없으면 None.
    """
    img_dir.mkdir(parents=True, exist_ok=True)
    big, small = thumb_urls_for(d)
    strict = str(d.get("source") or "") in STRICT_THUMB_SOURCES
    # 기존 파일이 있으면 그대로 사용 (엄격 대상 소스는 기존 파일도 해상도 검증)
    for ext in (".jpg", ".webp", ".png"):
        p = img_dir / (d["id"] + ext)
        if p.is_file() and p.stat().st_size > 0:
            if strict:
                try:
                    existing = p.read_bytes()
                except Exception:  # noqa: BLE001
                    existing = b""
                if existing and not thumbnail_dims_ok(existing, strict=True):
                    try:
                        p.unlink()
                    except Exception:  # noqa: BLE001
                        return "data/img/" + p.name
                    continue
            return "data/img/" + p.name
    urls = [big, small] if HAS_PIL else [small, big]
    raw = None
    for u in urls:
        if not u:
            continue
        try:
            candidate = http_get_bytes(u)
        except Exception:  # noqa: BLE001
            candidate = None
        if not candidate:
            continue
        if strict and not thumbnail_dims_ok(candidate, strict=True):
            continue  # 배지·아이콘 이미지는 저장하지 않고 다음 후보 URL 시도
        raw = candidate
        break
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


# ── 외부 정가 보강 (표준 HTTP · 차단 시 즉시 중단) ────────────────────────
NAVER_SHOP_SEARCH = "https://search.shopping.naver.com/search/all?query="
EXTERNAL_PRICE_BLOCK_STATUS = {403, 418, 429, 503}


def _product_tokens(s):
    s = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", str(s or "").lower())
    s = re.sub(r"[^0-9a-z가-힣]+", " ", s)
    noise = {"무료배송", "무료", "최대", "할인", "세일", "특가", "핫딜", "대란", "떨이", "쿠폰", "적립",
             "역대가", "초특가", "한정", "수량", "오늘", "마감", "임박", "판매"}
    return {tok for tok in s.split() if len(tok) >= 2 and tok not in noise}


def naver_shopping_original_price(title, price, timeout=15):
    """네이버 쇼핑 검색에서 상품명이 정확히 매칭되고 정가가 판매가보다 큰 경우만 정가를 반환.

    차단(403/418/429 등)이면 {'blocked': True}로 알려 무리하지 않게 한다.
    """
    query = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", str(title or ""))
    query = re.sub(r"\s+", " ", query).strip()
    if not query:
        return {"blocked": False, "original_price": None}
    r = http_get(NAVER_SHOP_SEARCH + urlparse.quote(query), timeout=timeout)
    if r["status"] in EXTERNAL_PRICE_BLOCK_STATUS:
        return {"blocked": True, "status": r["status"], "original_price": None}
    if r["status"] != 200:
        return {"blocked": False, "status": r["status"], "original_price": None}
    t = r["text"]
    want = _product_tokens(query)
    if len(want) < 2:
        return {"blocked": False, "status": 200, "original_price": None}
    best = None
    for m in re.finditer(r'"productName"\s*:\s*"([^"]{2,120})"', t):
        have = _product_tokens(m.group(1))
        if not have:
            continue
        overlap = len(want & have)
        if overlap < 2 or overlap / len(want) < 0.6:
            continue  # 상품명이 정확히 매칭될 때만
        window = t[max(0, m.start() - 400):m.end() + 600]
        pm = re.search(r'"originalPrice"\s*:\s*"?([\d,]{3,})"?', window)
        sp = re.search(r'"price"\s*:\s*"?([\d,]{3,})"?', window)
        if not pm:
            continue
        try:
            op = int(pm.group(1).replace(",", ""))
            sale = int(sp.group(1).replace(",", "")) if sp else (price or 0)
        except Exception:  # noqa: BLE001
            continue
        if price and op > price and op > sale and op <= price * 20:
            best = op
            break
    return {"blocked": False, "status": 200, "original_price": best}


def enrich_original_prices(deals, limit=56, delay=0.3, log=None):
    """원문 근거가 없는 인기 딜 상위 N건만 네이버 쇼핑에서 정가를 조회(0.3초 간격).

    차단되면 즉시 중단하고 원문 기반 값만 사용한다. 정가를 채운 건수 반환.
    """
    cands = [d for d in sorted(deals, key=lambda x: -float(x.get("score") or 0))
             if not d.get("original_price") and d.get("price") and d.get("title")]
    cands = cands[:max(0, int(limit))]
    filled = tried = 0
    for i, d in enumerate(cands):
        if i:
            time.sleep(delay)
        tried += 1
        try:
            res = naver_shopping_original_price(d["title"], d["price"])
        except Exception as e:  # noqa: BLE001
            if log:
                log(f"[price] external lookup error {e!r} — 중단")
            break
        if res.get("blocked"):
            if log:
                log(f"[price] external lookup blocked (HTTP {res.get('status')}) — 원문 기반만 사용")
            break
        op = res.get("original_price")
        if op and op > d["price"]:
            calc = int(round((1 - d["price"] / op) * 100))
            if 3 <= calc <= 90:
                d["original_price"] = op
                d["discount_rate"] = calc
                filled += 1
                if log:
                    log(f"[price] {tried:2d} {d['title'][:40]} → 정가 {op:,}원 ({calc}%)")
    if log:
        log(f"[price] external tried={tried} filled={filled} candidates={len(cands)}")
    return filled


# ── 네이버 쇼핑 검색 오픈API (정가/최저가 비교) ───────────────────────────────
# https://openapi.naver.com/v1/search/shop.json · 헤더 X-Naver-Client-Id / X-Naver-Client-Secret
# (하루 25,000회). original_price가 비어 있는 딜만 핵심 상품명으로 검색(display=5, sort=sim)하고,
# 상품명 토큰·모델 식별자·수량/용량 단위가 모두 일치하는 일반 상품 최저가(lprice)만
# lprice > price, 5 <= discount_rate <= 85 일 때 original_price·price_source="naver_api"로 채운다.
NAVER_API_SHOP_URL = "https://openapi.naver.com/v1/search/shop.json"
NAVER_API_DISPLAY = 5
NAVER_API_SORT = "sim"
NAVER_API_EXCLUDE = "used:rental"       # 중고·렌탈 제외(일반 상품 최저가만)
NAVER_API_STOP_STATUS = {401, 403, 429, 500, 502, 503}


def load_env_file(path=None):
    """ROOT/.env(KEY=VALUE)를 읽어 아직 없는 환경변수만 채운다. 파일이 없으면 조용히 넘어간다."""
    p = Path(path) if path else ROOT / ".env"
    if not p.is_file():
        return False
    try:
        for raw in p.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key, val = key.strip(), val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val
        return True
    except Exception:  # noqa: BLE001
        return False


def naver_api_credentials():
    cid = (os.environ.get("NAVER_CLIENT_ID") or "").strip()
    csec = (os.environ.get("NAVER_CLIENT_SECRET") or "").strip()
    return (cid, csec) if cid and csec else None


def naver_shop_search(query, client_id, client_secret, display=NAVER_API_DISPLAY, sort=NAVER_API_SORT, timeout=15):
    """네이버 쇼핑 검색 오픈API 호출 → {'status': int|None, 'items': [...], 'error': str|None}"""
    qs = urlparse.urlencode({"query": query, "display": int(display), "sort": sort, "exclude": NAVER_API_EXCLUDE})
    req = urlrequest.Request(NAVER_API_SHOP_URL + "?" + qs, headers={
        "X-Naver-Client-Id": client_id,
        "X-Naver-Client-Secret": client_secret,
        "User-Agent": UA,
        "Accept": "application/json",
    })
    t0 = time.time()
    try:
        with urlrequest.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            status = resp.status
    except urlerror.HTTPError as e:
        try:
            raw = e.read()
        except Exception:  # noqa: BLE001
            raw = b""
        status = e.code
    except Exception as e:  # noqa: BLE001
        return {"status": None, "items": [], "error": repr(e), "sec": round(time.time() - t0, 2)}
    try:
        obj = json.loads(raw.decode("utf-8", errors="replace"))
    except Exception:  # noqa: BLE001
        obj = {}
    items = obj.get("items") if isinstance(obj, dict) else None
    err = None
    if status != 200:
        err = (obj.get("errorMessage") if isinstance(obj, dict) else None) or f"HTTP {status}"
    return {"status": status, "items": items if isinstance(items, list) else [], "error": err,
            "sec": round(time.time() - t0, 2)}


# 매장명·수식어·홍보 문구 (검색어에서는 제거)
_NAVER_PROMO_RE = re.compile(
    r"(?:지역별\s*상이|타겟\s*쿠폰\s*적용가|타겟|역대가|역대급|초특가|특가|핫딜|떨이|최저가|무료\s*배송|"
    r"한정\s*수량|오늘만|마감\s*임박|쿠폰\s*적용가|쿠폰|적용가|공동\s*구매|모음전|체감가|결제가|기한\s*임박|"
    r"패밀리\s*세일|타임\s*세일|빅\s*세일|브랜드\s*데이|(?<![가-힣])할인가?(?![가-힣])|(?<![가-힣])세일(?![가-힣])|옵션\s*선택|골라담기|랜덤)", re.I)

# 할인율(%)·세일 배너따위 상품이 아닌 글 — 네이버 최저가 비교 대상에서 제외
_NAVER_BANNER_RE = re.compile(
    r"(?:패밀리\s*세일|타임\s*세일|빅\s*세일|브랜드\s*데이|모음전|기획전|특가\s*전|세일\s*전|최대\s*\d+\s*%|"
    r"~\s*$|부터|제품\s*다양|전품목|전상품|래플딜|행사\s*$)", re.I)

# 상품명 동일성 판정에서 빼는 홍보·쇼핑몰 수식어 토큰(소문자)
_ID_NOISE = {
    "무료배송", "무료", "정품", "공식", "공식인증점", "세일", "할인", "특가", "초특가", "핫딜", "최저가",
    "최대", "쿠폰", "적용가", "행사", "기획전", "판매", "발송", "증정", "사은품", "한정", "수량", "오늘",
    "마감", "임박", "역대가", "역대급", "공동구매", "모음전", "골라담기", "옵션선택", "체감가", "결제가",
    "최종", "포함", "기준", "이상", "이하", "신규", "가입", "패밀리세일", "타겟", "상이", "지역별",
    "정식", "판매처", "인기", "신상", "추천", "출시", "정발", "한정판", "한정수량",
}


def build_naver_query(title):
    """딜 제목 → 네이버 쇼핑 검색어. 괄호 안 매장명·수식어·증정 문구와 홍보 단어를 제거한 핵심 상품명."""
    t = strip_junk_tags(str(title or ""))
    t = re.sub(r"\([^()]{0,80}\)|\[[^\[\]]{0,80}\]|（[^（）]{0,80}）|【[^【】]{0,80}】", " ", t)
    t = _NAVER_PROMO_RE.sub(" ", t)
    # 할인율 표기만 제거(함량 % — 예: '3.5% 멸균우유' — 는 유지)
    t = re.sub(r"(?:최대\s*)?\d+(?:\.\d+)?\s*%\s*(?:할인|세일|dc|DC)?\s*~?", lambda m: " " if ("최대" in m.group(0) or "할인" in m.group(0) or "세일" in m.group(0) or m.group(0).rstrip().endswith("~")) else m.group(0), t)
    # 쉼표 찍힌 원 가격("13,560원")·단위 뒤 x 표기("175mlx30캔" → "175ml 30캔") 정리
    t = re.sub(r"(?<!\d)\d{1,3}(?:,\d{3})+\s*원", " ", t)
    t = re.sub(r"(\d+(?:\.\d+)?\s*(?:kg|mg|ml|g|l|개입|개|병|팩|판|롤|구|박스|봉|포|캔|입|장|매|종))\s*[xX×]\s*(\d+)",
               r"\1 \2", t, flags=re.I)
    t = re.sub(r"(?<=\s)[xX×]\s*(?=\d)", " ", t)
    t = t.replace(",", "")
    t = re.sub(r"(?<=\d)\s*\+\s*(?=\d)", "+", t)
    t = re.sub(r"[^0-9A-Za-z가-힣.%+]+", " ", t)
    t = re.sub(r"\s+외(?:\s|$)", " ", t)
    t = re.sub(r"\s*(?:외|등|및|\+)\s*$", "", t)
    t = re.sub(r"\s+", " ", t).strip(" .%+")
    return t


_QTY_UNITS = {
    "kg": ("mass", 1000.0), "킬로그램": ("mass", 1000.0),
    "g": ("mass", 1.0), "그램": ("mass", 1.0),
    "mg": ("mass", 0.001),
    "l": ("vol", 1000.0), "리터": ("vol", 1000.0), "ml": ("vol", 1.0),
    "개입": ("pcs", 1.0), "개": ("pcs", 1.0), "입": ("pcs", 1.0), "포": ("pcs", 1.0), "봉": ("pcs", 1.0),
    "캔": ("pcs", 1.0), "장": ("pcs", 1.0), "매": ("pcs", 1.0), "병": ("pcs", 1.0), "팩": ("pcs", 1.0),
    "판": ("pcs", 1.0), "롤": ("pcs", 1.0), "구": ("pcs", 1.0), "마리": ("pcs", 1.0),
    "pcs": ("pcs", 1.0), "ea": ("pcs", 1.0), "p": ("pcs", 1.0),
    "박스": ("box", 1.0), "세트": ("box", 1.0), "묶음": ("box", 1.0), "인분": ("box", 1.0),
    "종": ("kind", 1.0),
}
_QTY_UNIT_ALT = "|".join(sorted((re.escape(u) for u in _QTY_UNITS), key=len, reverse=True))
_QTY_RE = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s*(" + _QTY_UNIT_ALT + r")(?![a-z가-힣])", re.I)
_QTY_TOKEN_RE = re.compile(r"^(\d+(?:\.\d+)?)(" + _QTY_UNIT_ALT + r")$", re.I)


def _is_quantity_token(tok):
    return bool(_QTY_TOKEN_RE.match(str(tok or "")))


def extract_quantities(text):
    """상품명의 수량·용량을 {(차원, 정규화값)}으로 추출.

    kg→g, L→mL, mg→g로 환산하고 개·입·병·캔·팩·판·구 등 낱개 단위는 pcs, 박스·세트·묶음·인분은 box,
    종(맛/종류 수)은 kind로 묶는다. "12개월"처럼 수량이 아닌 표기(개월)는 잡히지 않는다.
    """
    s = str(text or "")
    s = re.sub(r"(\d+(?:\.\d+)?)\s*(kg|mg|ml|g|l|개입|개|병|팩|판|롤|구|박스|봉|포|캔|입|장|매|종|마리|인분)\s*[xX×]\s*(?=\d)",
               r"\1\2 ", s, flags=re.I)
    out = set()
    for m in _QTY_RE.finditer(s):
        try:
            num = float(m.group(1))
        except Exception:  # noqa: BLE001
            continue
        dim_mult = _QTY_UNITS.get(m.group(2).lower())
        if not dim_mult:
            continue
        dim, mult = dim_mult
        val = num * mult
        out.add((dim, int(round(val)) if abs(val - round(val)) < 1e-6 else round(val, 3)))
    return out


_ID_TOK_RE = re.compile(r"[0-9]+(?:\.[0-9]+)?(?:%?[a-z가-힣]+)?|[a-z가-힣]+", re.I)


def _clean_for_tokens(s):
    s = re.sub(r"<[^>]+>", " ", str(s or "")).replace(",", "")
    s = re.sub(r"\b\d{1,2}\s*[/.~\-]\s*\d{1,2}(?:\s*[/.~\-]\s*\d{1,2})?\b", " ", s)
    s = re.sub(r"\d{1,2}\s*월\s*\d{1,2}\s*일?", " ", s)
    s = re.sub(r"(\d)\s+(kg|mg|ml|g|l|개입|개|병|팩|판|롤|구|박스|봉|포|캔|입|장|매|종|p|ea|gb|tb)\b", r"\1\2", s, flags=re.I)
    return s


def _token_set(s):
    return {t for t in _ID_TOK_RE.findall(_clean_for_tokens(s).lower()) if len(t) >= 2 and t not in _ID_NOISE}


def _plus_patterns(s):
    """'2+1', '2+2+2', '12+256' 같은 묶음 표기(단위 없는 숫자+숫자)."""
    return {re.sub(r"\s+", "", m.group(0)) for m in
            re.finditer(r"(?<![\d.])\d+(?:\s*\+\s*\d+)+(?![\d.])", str(s or ""))}


def _naver_item_reject_reason(deal_title, query, item_title, price, lprice):
    """네이버 검색 결과 1건이 이 딜과 '같은 상품'인지 검증. 통과하면 None, 아니면 사유 문자열."""
    want = _token_set(query)
    have = _token_set(item_title)
    if len(want) < 2:
        return "query_too_short"
    overlap = want & have
    if len(overlap) < 2 or len(overlap) / len(want) < 0.6:
        return f"title_mismatch({len(overlap)}/{len(want)})"
    # 모델명·용량(GB/TB)·% 등 숫자가 들어간 식별 토큰은 모두 일치해야 한다
    for tok in want:
        if re.search(r"\d", tok) and not _is_quantity_token(tok) and tok not in have:
            return f"identifier_missing({tok})"
    # 수량·용량 단위 일치 검증 — 어긋나면 단품 최저가와 묶음 가격을 비교하는 오류가 나므로 절대 채우지 않는다
    deal_q = extract_quantities(deal_title)
    item_q = extract_quantities(item_title)
    if deal_q:
        missing = deal_q - item_q
        if missing:
            return f"quantity_mismatch(deal={sorted(deal_q)} item={sorted(item_q)})"
    else:
        for dim, val in item_q:
            if (dim == "pcs" and val >= 2) or dim in ("box", "kind"):
                return f"item_extra_quantity({sorted(item_q)})"
        # 검색어가 짧고(2토큰 이하) 딜 제목에 수량·용량이 없으면, 결과 제목의 수량·용량이 다른 상품일 수 있어 제외
        if item_q and len(want) <= 2:
            return f"item_extra_quantity_short_query({sorted(item_q)})"
    deal_plus, item_plus = _plus_patterns(deal_title), _plus_patterns(item_title)
    if deal_plus and not deal_plus <= item_plus:
        return f"plus_mismatch(deal={sorted(deal_plus)} item={sorted(item_plus)})"
    if lprice <= price:
        return f"not_cheaper(lprice={lprice}<=deal={price})"
    rate = int(round((1 - price / lprice) * 100))
    if not (5 <= rate <= 85):
        return f"rate_out_of_range({rate}%)"
    return None


def enrich_original_prices_naver_api(deals, limit=600, delay=0.12, display=NAVER_API_DISPLAY, log=None):
    """original_price가 비어 있는 딜에만 네이버 쇼핑 검색 오픈API로 정가(일반 최저가 lprice)를 보강한다.

    - 상품명·모델 식별자·수량/용량 단위가 일치하고 lprice > price, 5 <= discount_rate <= 85일 때만 채운다.
    - lprice가 0(가격 정보 없음)·중고/단종/판매예정 상품(productType 4~12)·상품명이 어긋난 결과는 건너뛴다.
    - 401/403/429 등 인증·한도 오류면 이번 실행에서 즉시 중단한다.
    """
    creds = naver_api_credentials()
    if not creds:
        log and log("[naver-api] NAVER_CLIENT_ID / NAVER_CLIENT_SECRET 없음 — 건너뜀")
        return 0
    cid, csec = creds
    cands = [d for d in sorted(deals, key=lambda x: -float(x.get("score") or 0))
             if not d.get("original_price") and d.get("price") and d.get("title")]
    cands = cands[:max(0, int(limit))]
    filled = tried = skipped = 0
    for i, d in enumerate(cands):
        if i:
            time.sleep(delay)
        title = d.get("title") or ""
        try:
            price = int(d["price"])
        except Exception:  # noqa: BLE001
            skipped += 1
            continue
        query = build_naver_query(title)
        if _NAVER_BANNER_RE.search(title):
            skipped += 1
            continue
        if len(_token_set(query)) < 2:
            skipped += 1
            continue
        tried += 1
        try:
            res = naver_shop_search(query, cid, csec, display=display)
        except Exception as e:  # noqa: BLE001
            log and log(f"[naver-api] error {e!r} — 중단")
            break
        if res.get("status") in NAVER_API_STOP_STATUS:
            log and log(f"[naver-api] HTTP {res.get('status')} {res.get('error')} — 중단")
            break
        if res.get("status") != 200:
            skipped += 1
            log and log(f"[naver-api] HTTP {res.get('status')} {res.get('error')} — 건너뜀")
            continue
        picked = None
        reasons = []
        for item in res.get("items") or []:
            try:
                ptype = int(item.get("productType")) if item.get("productType") not in (None, "") else None
            except Exception:  # noqa: BLE001
                ptype = None
            if ptype is not None and ptype not in (1, 2, 3):
                reasons.append("not_general_product")
                continue
            item_title = clean(item.get("title") or "")
            try:
                lprice = int(item.get("lprice") or 0)
            except Exception:  # noqa: BLE001
                lprice = 0
            if lprice <= 0:
                reasons.append("no_lprice")
                continue
            reason = _naver_item_reject_reason(title, query, item_title, price, lprice)
            if reason:
                reasons.append(reason)
                continue
            picked = (item, item_title, lprice)
            break
        if not picked:
            skipped += 1
            if log and reasons:
                log(f"[naver-api] skip {title[:34]} | {reasons[0]}")
            continue
        item, item_title, lprice = picked
        rate = int(round((1 - price / lprice) * 100))
        d["original_price"] = lprice
        d["discount_rate"] = rate
        d["price_source"] = "naver_api"
        filled += 1
        if log:
            log(f"[naver-api] {title[:32]} | 딜 {price:,} → lprice {lprice:,} ({rate}%) | {item_title[:46]} [{item.get('mallName')}]")
    if log:
        log(f"[naver-api] tried={tried} filled={filled} skipped={skipped} candidates={len(cands)}")
    return filled


# ── 열리는 쇼핑몰 상품 페이지 직접 정가 파싱 (차단 없는 몰만 · 실패 시 즉시 중단) ───────
# 2026-12-20 이 환경(해외 IP)에서 소수 샘플로 HTTP 200 응답을 확인한 결과:
#   열림  : www.cjthemarket.com(200), store.steampowered.com(200, cc=kr로 원화 가격), www.hmall.com(200),
#           toss.shopping / shopping.toss.im(200), store.kakao.com(200)
#   차단  : item.gmarket.co.kr·m.gmarket.co.kr(403), itempage3.auction.co.kr(403), www.11st.co.kr(403/520),
#           www.ssg.com(403), m.e-himart.co.kr(403), www.lotteon.com(200→302 로딩→403 Incapsula 불안정),
#           ko.aliexpress.com(302 리다이렉트 후 빈 응답), brand/smartstore.naver.com(429),
#           store.ohou.se(403), www.musinsa.com(403)
# → 실제로 열리고 정가를 읽을 수 있는 몰만 파싱 대상에 둔다. 차단 응답이 오면 그 몰은 이번 실행에서 즉시 제외한다.
MALL_PRICE_TARGETS = (
    "cjthemarket.com",          # 가격 DOM: price__original(del) vs price__sale
    "store.steampowered.com",   # 할인 블록: discount_original_price vs discount_final_price (₩, cc=kr)
    "hmall.com",                # 열림(JSON-LD/OG에 판매가만 있는 경우가 많아 generic 파서로 시도)
    "toss.shopping",            # 열림(정적 HTML에 가격이 없으면 건너뜀)
    "shopping.toss.im",
    "store.kakao.com",          # 열림(JSON-LD offers.price — listPrice가 있을 때만 정가로 인정)
)
MALL_PRICE_BLOCK_STATUS = {302, 401, 403, 418, 429, 503, 520}


def _mall_price_family(url):
    """직접 정가 파싱을 시도할 몰 도메인(부분일치)을 반환. 대상이 아니면 None."""
    try:
        host = (urlparse.urlparse(str(url or "")).hostname or "").lower()
    except Exception:  # noqa: BLE001
        return None
    for dom in MALL_PRICE_TARGETS:
        if host == dom or host.endswith("." + dom):
            return dom
    return None


def _to_int_price(v):
    if isinstance(v, (int, float)):
        n = int(float(v))
        return n if n > 0 else None
    m = re.search(r"([\d,]{3,})", str(v or ""))
    return int(m.group(1).replace(",", "")) if m else None


def _krw_price(text):
    """'₩ 66,000' / '66,000원' 처럼 원화 표기가 붙은 가격만 정수로. 달러 등 다른 통화는 None."""
    m = re.search(r"(?:₩|\u20a9|KRW)\s*([\d,]{3,})", str(text or ""))
    if m:
        return int(m.group(1).replace(",", ""))
    m = re.search(r"([\d,]{3,})\s*원", str(text or ""))
    if m:
        return int(m.group(1).replace(",", ""))
    return None


def _extract_cjthemarket_price(html_text):
    """CJ더마켓: DOM의 price__sale(판매가)·price__original(del 정가) + JSON-LD offers.price 보조."""
    sale = orig = None
    m = re.search(r'class="price__sale"[^>]*>.*?<strong[^>]*>([\d,]+)</strong>', html_text, re.S)
    if m:
        sale = int(m.group(1).replace(",", ""))
    m = re.search(r'class="price__original"[^>]*>.*?<del[^>]*>([\d,]+)</del>', html_text, re.S)
    if m:
        orig = int(m.group(1).replace(",", ""))
    if not sale:
        g_orig, g_sale, _ = _extract_generic_price(html_text, dom_label=False)
        sale = g_sale
        orig = orig or g_orig
    return orig, sale, "cjthemarket"


def _extract_steam_price(html_text):
    """스팀: 본체 구매 영역(#game_area_purchase / bundle bottom)의 첫 할인 블록만 사용.

    추천 목록·DLC·꾸러미 구성품 등 다른 상품의 가격 블록은 읽지 않는다. 원화(₩)만 인정한다.
    """
    seg = ""
    for marker in ('id="game_area_purchase"', 'id="game_area_purchase_bottom"'):
        i = html_text.find(marker)
        if i != -1:
            seg = html_text[i:i + 30000]
            break
    if not seg:
        return None, None, "steam"
    m = re.search(r'discount_original_price[^>]*>([^<]+)<', seg)
    f = re.search(r'discount_final_price[^>]*>([^<]+)<', seg)
    orig = _krw_price(m.group(1)) if m else None
    sale = _krw_price(f.group(1)) if f else None
    if not orig:
        # 번들 합계: 개별 제품 가격 vs 지급 가격
        p = re.search(r'bundle_final_package_price[^>]*>([^<]+)<', seg)
        q = re.search(r'bundle_final_price_with_discount[^>]*>([^<]+)<', seg)
        if p:
            orig = _krw_price(p.group(1))
        if q and not sale:
            sale = _krw_price(q.group(1))
    return orig, sale, "steam"


def _extract_generic_price(html_text, dom_label=True):
    """JSON-LD offers(listPrice/정가 유형) · OpenGraph 가격 메타 · '정가 N원' 라벨에서 정가를 찾는다."""
    origs = []
    sales = []

    def add_offer(o):
        for k in ("listPrice", "strikePrice", "regularPrice", "originalPrice", "priceBeforeDiscount"):
            if k in o:
                n = _to_int_price(o.get(k))
                if n:
                    origs.append(n)
        for spec in ([o.get("priceSpecification")] if isinstance(o.get("priceSpecification"), dict) else (o.get("priceSpecification") or [])):
            if isinstance(spec, dict):
                pt = str(spec.get("priceType") or "").lower()
                n = _to_int_price(spec.get("price"))
                if n and any(w in pt for w in ("list", "strike", "regular", "original", "before")):
                    origs.append(n)
                elif n:
                    sales.append(n)
        n = _to_int_price(o.get("price"))
        if n:
            sales.append(n)

    def walk(o):
        if isinstance(o, list):
            for x in o:
                walk(x)
        elif isinstance(o, dict):
            t = str(o.get("@type") or "").lower()
            if "offer" in t and ("price" in o or "listprice" in {k.lower() for k in o}):
                add_offer(o)
            for v in o.values():
                walk(v)

    for m in re.finditer(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', html_text, re.S | re.I):
        try:
            walk(json.loads(m.group(1).strip()))
        except Exception:  # noqa: BLE001
            continue
    for meta in re.finditer(r'<meta[^>]+(?:property|name|itemprop)="([^"]+)"[^>]+content="([^"]*)"', html_text, re.I):
        key, val = meta.group(1).lower(), meta.group(2)
        if any(w in key for w in ("original_price", "standard_amount", "list_price", "price_before")):
            n = _to_int_price(val)
            if n:
                origs.append(n)
        elif key in ("product:price:amount", "og:price:amount"):
            n = _to_int_price(val)
            if n:
                sales.append(n)
    if dom_label:
        visible = clean(html_text)
        for m in re.finditer(r"(?:정가|정상가|소비자가|원가|할인\s*전\s*가격|판매정가)[^0-9]{0,12}?([\d,]{3,})\s*원", visible):
            n = int(m.group(1).replace(",", ""))
            if n:
                origs.append(n)
                break
    orig = max(origs) if origs else None
    sale = min(sales) if sales else None
    return orig, sale, "generic"


def mall_original_price(url, timeout=20):
    """상품 페이지에서 (정가, 판매가)를 읽는다. 차단/실패는 blocked=True로 알린다."""
    fam = _mall_price_family(url)
    if not fam:
        return {"blocked": False, "status": None, "original_price": None, "sale_price": None, "source": None}
    fetch_url = url
    if fam == "store.steampowered.com":
        # 해외 IP에서도 원화 가격이 나오도록 cc=kr&l=korean
        parts = urlparse.urlsplit(url)
        q = [(k, v) for k, v in urlparse.parse_qsl(parts.query, keep_blank_values=True) if k not in ("cc", "l")]
        q += [("cc", "kr"), ("l", "korean")]
        fetch_url = urlparse.urlunsplit((parts.scheme, parts.netloc, parts.path, urlparse.urlencode(q), ""))
    try:
        r = http_get(fetch_url, timeout=timeout, ua=BROWSER_UA)
    except Exception as e:  # noqa: BLE001
        return {"blocked": True, "status": None, "error": repr(e), "original_price": None, "sale_price": None, "source": None}
    if r["status"] != 200 or r["status"] in MALL_PRICE_BLOCK_STATUS:
        return {"blocked": True, "status": r["status"], "original_price": None, "sale_price": None, "source": None}
    if fam == "store.steampowered.com":
        orig, sale, src = _extract_steam_price(r["text"])
    elif fam == "cjthemarket.com":
        orig, sale, src = _extract_cjthemarket_price(r["text"])
    else:
        orig, sale, src = _extract_generic_price(r["text"])
    return {"blocked": False, "status": 200, "original_price": orig, "sale_price": sale, "source": src}


def enrich_original_prices_from_malls(deals, limit=40, delay=0.3, log=None):
    """original_price가 없고 original_url이 열리는 몰 상품인 딜만 직접 정가를 확인한다.

    - original_price > price, 3 <= discount_rate <= 90 일 때만 채운다(지어내기 금지).
    - 페이지의 현재 판매가가 딜 가격과 다르면 다른 옵션/구성의 정가일 수 있으므로 채우지 않는다.
    - 차단(403/429/302 등)이 확인된 몰은 이번 실행에서 즉시 제외한다.
    """
    cands = [d for d in sorted(deals, key=lambda x: -float(x.get("score") or 0))
             if not d.get("original_price") and d.get("price") and d.get("original_url")
             and _mall_price_family(d.get("original_url"))]
    cands = cands[:max(0, int(limit))]
    blocked_hosts = set()
    filled = tried = mismatch = 0
    for d in cands:
        fam = _mall_price_family(d.get("original_url"))
        if fam in blocked_hosts:
            continue
        if tried:
            time.sleep(delay)
        tried += 1
        try:
            res = mall_original_price(d["original_url"])
        except Exception as e:  # noqa: BLE001
            log and log(f"[mall-price] {fam} ERROR {e!r} — 이번 실행에서 제외")
            blocked_hosts.add(fam)
            continue
        if res.get("blocked"):
            blocked_hosts.add(fam)
            log and log(f"[mall-price] {fam} HTTP {res.get('status')} — 차단으로 판단, 이 몰은 이번 실행에서 건너뜀")
            continue
        orig, sale = res.get("original_price"), res.get("sale_price")
        price = int(d["price"])
        if not orig or orig <= price or orig > price * 20:
            continue
        if sale and abs(sale - price) > max(100, round(price * 0.02)):
            mismatch += 1
            log and log(f"[mall-price] skip(가격 불일치) {d.get('title', '')[:34]} 딜 {price:,} vs 페이지 {sale:,}")
            continue
        rate = int(round((1 - price / orig) * 100))
        if not (3 <= rate <= 90):
            continue
        d["original_price"] = orig
        d["discount_rate"] = rate
        d["price_source"] = "mall"
        filled += 1
        log and log(f"[mall-price] {d.get('title', '')[:40]} → 정가 {orig:,}원 ({rate}%, {res.get('source')})")
    if log:
        log(f"[mall-price] tried={tried} filled={filled} mismatch={mismatch} candidates={len(cands)} blocked={sorted(blocked_hosts)}")
    return filled


# ── 링크프라이스 오픈 API 자동 제휴 링크 변환 ─────────────────────────

def linkprice_allowed(url):
    try:
        host = (urlparse.urlparse(url).hostname or "").lower()
    except Exception:  # noqa: BLE001
        return False
    if not host:
        return False
    return any(host == dom or host.endswith("." + dom) for dom in LINKPRICE_DOMAINS)


def linkprice_convert(url, timeout=20):
    """custom_link_xml 호출 — result=='S'로 정상 제휴 URL이 내려오면 그 URL, 아니면 None."""
    api = f"{LINKPRICE_URL}?a_id={LINKPRICE_AID}&url={urlparse.quote(url, safe='')}&mode=json"
    try:
        r = http_get(api, timeout=timeout, accept="application/json")
        if r["status"] != 200:
            return None
        obj = json.loads(r["text"])
    except Exception:  # noqa: BLE001
        return None
    if isinstance(obj, dict) and obj.get("result") == "S":
        out = (obj.get("url") or "").strip()
        if out.startswith("https://click.linkprice.com/"):
            return out
    return None


def update_affiliate_links(deals, path, delay=0.2, log=None, limit=150):
    """승인 몰의 original_url을 링크프라이스 제휴 링크로 변환해 affiliate_links.json에 병합한다.

    - 기존 매핑(사용자가 직접 변환한 쿠팡 링크 등)은 절대 덮어쓰지 않는다.
    - result=='S'로 정상 URL이 내려온 경우만 추가하고, 실패/미승인 몰은 조용히 건너뜀다.
    """
    path = Path(path)
    exist = {}
    if path.is_file():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                exist = {str(k): str(v) for k, v in loaded.items() if k and v}
        except Exception:  # noqa: BLE001
            exist = {}
    before = dict(exist)
    targets = []
    seen = set()
    for d in deals:
        u = d.get("original_url") or ""
        if not u or u in exist or u in seen:
            continue
        if not linkprice_allowed(u):
            continue
        seen.add(u)
        targets.append((d, u))
    targets.sort(key=lambda t: -float(t[0].get("score") or 0))
    converted = failed = 0
    for d, u in targets[:limit]:
        out = linkprice_convert(u)
        if out:
            exist[u] = out
            converted += 1
            if log:
                log(f"[affiliate] {d.get('source')} {u[:64]} -> {out[:64]}")
        else:
            failed += 1
        if delay:
            time.sleep(delay)
    if exist != before:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(exist, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        tmp.replace(path)
    if log:
        log(f"[affiliate] candidates={len(targets)} converted={converted} failed={failed} total={len(exist)}")
    return exist, converted, failed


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
    # 개드립(dogdrip)은 금융·적금·이벤트 잡글 유입이 커서 수집하지 않는다(2026-12-20 제외).
    # 빠삭 국내빠삭(bbasak1) · 해외빠삭(bbasak2)
    for board in ("bbasak1", "bbasak2"):
        for p in range(1, (args.bbasak_pages if board == "bbasak1" else args.bbasak_oversea_pages) + 1):
            feeds.append(("bbasak", board, "https://bbasak.com/bbs/board.php?bo_table=" + board + (f"&page={p}" if p > 1 else ""), p))
    return feeds


def main(argv=None):
    ap = argparse.ArgumentParser(description="쌀먹 캘린더 오늘의 핫딜 수집기")
    ap.add_argument("--out", default=str(ROOT / "data" / "hotdeals.json"))
    ap.add_argument("--img-dir", default=str(ROOT / "data" / "img"))
    ap.add_argument("--window-hours", type=int, default=MAX_AGE_HOURS)
    ap.add_argument("--arca-best-pages", type=int, default=15)
    ap.add_argument("--arca-new-pages", type=int, default=25)
    ap.add_argument("--clien-pages", type=int, default=2)
    ap.add_argument("--dealbada-pages", type=int, default=15)
    ap.add_argument("--oversea-pages", type=int, default=6)
    ap.add_argument("--dogdrip-pages", type=int, default=0)  # 개드립 수집 제외(호환용 인자)
    ap.add_argument("--bbasak-pages", type=int, default=8)
    ap.add_argument("--bbasak-oversea-pages", type=int, default=8)
    ap.add_argument("--detail-limit", type=int, default=250)
    ap.add_argument("--detail-workers", type=int, default=5)
    ap.add_argument("--delay", type=float, default=DEAL_LIST_DELAY)
    ap.add_argument("--affiliate-out", default=str(ROOT / "data" / "affiliate_links.json"))
    ap.add_argument("--affiliate-delay", type=float, default=0.2)
    ap.add_argument("--mall-price-limit", type=int, default=40)
    ap.add_argument("--mall-price-delay", type=float, default=0.3)
    ap.add_argument("--no-mall-price", action="store_true")
    ap.add_argument("--external-price-limit", type=int, default=56)
    ap.add_argument("--external-price-delay", type=float, default=0.3)
    ap.add_argument("--no-external-price", action="store_true")
    ap.add_argument("--naver-price-limit", type=int, default=600)
    ap.add_argument("--naver-price-delay", type=float, default=0.12)
    ap.add_argument("--no-naver-price", action="store_true")
    ap.add_argument("--no-affiliate", action="store_true")
    ap.add_argument("--no-images", action="store_true")
    ap.add_argument("--no-detail", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    load_env_file()  # ROOT/.env 의 NAVER_CLIENT_ID·NAVER_CLIENT_SECRET (이미 있는 환경변수는 유지)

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

    # 제휴 매칭(affiliate_links.json)은 필터·랭킹 단계에서도 쓰므로 미리 읽어 둔다(읽기 전용, 덮어쓰지 않음).
    aff_map = {}
    try:
        _aff_path = Path(args.affiliate_out)
        if _aff_path.is_file():
            _aff_loaded = json.loads(_aff_path.read_text(encoding="utf-8"))
            if isinstance(_aff_loaded, dict):
                aff_map = {str(k): str(v) for k, v in _aff_loaded.items() if k and v}
    except Exception:  # noqa: BLE001
        aff_map = {}

    _t_start = time.time()

    def log(*a):
        if not args.quiet:
            print(f"[{time.time() - _t_start:6.1f}s]", *a, flush=True)

    # 1) 목록 수집(다중 페이지) — 소스(호스트)별로 한 스레드씩 병렬(호스트 안에서는 페이지 순서대로)
    sources = []
    raw_deals = []
    parsers = {
        "arca": lambda text, kind: parse_arca(text, kind),
        "clien": lambda text, kind: parse_clien(text),
        "dealbada": lambda text, kind: parse_dealbada(text, kind),
        "bbasak": lambda text, kind: parse_bbasak(text, kind),
    }
    feeds_by_src = {}
    for feed in build_feeds(args):
        feeds_by_src.setdefault(feed[0], []).append(feed)

    def _collect_feeds(src_feeds):
        out_sources, out_deals = [], []
        skipped = set()
        first = True
        err_streak = 0
        blocked_streak = {}
        for src, kind, url, page in src_feeds:
            if (src, kind) in skipped:
                continue
            if not first:
                time.sleep(args.delay)
            first = False
            try:
                r = http_get_retry(url, timeout=40 if src == "dealbada" else 25)
                got = parsers[src](r["text"], kind) if r["status"] == 200 else []
                out_sources.append({"source": src, "feed": kind, "page": page, "url": url, "status": r["status"],
                                    "sec": r["sec"], "bytes": r["bytes"], "parsed": len(got)})
                out_deals.extend(got)
                log(f"[list] {src:8s} {kind:12s} p{page} status={r['status']} parsed={len(got)} ({r['sec']}s)")
                err_streak = 0
                # 차단(403/429)이 반복되면 같은 호스트를 계속 두드리지 않는다(러너에서 차단된 소스의 시간 낭비 방지).
                if r["status"] in (403, 429):
                    blocked_streak[(src, kind)] = blocked_streak.get((src, kind), 0) + 1
                    if blocked_streak[(src, kind)] >= 3:
                        log(f"       ↳ {kind} HTTP {r['status']} 연속 3회 — 차단으로 보고 이 피드는 여기서 중단")
                        skipped.add((src, kind))
                else:
                    blocked_streak[(src, kind)] = 0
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
                out_sources.append({"source": src, "feed": kind, "page": page, "url": url, "error": repr(e), "parsed": 0})
                log(f"[list] {src:8s} {kind:12s} p{page} ERROR {e!r}")
                # 같은 소스에서 연속 실패(타임아웃 등)하면 남은 페이지·게시판을 계속 재시도하지 않는다.
                # (빠삭처럼 러너에서 응답이 없는 호스트: 페이지당 25초×2회 타임아웃 × 16페이지 ≈ 14분 낭비 방지)
                err_streak += 1
                if err_streak >= 2:
                    log(f"       ↳ {src} 연속 실패 {err_streak}회 — 이 소스의 남은 페이지/게시판 건너뜀")
                    break
        return out_sources, out_deals

    from concurrent.futures import ThreadPoolExecutor as _ListPool
    with _ListPool(max_workers=max(1, len(feeds_by_src))) as _list_pool:
        for _src_rows, _deals in _list_pool.map(_collect_feeds, feeds_by_src.values()):
            sources.extend(_src_rows)
            raw_deals.extend(_deals)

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
    junk_rejected_fresh = sum(1 for d in evaluated if d.get("is_junk") and not d.get("genuine"))

    # 3) 기존 누적분 병합 (14일 이내 + 품절/종료 아님)
    final = {}
    url_cleaned_existing = 0
    dogdrip_existing_removed = 0
    junk_existing_removed = 0
    game_existing_removed = 0
    goldbox_expired_removed = 0
    for d in existing.get("deals", []):
        if not isinstance(d, dict) or not d.get("id") or not d.get("url"):
            continue
        if d.get("sold_out") or d.get("is_ended") or END_PAT.search(d.get("title") or ""):
            continue
        if d.get("source") == "dogdrip":
            dogdrip_existing_removed += 1
            continue  # 개드립 소스 수집 제외 — 기존 누적분도 제거
        if is_niche_deal(d.get("title"), d.get("category_raw")):
            continue  # 이전에 모인 니치/서브컬처 수집품도 제외
        if is_game_deal(d.get("title"), d.get("store"), d.get("category_raw"), d.get("url"), d.get("original_url")):
            game_existing_removed += 1
            continue  # 스팀·PC/콘솔 게임·게임/SW 딜은 기존 누적분도 제거
        if AD_PAT.search(d.get("title") or ""):
            continue
        if JUNK_DEAL_PAT.search(d.get("title") or ""):
            junk_existing_removed += 1
            continue  # 꽁돈·적금·이벤트 등 비할인/낚시성 글
        # original_url 화이트리스트 안전장치 — 검증된 쇼핑몰/브랜드/플랫폼 호스트만 유지
        if d.get("original_url") and not original_url_allowed(d.get("original_url")):
            d["original_url"] = ""
            url_cleaned_existing += 1
        try:
            posted = datetime.fromisoformat(d["posted_at"])
        except Exception:
            continue
        age = (now - posted).total_seconds() / 3600
        _direct_age = direct_max_age_hours(d.get("source"))
        if _direct_age is not None:
            # 직접 수집(골드박스·지마켓·11번가·알리) 상품은 별도 신선도(36시간)로 만료
            # — 커뮤니티 수집기에서 영구 고착되지 않는다
            if age > _direct_age or age < -24:
                goldbox_expired_removed += 1
                continue
        elif age > args.window_hours or age < -24:
            continue
        d["age_hours"] = round(age, 1)
        if d.get("title"):
            d["title"] = strip_junk_tags(d["title"]) or d["title"]
        final[d["id"]] = d
    if url_cleaned_existing:
        log(f"[safe-url] 기존 항목 중 화이트리스트 외 original_url {url_cleaned_existing}건 비움")
    if dogdrip_existing_removed or junk_existing_removed or game_existing_removed:
        log(f"[clean] 기존 항목 제외 — 개드립 {dogdrip_existing_removed}건 · 게임/SW {game_existing_removed}건 · "
            f"비할인/낚시성 제목 {junk_existing_removed}건")
    if goldbox_expired_removed:
        log(f"[clean] 직수집 만료 제거 {goldbox_expired_removed}건 (직수집 소스 {DIRECT_MAX_AGE_HOURS}시간 기준)")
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
        ex = ex_by_id.get(did) or {}
        cat = classify_deal(store, title, url, d.get("category"), feed, price, ex.get("original_url"))
        rec = {
            "id": did,
            "source": d["source"],
            "feed": feed,
            "url": url,
            "source_label": SOURCE_LABELS.get(d["source"], d["source"]),
            "title": title or strip_junk_tags(clean(d.get("raw_title") or "")) or "",
            "store": store,
            "price": price,
            "price_text": price_text,
            "delivery": clean(d.get("delivery") or "") or None,
            "shipping": shipping_text(d.get("delivery")) or None,
            "category_raw": d.get("category"),
            "cat": cat,
            "original_url": ex.get("original_url") if original_url_allowed(ex.get("original_url")) else "",
            "detail_at": ex.get("detail_at"),
            "image": ex.get("image") if ex.get("image") else None,
            "posted_at": d.get("posted_at"),
            "first_seen": ex.get("first_seen") or now.isoformat(timespec="seconds"),
            "last_seen": now.isoformat(timespec="seconds"),
            "score": d.get("score", 0),
            # 이번 수집에서 못 찾은 본문 기반 근거는 기존 항목에 저장돼 있던 값을 유지
            "original_price": d.get("original_price") if d.get("original_price") is not None else ex.get("original_price"),
            "discount_rate": d.get("discount_rate") if d.get("discount_rate") is not None else ex.get("discount_rate"),
            "upvotes": d.get("upvotes") or 0,
            "comments": d.get("comments") or 0,
            "views": d.get("views") or 0,
            "fire": bool(d.get("fire")),
        }
        ex_src = ex.get("price_source") if (d.get("original_price") is None and ex.get("original_price") is not None) else d.get("price_source")
        if ex_src:
            rec["price_source"] = ex_src
        rec["_thumb"] = d.get("thumb_large") or d.get("thumb")
        rec["_thumb_large"] = d.get("thumb_large")
        rec["_thumb_small"] = d.get("thumb")
        final[did] = rec

    # 내부용 임시 필드 정리용 사본
    temp = {k: v for k, v in final.items()}
    fresh_ids = {deal_id(x["url"]) for x in fresh}

    # 4) 원본 구매 링크(original_url) — arca·딜바다·빠삭·클리앙 상세 페이지 (기존에 성공한 링크는 재사용)
    def sort_key(x):
        return (-float(x.get("score") or 0), x.get("posted_at") or "")

    detail_fetchers = {"arca": arca_detail, "bbasak": bbasak_detail,
                       "dealbada": dealbada_detail, "clien": clien_detail}
    detail_n = 0
    if not args.no_detail:
        # 상세 조회 대상 선정(점수 높은 순, 신규·미확인 링크 우선) 후 워커 몇 개로 병렬 조회
        detail_jobs = []
        legacy_tried = 0
        for did, d in sorted(temp.items(), key=lambda kv: sort_key(kv[1])):
            dfn = detail_fetchers.get(d.get("source"))
            if not dfn:
                continue
            fresh_item = did in fresh_ids
            need = False
            if not d.get("original_url"):
                have_try = d.get("detail_at")
                if not have_try:
                    need = True
                else:
                    try:
                        tried_at = datetime.fromisoformat(have_try)
                        # 빠삭은 링크를 못 얻었으면 다음 실행에서 재시도, 나머지 소스는 72시간 이후 재시도
                        if d.get("source") == "bbasak" and tried_at < now:
                            need = True
                        elif (now - tried_at).total_seconds() / 3600 > DETAIL_MAX_AGE_HOURS:
                            need = True
                    except Exception:
                        need = True
            if not need:
                continue
            if not fresh_item:
                if legacy_tried >= 20:
                    continue  # 이번에 새로 수집되지 않은 오래된 항목은 상세조회 20건까지만(신규는 detail-limit까지)
                legacy_tried += 1
            detail_jobs.append((did, d, dfn))
            if len(detail_jobs) >= args.detail_limit:
                break

        def _detail_work(job):
            _did, _d, _dfn = job
            time.sleep(args.delay)  # 워커별 요청 간격(--delay)
            try:
                return _did, _dfn(_d["url"]), None
            except Exception as e:  # noqa: BLE001
                return _did, None, repr(e)

        from concurrent.futures import ThreadPoolExecutor, as_completed

        with ThreadPoolExecutor(max_workers=max(1, int(args.detail_workers))) as pool:
            futures = [pool.submit(_detail_work, job) for job in detail_jobs]
            for fut in as_completed(futures):
                did, det, err = fut.result()
                d = temp.get(did)
                if d is None:
                    continue
                detail_n += 1
                if err is not None:
                    log(f"[detail] {d['url']} ERROR {err}")
                    continue
                d["detail_at"] = now.isoformat(timespec="seconds")
                if det:
                    if det.get("original_url"):
                        if original_url_allowed(det["original_url"]):
                            d["original_url"] = det["original_url"]
                        else:
                            # 화이트리스트 밖(단축 URL·낯선 개인 도메인 등)은 original_url로 쓰지 않는다
                            if d.get("original_url") and not original_url_allowed(d.get("original_url")):
                                d["original_url"] = ""
                            log(f"[safe-url] 원문 링크 비움(화이트리스트 외): {str(det['original_url'])[:90]}")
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
                    # 제목에서 확인 못한 정가·할인율은 상세 본문에서 근거가 확인될 때만 보완
                    if det.get("body"):
                        body_orig, body_rate = extract_price_evidence(None, det["body"], d.get("price"))
                        if body_orig and not d.get("original_price"):
                            d["original_price"] = body_orig
                        if body_rate and not d.get("discount_rate"):
                            d["discount_rate"] = body_rate
                log(f"[detail] {detail_n:3d} {d['url']} -> {d.get('original_url')}")
                # 해외 호스트가 original_url로 확인되면 카테고리 재분류
                d["cat"] = classify_deal(d.get("store"), d.get("title"), d.get("url"), d.get("category_raw"),
                                         d.get("feed"), d.get("price"), d.get("original_url"))
        log(f"[detail] queued={len(detail_jobs)} workers={args.detail_workers}")
    log(f"[detail] fetched={detail_n}")

    # 4.1) 열리는 쇼핑몰 상품 페이지 직접 정가 확인 (차단 몰은 즉시 제외)
    mall_price_filled = 0
    if not args.no_mall_price:
        try:
            mall_price_filled = enrich_original_prices_from_malls(
                list(temp.values()), limit=args.mall_price_limit,
                delay=args.mall_price_delay, log=log)
        except Exception as e:  # noqa: BLE001
            log(f"[mall-price] ERROR {e!r}")

    # 4.2) 외부 정가 보강 — original_price가 비어 있는 딜만 네이버 쇼핑 검색 오픈API(일반 최저가 lprice)로 비교
    naver_api_filled = 0
    price_ext_filled = 0
    naver_creds = naver_api_credentials()
    if not args.no_naver_price and naver_creds:
        try:
            naver_api_filled = enrich_original_prices_naver_api(
                list(temp.values()), limit=args.naver_price_limit,
                delay=args.naver_price_delay, log=log)
        except Exception as e:  # noqa: BLE001
            log(f"[naver-api] ERROR {e!r}")
    elif not args.no_external_price and not naver_creds:
        # 키가 없을 때만 기존 HTML 쇼핑 검색(상위 N건 · 차단되면 즉시 중단)으로 대체
        try:
            price_ext_filled = enrich_original_prices(
                list(temp.values()), limit=args.external_price_limit,
                delay=args.external_price_delay, log=log)
        except Exception as e:  # noqa: BLE001
            log(f"[price] external ERROR {e!r}")

    # 4.3) 진짜 상품 특가 정제 + 제휴 우선 필터
    #      - 개드립 소스·비할인 낚시성 제목·공식 쇼핑몰 직행 original_url 없는 딜은 전면 제외
    #      - 제휴 딜은 모두 유지, 비제휴 쇼핑몰 딜은 추천 8 / 댓글 15 / 할인율 15% 중 하나 이상만 유지
    for d in temp.values():
        finalize_price_fields(d)
    _kept, filter_stats = apply_genuine_filter(list(temp.values()), aff_map)
    filter_stats["excluded"]["junk_title"] += junk_existing_removed + junk_rejected_fresh
    filter_stats["excluded"]["dogdrip_source"] += dogdrip_existing_removed
    temp = {d["id"]: d for d in _kept}
    log(f"[filter] kept={filter_stats['kept']} affiliate={filter_stats['affiliate']} "
        f"non_affiliate={filter_stats['non_affiliate']} ratio={filter_stats['affiliate_ratio']:.1%} "
        f"excluded={filter_stats['excluded']}")

    # 4.5) 링크프라이스 오픈 API — 승인 몰 original_url을 제휴 링크로 자동 변환·병합
    #      (기존 affiliate_links.json 매핑은 절대 덮어쓰지 않고 신규 변환만 병합)
    aff_converted = aff_failed = 0
    if not args.no_affiliate:
        try:
            aff_map, aff_converted, aff_failed = update_affiliate_links(
                temp.values(), args.affiliate_out, delay=args.affiliate_delay, log=log)
        except Exception as e:  # noqa: BLE001
            log(f"[affiliate] ERROR {e!r}")
    # 제휴 링크 필드(affiliate_url) 반영 + 새로 변환된 링크까지 제휴 여부 재판정
    for d in temp.values():
        au = aff_map.get(d.get("original_url") or "")
        if au:
            d["affiliate_url"] = au
            d["is_affiliate"] = True
        else:
            d.pop("affiliate_url", None)
            d["is_affiliate"] = is_affiliate_deal(d, aff_map)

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

            with ThreadPoolExecutor(max_workers=8) as pool:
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

    # 6) 임시 필드 제거 + 최종 가중치 점수 재계산 + 정렬
    deals = []
    url_cleaned_final = 0
    for d in temp.values():
        for k in ("_thumb", "_thumb_large", "_thumb_small"):
            d.pop(k, None)
        # original_url 화이트리스트 최종 점검(상세·병합 과정에서 새로 들어온 값 포함)
        if d.get("original_url") and not original_url_allowed(d.get("original_url")):
            d["original_url"] = ""
            url_cleaned_final += 1
        if not d.get("original_url"):
            d["original_url"] = ""  # 차단·미확인 링크는 빈 문자열로 통일(원문 커뮤니티 글에서 확인)
        # image 경로가 실제 파일과 다르면 제거
        if d.get("image") and not (site_root / d["image"]).is_file():
            d["image"] = None
        # 기존 누적분도 제목에서 확인되는 할인율로 갱신 (없으면 기존 본문 기반 값 유지)
        finalize_price_fields(d)
        try:
            posted = datetime.fromisoformat(d["posted_at"])
            d["age_hours"] = round((now - posted).total_seconds() / 3600, 1)
        except Exception:  # noqa: BLE001
            d["age_hours"] = None
        # 최종 랭킹 점수 = 압축 인기도 + 숨은 꿀딜 보너스(할인율·키워드·100원딜) × 최신성·대중 카테고리·제휴 몰 가중치
        d["score"] = deal_rank_score(d)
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
            "with_discount": sum(1 for d in deals if d.get("discount_rate")),
            "with_original_price": sum(1 for d in deals if d.get("original_price")),
            "with_affiliate": sum(1 for d in deals if (d.get("original_url") or "") in aff_map),
            "with_affiliate_url": sum(1 for d in deals if d.get("affiliate_url")),
            "affiliate_deals": sum(1 for d in deals if d.get("is_affiliate")),
            "non_affiliate_deals": sum(1 for d in deals if not d.get("is_affiliate")),
        },
        "filters": filter_stats,
        "sources": sources,
        "deals": deals,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_name(out_path.name + ".tmp")
    tmp_path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp_path.replace(out_path)  # 중간에 끊겨도 기존 JSON은 그대로 남도록 원자적 교체
    summary = {"count": out["count"], "by_category": out["counts"]["by_category"], "by_source": out["counts"]["by_source"],
               "with_image": out["counts"]["with_image"], "with_original_url": out["counts"]["with_original_url"],
               "with_discount": out["counts"]["with_discount"], "with_original_price": out["counts"]["with_original_price"],
               "with_affiliate": out["counts"]["with_affiliate"],
               "with_affiliate_url": out["counts"]["with_affiliate_url"],
               "affiliate_deals": out["counts"]["affiliate_deals"],
               "non_affiliate_deals": out["counts"]["non_affiliate_deals"],
               "affiliate_ratio": filter_stats["affiliate_ratio"],
               "filter_excluded": filter_stats["excluded"],
               "price_ext_filled": price_ext_filled,
               "mall_price_filled": mall_price_filled,
               "naver_api_price_filled": naver_api_filled,
               "original_url_cleaned": url_cleaned_existing + url_cleaned_final,
               "goldbox_expired_removed": goldbox_expired_removed,
               "affiliate_converted": aff_converted, "affiliate_failed": aff_failed,
               "detail_fetched": detail_n, "images_saved": img_n, "images_removed": removed_imgs}
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
