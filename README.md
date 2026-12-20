# 🗓️ 쌀먹 캘린더

초기 비용 0원으로 운영하는 **무료 경품 · 설문 · 퀴즈 마감 달력 + 오늘의 핫딜** 웹사이트입니다.
Cloudflare Pages에 그대로 배포할 수 있고, 매일 낮 12시(한국시간)에 공개 이벤트 목록과 커뮤니티 핫딜을 자동으로 다시 수집해 `data/events.json`·`data/hotdeals.json`·`data/img/`를 갱신하고 Cloudflare Pages(`todayssal`)에 다시 배포합니다.

- 공개 주소: <https://todayssal.pages.dev/>
- 저장소: <https://github.com/amelikano/ssal>
- 문의·수정 요청: [수정·삭제 요청 창구(Google 설문)](https://docs.google.com/forms/d/e/1FAIpQLSfgrCl5oPvIpPmFSH-s8DZ_oqiDcJWVuxCvGHwgdPKRCZ_aLQ/viewform)

## 주요 기능

- **두 개의 탭**: `무료 이벤트`(기본 진입) · `오늘의 핫딜`. 핫딜 탭은 `https://todayssal.pages.dev/#deals` 해시 라우팅으로 바로 열 수 있습니다.
- **상단 요약 카드(무료 이벤트)**: 남은 이벤트 수, 참여 완료 진행률 바, 오늘 마감 건수.
- **마감일 빠른 선택**: 이벤트가 있는 마감일을 가로 칩(`오늘`·`내일` 등)으로 보여 주고, 누르면 그날 마감 이벤트만 모아 봅니다.
- **필터**: `전체` · `내 응모·발표일` · `새 이벤트` · `로그인X` · `10초 컷` · `인스타·SNS` · `고액 경품` · `완료 숨기기`
- **새 이벤트(NEW)**: `events.json`의 `first_seen`이 오늘인 이벤트 또는 재방문 시 지난 방문 스냅숏에 없던 이벤트에 `NEW` 배지를 붙이고 `새 이벤트` 필터로 모아 봅니다. 첫 방문자에게 전체가 NEW로 도배되지 않도록 `localStorage`의 직전 방문 스냅숏(`ssalmeok:seen-ids:v1`)이 있을 때만 방문 비교를 씁니다.
- **날짜·시각 판정**: 기기 타임존과 무관하게 Asia/Seoul(KST, UTC+9) 고정. 당일 마감 시각(`time`)이 지난 이벤트는 `오늘 마감됨` 배지로 구분해 같은 날 안에서 뒤로 내리고 `완료 숨기기`로 숨길 수 있습니다.
- **공유 · 캘린더 등록**: 이벤트·핫딜 카드의 공유 아이콘(모바일 `navigator.share`, PC 클립보드 복사 + `복사됨` 토스트). `내 응모·발표일`에서 발표일을 Google 캘린더 링크로 열거나 `.ics` 파일로 저정하고, 발표일이 지난 응모는 `발표 확인` 섹션으로 분리합니다.
- **검색**: 띄어쓰기 무시 + 한글 초성 검색(`ㅅㅌㅂㅅ` → `스타벅스`), 입력 120ms 디바운스, 결과 0건 시 `필터 초기화` 버튼.
- **성능**: 첫 진입에는 `events.json`만 먼저 불러오고 `hotdeals.json`은 `#deals` 탭 진입 또는 유휴 시간(`requestIdleCallback`)에 지연 로딩. 썸네일은 `aspect-ratio` 고정으로 CLS를 방지합니다.
- **내 응모·발표일**: 체크한 이벤트를 당첨자 발표일 오름차순으로 모아 보여 줍니다. 마감이 지나 `events.json`에서 빠진 이벤트도 `localStorage` 스냅샷 캐시(`ssalmeok:checked-meta:v1`)로 **발표일+3일**(발표일이 없으면 마감일+3일)까지 남아 있습니다.
- **이벤트 검색**: 기관, 경품, 제목, 정답 키워드 검색. `60건 더 보기` 방식으로 300건 이상도 빠르게 렌더링.
- **응모 완료 체크**: 기존 저장 키 `ssalmeok:done:v1` 그대로 `localStorage`에 기기에만 저장(서버 전송 없음). ID가 유지되어 기존 사용자의 체크가 보존됩니다.
- **정답 보기**: 확인된 퀴즈 정답·시크릿 키워드·SNS 참여 방법을 카드에서 펼쳐 봅니다.
- **오늘의 핫딜**: 7개 카테고리(`전체` · `100원·무료체감` · `식품·음료` · `생필품·육아` · `디지털·가전` · `패션·뷰티` · `해외직구·알리`), 점수 1위 스포트라이트 카드, 2열(모바일)·3~4열(데스크탑) 상품 그리드, 검색, `추천순`(기본)·`할인율 높은순`·`가격 낮은순`·`최신순` 정렬과 `무료배송` 필터, 가격·배송비·추천/댓글/조회·경과 시간 표시. 이미지가 없거나 로드에 실패한 카드는 카테고리 아이콘 + 매장명 플레이스홀더를 보여줍니다. 가격은 쇼핑몰 스타일로 작은 회색 취소선 정가(위) → 빨간 할인율 + 굵은 할인가 + `무배` 뱃지(아래) 순으로 보여줍니다. 썸네일은 `data/img/`에 로컬 저장해 서명 URL 만료를 피합니다. 딜이 400~600건으로 늘어도 부담없도록 `무료 이벤트`처럼 **60건씩 `남은 N건 더 보기`** 방식으로 렌더링합니다.
- **쿠팡 파트너스 배너 · 고지**: 카테고리 레일 아래 `쿠팡 오늘의 골드박스 · 로켓특가` 배너(`rel="sponsored noopener"`)와 필수 고지 문구 “이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.”를 배너 하단·하단 고지에 표시합니다.
- **쿠팡 골드박스 상품**: 맥북 업데이터가 추출한 골드박스 상품은 `source: "coupang_goldbox"` 로 핫딜 목록에 들어오며, 썸네일·정가·할인율·쿠팡 파트너스 제휴 링크(`link.coupang.com/a/...`)가 함께 연결됩니다. 커뮤니티 수집기(`collect_hotdeals.py`)는 이 항목을 다시 긁지 않고 **36시간 신선도**가 지나면 자동 만료시켜 영구 고착을 막습니다.
- **GA4 이벤트 추적**: `tab_switch`, `category_click`, `filter_click`, `date_select`, `event_check`, `event_click`, `deal_click`(제휴 링크 포함) 이벤트를 `gtag('event', …)`로 전송합니다.
- **다크 모드 자동**, Pretendard 타이포그래피, 애드센스 심사 대비 콘텐츠 페이지(`guide.html`, `privacy.html`)

## 폴더 구조

```
ssalmeok-web/
├── index.html                 메인 캘린더 페이지
├── guide.html                 참여 가이드 · 당첨 팁 · 자주 묻는 질문 · 데이터 출처
├── privacy.html               개인정보처리방침
├── assets/
│   ├── style.css              공통 스타일 (라이트/다크)
│   ├── app.js                 이벤트 로딩·달력·필터·검색·체크 저장
│   ├── favicon.svg · og-image.png · icon-192.png · icon-512.png · apple-touch-icon.png
├── manifest.json              PWA 매니페스트 (홈 화면 추가용)
├── data/
│   ├── events.json            무료 이벤트 자동 수집 결과 (collect_events.py)
│   ├── hotdeals.json          오늘의 핫딜 자동 수집 결과 (collect_hotdeals.py)
│   ├── affiliate_links.json   original_url → 제휴 URL 매핑 (선택, 예: 쿠팡 파트너스)
│   └── img/<deal_id>.jpg      핫딜 썸네일 로컬 캐시 (300px JPEG)
├── scripts/
│   ├── collect_events.py      다중 소스 이벤트 수집·정규화·중복 제거
│   ├── collect_hotdeals.py    아카라이브·클리앙·딜바다 핫딜 수집·점수화·썸네일 저장
│   ├── deploy_pages.py        Cloudflare Pages Direct Upload 배포
│   └── seed_events.json       직접 확인한 이벤트 시드(응모 링크·정답·발표일)
├── requirements.txt           의존성 (collect_events는 표준 라이브러리만, collect_hotdeals는 Pillow 사용)
├── robots.txt · sitemap.xml · .nojekyll
└── .github/workflows/update-events.yml
```

## 로컬에서 실행하기

`index.html`은 `fetch('./data/events.json')`으로 데이터를 읽으므로 파일을 더블클릭(`file://`)하지 말고 간단한 HTTP 서버로 열어 주세요.

```bash
cd ssalmeok-web
python3 -m http.server 8000
# 브라우저에서 http://localhost:8000/ 접속
```

테스트용으로 오늘 날짜를 고정하고 싶으면 `http://localhost:8000/?today=2026-12-19` 처럼 `today` 파라미터를 붙일 수 있습니다.

## 이벤트 수집기 (`scripts/collect_events.py`)

Python 3.10+ **표준 라이브러리만** 사용합니다. 아래 공개 소스를 순서대로 호출해 정규화하고 중복을 합친 뒤 오늘(KST) 이후 마감 이벤트만 남겨 `data/events.json`에 씁니다.

| 소스 | 주소 | 방식 |
|---|---|---|
| 유틸픽 경품픽 | `https://utilpick.com/api/events` | 공개 JSON API |
| 오늘역대가 | `https://yeokdaega.pages.dev/data/events.js` + `/events/` | `window.EVENTS` 배열 + 상세 카드 HTML(참여 조건·발표일) |
| 줍줍노트 | `https://event.lalatap.kr/ai.json` (실패 시 `llms.txt`) | 공개 JSON / 텍스트 |
| 날마다.이벤트 | `https://event.nalmada.net/` | 공개 HTML(카드 태그·확인된 정답) |
| 직접 확인 시드 | `scripts/seed_events.json` | 운영자가 직접 확인한 응모 링크·정답·발표일 보강 |

```bash
python3 scripts/collect_events.py                 # 오늘(KST) 기준으로 수집
python3 scripts/collect_events.py --today 2026-12-19 --output data/events.json
python3 scripts/collect_events.py --quiet         # 요약 로그 끄기
```

### 정규화 필드 (`data/events.json`의 `events[]`)

| 필드 | 타입 | 설명 |
|---|---|---|
| `id` | string | 안정적인 이벤트 ID(`ev-` + 제목 해시). 매일 같은 이벤트면 같은 ID라 `localStorage` 완료 체크가 유지됩니다. |
| `title` | string | 화면 표시용 제목 (끝의 “— 경품 100명” 부제는 정리) |
| `org` | string | 주최 기관 |
| `prize` | string | 경품·당첨 인원 |
| `deadline` | `YYYY-MM-DD` | 마감일 (KST) |
| `time` | `HH:MM` 또는 `""` | 마감 시각(23:59는 표시하지 않도록 빈 값) |
| `announce` | `YYYY-MM-DD` 또는 `""` | 당첨자 발표일 |
| `noLogin` | bool | 로그인 없이 응모 가능한지 (`auth_required`·참여 조건 기반) |
| `sns` | bool | 인스타·SNS 팔로우·댓글·공유 등 미션 또는 SNS 채널 조사 여부 |
| `quick` | bool | OX·초성·낱말 퀴즈, 투표 등 ‘10초 컷’ 이벤트 여부 |
| `highValue` | bool | 치킨·케이크·피자, 1만원 이상 상품권·포인트, 전자기기·항공권·숙박 등 고액 경품 여부 |
| `answer` | string | 확인된 정답·시크릿 키워드·참여 방법 (없으면 `""`) |
| `url` | string | 공식 응모 페이지(가능하면 바로 열리는 폼) |
| `category` | string | `survey` · `quiz` · `vote` · `event` · `contest` · `apptech` · `coupon` · `trial` |
| `first_seen` | `YYYY-MM-DD` | 이 이벤트를 처음 수집한 날(직전 `events.json`에서 유지). 오늘 날짜면 카드에 `NEW` 배지. |
| `source` / `sources` | string / string[] | 대표 수집원과 병합된 수집원 목록 |

`data/events.json` 상단에는 `generated_at`, `today`, `count`, `counts`(로그인X·SNS·10초컷·고액·정답 건수), `sources`(소스별 수집 건수·성공 여부)가 함께 들어갑니다.

### 중복 제거 규칙

- 같은 응모 링크(폼 URL) + 제목 유사 → 같은 이벤트로 병합
- 제목 정규화(연도·괄호 부연·기호 제거) 유사도 + 기관 유사도 → 병합
- 제목만 다르고 (주최 기관, 마감일, 경품 금액·인원) 정규화 키가 같으면 병합 (예: `국가유산돌봄 SNS 만족도조사 EVENT` ↔ `SNS 만족도 설문하고 교촌치킨 챙기자`)
- 같은 캠페인의 다른 회차(`이벤트 01/02`, ①·②·③)는 합치지 않음
- 표기 정규화: 경품 인원은 `N명 추첨`(예: `-30명` → `30명 추첨`, `(추첨 200명)` → `(200명 추첨)`, 비어 있는 `00명` → `(인원 미정)`)으로 통일하고 `맞추고` → `맞히고` 같은 맞춤법을 바로잡음
- 제외: 출석체크형 상시 이벤트, 리퍼럴/추천인 유도, 민감 개인정보 요구 문구, 비-https·단축/익명 초대 링크
- 병합 시 필드 우선순위: `seed` > `utilpick` > `nalmada` > `yeokdaega` > `lalatap`
  (제목·응모 링크·정답·발표일은 직접 확인한 시드와 정리된 목록을 우선, 마감일은 다수결)
- 한 소스가 실패해도 나머지 소스로 계속 진행하며, 직전 `data/events.json`에 있던 그 소스의 이벤트로 빈자리를 메웁니다.

## 오늘의 핫딜 수집기 (`scripts/collect_hotdeals.py`)

표준 라이브러리 + **Pillow**(`requirements.txt`)로 동작합니다. Pillow가 없어도 원본 소형 썸네일을 그대로 저장하며 실행됩니다.

- 수집원: `arca.live/b/hotdeal` 초핫딜(`?mode=best`, 최대 15페이지)·최신글(최대 25페이지), `clien.net` 알뜰구매(robots 규칙에 따라 쿼리 없는 주소 2페이지), `dealbada.com` 국내핫딜(최대 15페이지)·해외핫딜(`deal_oversea`, 최대 6페이지), `bbasak.com` 빠삭 국내빠삭(`bbasak1`, 최대 8페이지)·해외빠삭(`bbasak2`, 최대 8페이지). **개드립(`dogdrip.net`)은 금융·적금·이벤트 잡글 유입이 커서 2026-12-20부터 수집하지 않습니다**(기존 누적분도 제거). 요청 간격은 0.2초(`--delay`)로 서버 부담을 줄이며, 목록은 소스(호스트)별로 한 스레드씩 병렬 수집합니다. 뽐뿌·루리웹·퀘이사존·어미새·쿨엔조이·다나와 DPG·에펨코리아 등은 해외 IP 차단(403)·Cloudflare 챌린지·연결 불가로 수집하지 않습니다.
- 니치 제외: 피규어·넨도로이드·아크릴 스탠드·굿즈·프라모델·건프라·포토카드·TCG·스태츄·블루아카이브·원신·홀로라이브 등 서브컬처/니치 수집품은 목록에서 제외(대중 수요 중심). `포카칩`은 제외 패턴에서 제외.
- 진짜 핫딜 판별: 가격>0·광고/이벤트 아님·품절/종료 아님·14일(336시간) 이내. 참여도 기준을 낮춰 **숨은 꿀딜**을 함께 수용합니다 — arca (추천 5·불꽃·댓글 15 + 댓글 3) 또는 (추천/댓글 2+ , 36시간 이내 & 할인 30%+·꿀딜 키워드), clien (추천 3·댓글 5) 또는 추천 2+, dealbada 조회 200+, 빠삭 (조회 30·24시간 이내·꿀딜 신호).
- **진짜 상품 특가 정제(`apply_genuine_filter`)**: ① 개드립 소스 제외 ② 제목에 `꽁으로·꽁돈·적금·예금·계좌·개설·체크카드·신용카드 발급·카드 발급·가입 이벤트·응모·무료나눔·추천인·초대코드·설문·앱테크·리워드·출석체크·포인트 적립·페이 적립·쇼핑라이브·종합 차트·적립 차트·페이백·캐시백·대출·청약·당첨자 발표` 또는 `오프라인 추첨·추첨판매·래플·타겟/개인화 쿠폰·항공권/숙박·체험단·모집·사전예약`이 들어간 비할인/낚시성 글 제외(`JUNK_DEAL_PAT`) — 퀘이사존의 `네이버페이 적립 …/쇼핑라이브/… 종합 차트`, 오프라인 추첨판매(`[오프라인 추첨판매] ASUS ROG ASTRAL RTX 5090`), 토스쇼핑 타겟 쿠폰 글(`[타겟 쿠폰 적용가]`, `타겟)`, `타켓_`) 차단. `타겟 아닙니다_…`처럼 타겟이 아닌 정상 딜은 매칭하지 않습니다. ③ 화이트리스트 공식 쇼핑몰 직행 `original_url`이 없는 딜(커뮤니티 원문으로만 연결되는 딜)은 **최종 결과에서 전면 제외**. 상세 조회는 아카라이브·딜바다(관련링크)·빠삭·클리앙(구매링크)에서 `original_url`을 확인합니다(`--detail-limit 250`, 워커 5개 병렬 `--detail-workers`).
- **제휴 우선 차등 필터·랭킹**: 제휴 딜(`data/affiliate_links.json` 매칭 또는 쿠팡·링크프라이스 승인 몰 상품 — `AFFILIATE_APPROVED_DOMAINS`)은 **최소 품질 하한선**을 충족할 때만 포함하고 랭킹 점수 **+15**로 상단 우선 배치합니다(`filter_tier: "affiliate"`, `is_affiliate: true`). 하한(2026-12-20 전수 감사 보강): `추천 2 이상` OR `댓글 4 이상` OR (`할인율 15% 이상` & `정가 > 판매가`) OR (`딜바다·빠삭`처럼 추천·댓글 반응이 없는 집계 게시판 & `조회 1,500 이상` — `VOTE_LESS_SOURCES`). 추천 0~1·댓글 0~2인 무반응 글은 `filters.excluded.affiliate_low_quality`로 제외됩니다. 비제휴 쇼핑몰 딜(네이버·카카오·톡딜·스팀·11번가·알리·컬리·오늘의집·무신사 등 아직 제휴 미승인 몰)은 **더 엄격한 컷** — `추천 8 이상` OR `댓글 15 이상` OR (`할인율 15% 이상` & `정가 > 판매가`) 중 하나 이상을 충족하는 검증된 진짜 특가만 유지하고, 투표 없는 게시판에서 할인율만으로 통과하는 글은 `조회 1,500 이상`도 함께 요구합니다(`filter_tier: "non_affiliate"`). 제외 사유별 건수는 `data/hotdeals.json`의 `filters.excluded`(`dogdrip_source`·`junk_title`·`no_original_url`·`affiliate_low_quality`·`non_affiliate_strict_cut`)에 기록됩니다.
- 점수: `(√(3×min(추천,50) + 0.5×min(댓글,100) + min(조회,20000)/1000 + 불꽃 3) × 13 + 보너스) × 최신성 × 대중 카테고리 × 제휴몰 + 제휴 딜 가산 15`.
  - 보너스: 할인율(40%+ 가산, 20%+ 중간, 10%+ 소폭), 꿀딜 키워드(`100원·무료·역대가·대란·선착순·최저가·1+1·반값·타임세일` 등, 최대 3개×6), `won100` +10, 12시간 이내 +8
  - 최신성: 6시간 이내 ×1.65 → 12시간 ×1.55 → 24시간 ×1.40 → 36시간 ×1.25 → 48시간 ×1.12 → 72시간 ×0.95 → 96시간 ×0.78 → 120시간 ×0.60 → 그 이상 ×0.45
  - 대중 카테고리: `food` 1.15 · `living` 1.12 · `won100` 1.20 · `digital` 1.07 · `fashion` 1.0 · `overseas` 0.95 / 제휴 가능 몰(쿠팡·지마켓·옥션·롯데온·SSG·11번가·하이마트·토스쇼핑·톡딜·CJ더마켓·네이버·알리 등) ×1.12
- 정가(`original_price`)·할인율(`discount_rate`): 근거가 확인되는 숫자만 저장하고 지어내지 않습니다. ① 커뮤니티 제목·본문의 `정가·원가·정상가·기존가·평소·시중가 X원` 라벨, `X원 → Y원`·`X원 -> Y원` 가격쌍(딜의 판매가와 일치할 때만) ② `price`와 할인율이 모두 확인되면 정가를 백원 단위 반올림으로 역산, 정가와 판매가가 모두 있으면 할인율을 3~90% 범위에서 자동 계산 ③ **쇼핑몰 직접 파싱**: `original_url`이 있는데 정가가 없는 딜 중, 이 환경(해외 IP)에서 차단 없이 HTTP 200으로 열리는 몰만 상품 페이지의 JSON-LD·OpenGraph·가격 DOM에서 정가/소비자가/할인전가격을 읽습니다 — `cjthemarket.com`(`price__original` 취소선), `store.steampowered.com`(원화 `cc=kr`의 `discount_original_price`), `hmall.com`·`toss.shopping`·`store.kakao.com`(generic). 페이지의 현재 판매가가 딜 가격과 다르면 다른 옵션·구성의 정가일 수 있어 채우지 않고, `original_price > price` 및 `3 <= discount_rate <= 90`일 때만 채웁니다(`price_source: "mall"`). 차단(403·429·302 챌린지 등)이 확인된 몰은 이번 실행에서 즉시 제외하며 gmarket·auction·lotteon·ssg·e-himart·11st·aliexpress·naver·ohou·musinsa 등은 해외 IP 차단으로 시도하지 않습니다(`--no-mall-price`로 끔) ④ **네이버 쇼핑 검색 오픈API** — `original_price`가 아직 비어 있는 딜만 `https://openapi.naver.com/v1/search/shop.json`(헤더 `X-Naver-Client-Id`·`X-Naver-Client-Secret`, `display=5`, `sort=sim`, `exclude=used:rental`)으로 조회합니다. 딜 제목에서 괄호·매장명·수식어(`지역별 상이)`, `[타겟 쿠폰 적용가]`, `역대가` 등)·홍보 문구·할인율 표기를 뺀 핵심 상품명으로 검색하고, ① 상품명 토큰 60% 이상·2개 이상 일치, ② 모델명·GB/TB·% 등 숫자가 든 식별 토큰 전부 일치, ③ 수량·용량 단위 일치(`N개·N병·N팩·N판·N롤·N구·N박스·N봉·N포·N캔·N입·Nkg·Ng·NmL·NL` 등 — `kg↔g`, `L↔mL` 환산, 단품 최저가를 20개입 가격과 비교하지 않도록 어긋나면 스킵, 딜 제목에 수량이 없는데 결과가 묶음·박스·여러 종이면 스킵), ④ `2+1` 등 묶음 표기 일치, ⑤ 중고·단종·판매예정 상품(`productType` 4~12) 아님을 모두 통과한 일반 상품 최저가 `lprice`만 `lprice > price`이고 `5 <= discount_rate <= 85`일 때 `original_price = lprice`, `price_source: "naver_api"`로 채웁니다. 세일 배너·모음전 같은 상품 아닌 글은 제외합니다(`--no-naver-price`로 끔). 키가 없으면 기존 HTML 쇼핑 검색(상위 56건, `--external-price-delay` 0.3초, 차단 시 즉시 중단)으로 대체합니다(`--no-external-price`로 끔). `반값`(=50), 적립·캐시백·쿠폰·수수료 등은 할인율에서 제외하고, `최대 85%~`·`44,390원 부터` 같은 상한·시작가 표기는 정가 역산에 쓰지 않으며 근거가 없으면 `null`입니다.
- 네이버 API 키: `NAVER_CLIENT_ID`·`NAVER_CLIENT_SECRET` 환경변수(또는 저장소 루트 `.env` — gitignored)로 읽습니다. 로컬은 `.env`, GitHub Actions는 Repository secret `NAVER_CLIENT_ID`·`NAVER_CLIENT_SECRET`에 넣고 워크플로의 핫딜 수집 단계에 같은 이름의 env로 전달합니다.
- 누적: 기존 `data/hotdeals.json`과 합쳐 14일 지난 딜·품절/종료 딜·니치 상품·개드립·비할인 잡글을 정리합니다.
- 원본 구매 링크(`original_url`): arca·딜바다(관련링크)·빠삭·클리앙(구매링크) 상세 페이지의 구매 링크를 저장하되, 화이트리스트에 없는 링크는 `""`로 비우며 **`original_url`이 비면 최종 결과에서 제외**합니다. **검증된 쇼핑몰·공식 브랜드·플랫폼 화이트리스트**(`ORIGINAL_URL_WHITELIST` — coupang·gmarket·auction·11st·lotteon·ssg·emart.ssg·naver·smartstore.naver·brand.naver·shopping.naver·kakao·shopping.toss.im·toss.shopping·aliexpress·amazon·steampowered·cjthemarket·e-himart·hmall·kurly·oliveyoung·musinsa·ohou·yes24·kyobobook·ypbooks·wconcept·pulmuone·iherb·lotteimall·nsmall·gongyoungshop·wingeat·lenovo·samsung·lge·apple·mcdonalds·kfc·fanatical·humblebundle·epicgames·nintendo·playstation·klook·agoda·yanolja·myrealtrip·kkday·shein·qoo10 및 제휴 변환 `link.coupang.com`·`click.linkprice.com` 등) 호스트일 때만 채웁니다. 상대경로·경고 페이지·비-http 링크, 단축 URL(bit.ly·me2.do·tinyurl.com·t.co·naver.me 등), 낯선 개인 도메인, 블랙리스트(`ORIGINAL_URL_BLACKLIST` — point.pay.naver.com, blog/cafe/flight/shoppinglive.naver.com, rpp.gmarket.co.kr, tv.apple.com 등 화이트리스트 도메인 하위의 비상품 페이지), `event.*`·`promotion.*` 이벤트 전용 호스트 라벨(`ORIGINAL_URL_EVENT_LABELS`), 홈 경로(`/`), 기획전·카테고리·로그인 게이트 경로(`/display/shop/`·`/category/`·`/member/gate/`)와 `exhib=` 파라미터는 `original_url = ""`로 비워 사용자가 원문 커뮤니티 글(`url`)과 댓글 검증을 거쳐 판단하게 합니다. 기존 `data/hotdeals.json`도 같은 기준으로 일괄 정리합니다.
- 카테고리 자동 분류(`cat`): `overseas`(알리·테무·아마존·딜바다/빠삭 해외) → `won100`(2,000원 이하·100원/0원/무료 키워드) → `food`·`living`·`digital`·`fashion` 키워드 점수 + 원문 카테고리 힌트. `솜사탕축`처럼 기계식 키보드 스위치 명칭은 식품 키워드로 보지 않고, 키보드·모니터·컴퓨터 같은 전자기기 명사가 있으면 식품 키워드에 우선합니다.
- 제목 거르기(`JUNK_DEAL_PAT`) 보강: `업데이트 예정` 같은 미완성/임시 제목, 출시 전 차세대 아이폰(18·19) 허구·노이즈 글, 출석체크·리퍼럴/추천인 유도, 민감 개인정보 요구 글도 제외합니다.
- 썸네일: 각 소스의 고화질 썸네일을 받아 상단 정사각 크롭 → 300×300 JPEG(품질 82)로 `data/img/<deal_id>.jpg`에 저장하고, 더 이상 쓰지 않는 이미지는 정리합니다.
- 제휴 링크: `data/affiliate_links.json`에 `{"{original_url}": "{affiliate_url}"}` 형식으로 적어 두면 프론트에서 해당 딜의 링크를 자동으로 교체합니다(원본 URL은 그대로 보존). 링크프라이스 오픈 API(`a_id=A100712541`)로 승인 몰(gmarket·auction·lotteon·ssg·e-himart·hmall·cjthemarket·yes24·kyobobook·wconcept·toss.shopping·pulmuone·iherb·lotteimall·nsmall·gongyoungshop·wingeat·lenovo·ypbooks·halfclub·clubclio·shokz·marshall·fanatical·klook·agoda·yanolja·kkday·myrealtrip·socar·soomgo·kr.shein 등, 승인 대기 11st·kurly·aliexpress 포함)의 `original_url`을 자동 변환해 병합합니다. `result == 'S'`인 정상 URL만 저장하고, 기존 수동 매핑(쿠팡 파트너스 49건 등)은 덮어쓰지 않습니다.

```bash
python3 scripts/collect_hotdeals.py                       # 전체 수집 (기본 delay 0.2s · 상세 250건 · 워커 5개)
python3 scripts/collect_hotdeals.py --detail-workers 6 --affiliate-delay 0.15   # 시간 제한(5분) 환경용 병렬 상세 조회
python3 scripts/collect_hotdeals.py --no-images --no-detail --arca-new-pages 2   # 빠른 점검
python3 scripts/collect_hotdeals.py --delay 1.0           # 천천히 수집
python3 scripts/collect_hotdeals.py --no-naver-price      # 네이버 쇼핑 오픈API 정가 비교 없이
python3 scripts/collect_hotdeals.py --no-external-price   # 키가 없을 때의 HTML 쇼핑 검색 폴백 없이
python3 scripts/collect_hotdeals.py --no-mall-price       # 쇼핑몰 직접 정가 파싱 없이
```

`data/hotdeals.json` 필드: `id`, `source`, `feed`, `url`, `source_label`, `title`, `store`, `price`, `price_text`, `original_price`, `discount_rate`, `price_source`(선택: `mall`·`naver_api`), `delivery`, `shipping`, `category_raw`, `cat`, `original_url`, `affiliate_url`(선택: `affiliate_links.json`에 매핑이 있는 딜의 제휴 링크), `is_affiliate`(제휴 딜 여부), `filter_tier`(`affiliate`·`non_affiliate`), `detail_at`, `image`, `posted_at`, `first_seen`, `last_seen`, `score`, `base_score`, `age_hours`, `upvotes`, `comments`, `views`, `fire` 및 상단의 `generated_at`, `count`, `counts`(카테고리·소스별·이미지·원본링크·할인율·정가·제휴링크·제휴/비제휴 딜 수), `filters`(제휴 비율 `affiliate_ratio`, 제외 사유별 건수 `excluded`, 적용 규칙 `rules`), `sources`.

## GitHub Actions 자동 갱신

> 저장소 파일 목록에 `.github/workflows/update-events.yml`이 없다면, `scripts/update-events.workflow.yml`에 같은 내용이 있습니다. GitHub에서 **Add file → Create new file** 로 경로를 `.github/workflows/update-events.yml`로 지정하고 이 파일 내용을 그대로 붙여 넣어 커밋하세요.


`.github/workflows/update-events.yml`

- 실행 시각: 매일 **12:00 KST** (`cron: '0 3 * * *'`, 03:00 UTC) + 수동 실행(`workflow_dispatch`)
- `permissions: contents: write` 로 `GITHUB_TOKEN`이 저장소에 커밋·푸시할 수 있게 함
- `python scripts/collect_events.py --today "$(TZ=Asia/Seoul date +%F)"` 실행 → `python scripts/collect_hotdeals.py` 실행(실패해도 `continue-on-error`로 기존 핫딜 데이터를 유지한 채 계속) → JSON 검증 → `data/`(events·hotdeals·img)가 바뀐 경우에만 `github-actions[bot]` 이름으로 커밋·푸시 → `python scripts/deploy_pages.py`로 Cloudflare Pages(`todayssal`) 배포(저장소 시크릿 `CF_PAGES_TOKEN` 사용)
- 첫 실행은 Actions 탭에서 `Update events data` → **Run workflow** 를 누르거나:

```bash
gh workflow run update-events.yml -R amelikano/ssal
gh run list --workflow update-events.yml -R amelikano/ssal
```

> 저장소 Settings → Actions → General → Workflow permissions 가 “Read repository contents and packages permissions”여도 워크플로 파일에 선언한 `permissions: contents: write`가 우선 적용됩니다. 만약 push가 403으로 실패하면 “Read and write permissions”로 바꿔 주세요.

> **핫딜 단계 안전장치**: 저장소의 `.github/workflows/update-events.yml`이 아직 `scripts/update-events.workflow.yml` 템플릿(핫딜 수집 단계 포함)으로 교체되기 전에는, GitHub Actions에서 `scripts/collect_events.py`가 끝난 뒤 워크플로에 `collect_hotdeals` 단계가 없는지 확인하고 `scripts/collect_hotdeals.py`를 이어서 실행합니다(로컬 실행에서는 동작하지 않음). 워크플로를 템플릿으로 바꾸면 이 안전장치는 자동으로 꺼집니다.

## 배포 방법

### 1) Cloudflare Pages (현재 배포 방식)

- 프로젝트: `todayssal` → <https://todayssal.pages.dev/> (Direct Upload 프로젝트, `production_branch=main`)
- 공개 파일(`index.html`, `guide.html`, `privacy.html`, `manifest.json`, `assets/*`, `data/events.json`, `data/hotdeals.json`, `data/affiliate_links.json`, `data/img/*`, `robots.txt`, `sitemap.xml`)만 골라 Cloudflare Pages API로 배포한다. README·scripts 등 저장소 파일은 배포에서 자동 제외된다.

```bash
cd work/ssalmeok-web
CF_PAGES_TOKEN="$CF_PAGES_TOKEN" python3 scripts/deploy_pages.py --message "chore: 이벤트 데이터 자동 갱신"
```

- `CF_PAGES_TOKEN`은 금고(vault)의 이름 있는 비밀값 `CF_PAGES_TOKEN`(권한: Cloudflare Pages:Edit, 계정 `bdb030994a0ce1994ccaa707a9fa9ce9`)이다. 값은 채팅·파일에 쓰지 않는다.
- GitHub Actions에서는 같은 이름의 Repository secret `CF_PAGES_TOKEN`(Settings → Secrets and variables → Actions)으로 전달된다.
- `--directory`로 다른 폴더를 배포할 수 있고, `--dry-run`으로 업로드 전 파일 목록만 확인할 수 있다.

### 2) GitHub Pages (기존 호스팅 — 현재 미사용)

1. 이 폴더(`ssalmeok-web`)를 GitHub 저장소의 루트로 푸시합니다. (`.nojekyll` 포함 → Jekyll 처리 없이 정적 파일 그대로 배포)
2. 저장소 **Settings → Pages → Build and deployment → Source: Deploy from a branch**, Branch: `main` / `/ (root)` 선택.
3. 1~2분 뒤 `https://<계정>.github.io/<저장소>/` 에서 열립니다.

## 광고 · 제휴 고지

- 현재 수익화는 **오늘의 핫딜** 화면의 쿠팡 파트너스 배너(`https://link.coupang.com/a/jC3p0vwITY`, `rel="sponsored noopener"`)와 `data/affiliate_links.json` 기반 제휴 링크 교체입니다. 핫딜 화면 배너 하단과 하단 고지에 “이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.”라는 필수 고지 문구를 표시합니다.
- 향후 애드센스를 붙일 때는 `index.html`의 `</head>`에 코드를 추가하고 `<main>` 안에 광고 영역을 넣으면 됩니다. 심사용 콘텐츠 페이지로 `guide.html`(참여 가이드·당첨 팁·FAQ·데이터 출처), `privacy.html`(개인정보처리방침), `robots.txt`, `sitemap.xml`을 포함했습니다.
- 승인 후 `ads.txt`(게시자 ID 포함)를 루트에 추가하세요.

## 주의 · 면책

- 이 사이트는 공개된 이벤트 정보와 핫딜 정보를 정리해 안내만 합니다. 응모 대행·당첨 예측·당첨 보장·상품 판매를 하지 않습니다.
- 핫딜의 가격·배송비·재고·품절 여부는 쇼핑몰 사정으로 바뀔 수 있으며, 일부 링크는 제휴 마케팅 링크(쿠팡 파트너스 등)입니다.
- 마감일·경품·당첨 인원·참여 자격은 주최 기관 사정으로 바뀔 수 있으며, **주최 기관의 공지가 항상 우선**합니다.
- 개인정보는 공식 응모 페이지에만 입력하세요. 사이트는 개인정보를 수집하지 않고, 완료 체크는 브라우저에만 저장됩니다.
