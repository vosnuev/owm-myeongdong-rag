# K-뷰티 성분 가이드 웹앱 (skincare-guide)

## 목표
- agy 대화(62213510-…)에서 만든 `skincare_ingredient_guide_slides.html`을 Vercel 정적 웹앱으로 배포
- 모바일에서 보기 쉽게 개선

## 이전 대화에서 사용자가 요청했던 것 (유지할 것)
1. 카테고리(현재 8개) → 성분 클릭 시 왼쪽 사이드바 레이아웃
2. 작용 메커니즘은 쉬운 인포그래픽 + 영어/한국어 병기 (외국인도 이해)
3. 상담 추천은 `-` 형태 짧은 요약 (바르는 순서, 조합)
4. 제품 카드: 왼쪽 작은 사진 / 오른쪽 설명, 가격 없음, 제형(선케어·세럼앰플 등) 색 구분
5. 텍스처별 필터 (세럼·크림·로션·앰플 등)
6. 색상: 세이지 그린 + 리넨 베이지, 색·아이콘·도형 최소화
7. 무기자차 vs 유기자차 비교표 + 장단점 + 쉬운 개념 설명
8. 성분 설명이 가장 중요 → 크게, 매거진 형태

## 모바일 개선 계획
| # | 문제 | 해결 |
|---|------|------|
| 1 | 인포그래픽 SVG(540px 폭)가 폰에서 글자 6px 수준으로 축소 | 모바일에선 SVG 텍스트를 읽어 세로 단계 리스트(01→02→03)로 표시 |
| 2 | 본문 글자 12px 이하가 대부분 | 모바일에서 글자 크기 한 단계 키움 |
| 3 | 상단 경로(breadcrumb) 바가 좁은 화면에서 넘침 | 모바일은 숨기고 하단 고정 바(이전 · 목록 · 다음) |
| 4 | 비교표 3열이 좁음 | 모바일은 항목별 카드로 쌓아서 표시 |
| 5 | 주소창 때문에 100vh가 잘림 | 100dvh + safe-area 대응 |
| 6 | 검색창 포커스 시 iOS 자동 확대 | 모바일 input 16px |
| 7 | 성분 넘기기 불편 | 좌우 스와이프로 이전/다음 성분 |
| 8 | 웹앱 느낌 | manifest + 아이콘 (홈 화면에 추가) |

## 배포
- Vercel 정적 배포 (`public/` 폴더), 빌드 없음
- Vercel 프로젝트는 `feat/skincare-guide-web` 브랜치를 보고 있음 (main에도 병합해 두 브랜치 모두 유지)

## 데이터 (노션 제품 DB 연동)
- 원본: 노션 제품 DB data source `f6c5efb5-ffaa-4723-bff9-c4b55f7dfbc9` (2026-12 기준 1,444행)
- 제품 데이터는 `public/index.html`의 `const appData` 안에 직접 들어 있음 (빌드 없음 → 스크립트로 갱신)
- `appData.all_products` = 노션 1,444행 전량. 왼쪽 메뉴 '전체 제품 목록'과 검색,
  관리자 설정이 이 목록을 쓴다.
- `appData.categories` = 8개 피부 고민 카테고리(2026-12-10 개편):
  1. 피부 장벽 & 수분 보습 · 2. 피부 진정 & 리페어 재생 · 3. 미백 & 색소침착 ·
  4. 글로우 & 광채 · 5. 탄력 & 안티에이징 · 주름 · 6. 각질 & 트러블 케어 ·
  7. 모공 & 피지 · 8. 선케어 & 이너뷰티. 한 성분은 한 카테고리에만 속하고,
  `appData.ingredients[*].cat` 의 표기가 카테고리 이름과 같아야 한다
  (`tests/categories.test.js`가 검사). 손님 맞춤 상담(`public/consult.js`)의
  고민 8개도 같은 카테고리 id(cat1~cat8)에 1:1로 붙는다.
- `appData.ingredients` = 26개 성분 섹션. 노션 `핵심 성분`이 있는 199개 + 제품명·제조사 전성분으로
  확인한 247개(2026-12 기준, `ing_source: "inferred"`)가 들어 있다.
- 성분을 확인할 수 없는 998개는 `gsub`(med / supp / beauty / oral / life / etc)로 묶여
  사이드바 '기타 · 일반/의약품 (성분 미분류)' 아래에 나온다(의약품·건강기능식품·구강·잡화·성분 미확인 화장품).
- 검색: 사이드바(모바일 포함) 검색창에 입력하면 결과가 오른쪽 화면에 바로 뜬다. 입력 중에는 화면·스크롤·
  포커스·커서를 건드리지 않고 결과만 다시 그리며, 검색어를 다 지워도 검색 화면에 머문다
  (이전 화면은 '← 이전 화면'으로만). 입력칸 밖에서 누른 백스페이스는 브라우저 '뒤로 가기'로 쓰이지 않는다.
  띄어쓰기·대소문자 무시(`칼슘본딩` → `칼슘 본딩`), 제품명·브랜드·제형·성분·고민·한 줄 특징을 검색한다.
- 진열 위치는 `content/locations.json` → `public/locations.js` (`window.productOverrides`)로 분리
- 제품 사진은 `public/img/{노션 페이지 id}.webp` (공개 노션 spotless-leotard-8ad 페이지에서 수집)

### 자동 분류 규칙
- `tools/ingredient_rules.py`: 제품명에 성분명이 있으면 해당 성분 섹션으로, 없으면 기타 묶음으로 보낸다.
  의약품·의료기기·구강용품은 성분 섹션에 넣지 않는다. 추측 매칭 금지.
- 제조사 전성분으로 확인한 제품은 `OVERRIDES`에 근거 문구와 함께 적는다(예: 닥터멜락신 칼슘 본딩 라인).
- 분류 결과는 `content/ingredient_classification.json`에 제품별 근거와 함께 남는다.

### 갱신 방법
```
cd skincare-guide
python3 tools/sync_notion.py --notion <노션 제품 DB 추출 JSON>
python3 tools/notion_images.py <이미지 없는 제품 id 목록 JSON> public/img
```
- `sync_notion.py`는 26개 성분 섹션을 `핵심 성분` + 자동 분류 결과로 다시 맞추고 `total_prods`를
  재계산하며, `appData.all_products`(전량)와 위치 데이터, `content/products_snapshot.json`을 함께 만든다.
  노션이 비어 있는 값은 기존 값을 지우지 않는다.
- 이미 들어 있는 데이터에 규칙만 다시 적용하려면 `python3 tools/apply_classification.py`.
- 새 선케어 제품의 자차 구분은 `--sun-type <id>=무기자차|유기자차|혼합자차`로 고정한다.

## 알려진 한계
- 제품 사진 3개(바하르 하이드로 페이셜 클렌저, 레필레오 비타민C 24 앰플·골드 콜라겐 5D 마스크)는
  공개 노션에 사진이 없어 회색 자리로 표시됨
- 노션에서 `한 줄 특징`이 비어 있는 신규 제품은 `핵심 성분·고민`을 그대로 옮긴 요약 문구를 표시
- Tailwind CDN 사용 (운영용으로는 빌드 방식 권장)

## 제품 상세 (한글 · English) — 2026-12-04

- 제품 카드(검색 결과·성분별 목록·전체 목록·기타 목록)를 누르면 상세 모달이 열린다.
  상단에 사진·브랜드·제품명·카테고리·가격·진열 위치·핵심 성분 태그, 본문에
  **효과·기능 / 추천 대상 / 같이 쓰면 좋은 제품**을 한글과 영어로 함께 보여 준다.
- 카드 왼쪽 사진 아래 카테고리 밑에 핵심 성분 태그를 최대 3개 표시하고, 태그를 누르면
  해당 성분 가이드(`selectIngredient`)로 이동한다(`event.stopPropagation()`으로 모달과 분리).
- 상세 데이터는 `public/product-details.json`(1,444개, 약 870KB)이고 첫 클릭 때 한 번만 받아 캐시한다.
  각 항목: `price`, `src`, `fx`/`who`/`pair` 각각 `{ko:[], en:[]}`, 성분 미등록 제품은 `note`.
- 생성 근거(`src`): 노션 페이지 본문 파싱 234 · 핵심 성분 가이드 지식 240 · 제품명 제형 인식 376 ·
  품목 인식 393 · 그룹 기본 안내 201. 노션 본문이 없는 제품은 지어내지 않고
  제품명·카테고리·성분 가이드 범위에서만 쓴다.
- 다시 만들기:
  ```
  python3 tools/build_product_details.py            # public/index.html + content/notion_details.json + content/notion_prices.json
  ```
  `content/notion_details.json`은 노션 제품 DB 페이지 본문(`notion pages inspect`)에서 뽑은
  상담 포인트·추천 대상·함께 쓰면 좋은 제품·성분표이고, `content/notion_prices.json`은 노션 `가격` 값이다.

## 손님 맞춤 상담 (`public/consult.js`) — 2026-12-10

- 흐름: 피부 타입(건너뛰기 가능) → 고민(다중 선택) → 맞춤 스킨케어 가이드. 순수 계산은 `buildGuide()`이고
  `tests/consult.test.js`가 검사한다.
- 제품 카드의 **구매** 버튼으로 산 제품을 체크하면 맨 아래 '손님 상담 기록'에 모이고, 국적·특이사항을 적어
  `POST /api/consult-log`로 노션 고민상담 DB에 보낸다(실패하면 이 기기 `localStorage`에 남고 CSV로 내보낼 수 있다).
- 3단계 가이드 상단 카드에는 **손님 상담 기록 바로가기 ↓** 버튼이 있다. 구매 체크가 있으면
  `(N개)`가 함께 보이고(`recordJumpLabel()`), 누르면 `Consult.jumpToRecord()`가
  `#consultRecord` 섹션으로 `scrollIntoView({ behavior: "smooth", block: "start" })` 이동한 뒤
  `.consult-jump-flash`로 테두리를 한 번 강조한다(모션 최소화 설정에서는 강조 생략).
