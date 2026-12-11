// Run: node --test skincare-guide/tests/*.test.js
// 팜포털 신규 동기화(2026-12-11)와 성분 분류 규칙이 데이터와 어긋나지 않는지 확인한다.
// - 팜포털에서 새로 등록된 상품이 all_products 에 카테고리와 함께 들어와 있고
// - 성분은 '제품명 키워드' 또는 제조사 전성분 근거가 있을 때만 붙어 있으며
// - 성분 섹션에 들어간 제품은 모두 성분 목록을 갖고 있다.
const test = require("node:test");
const assert = require("node:assert/strict");
const { readAppData } = require("./helpers/page");

const fs = require("node:fs");
const path = require("node:path");

const appData = readAppData();
const all = appData.all_products;
const EVIDENCE = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "content", "ingredient_evidence.json"), "utf8"));

// 2026-12-11 팜포털 신규 등록 상품(노션 제품 DB 신규 행)
const NEW_FROM_PORTAL = [
  "ASCE엑소밤",
  "그레이스 데이 보톡스 마스크팩",
  "디오라인티 현탁용분말 30포 (10포x3)",
  "레비온알엑스 피디알엔이지에프선크림",
  "레티놀 마스크팩",
  "리들톡스 2스텝 리프팅 마스크팩",
  "리쥬올 립세럼세트",
  "맥스콘드로이틴30포",
  "바이오 하야치 민트치실",
  "블루CPR xmas 기획 세트",
  "아르베 버터버터 핸드 밤",
  "아르베 유자 핸드 밤",
  "아즈렌에스크림",
  "앱솔루트콜라겐 9.0 (30포)",
  "에띠어리 더마42 세트",
  "에띠어리 리쥬엑토(50+50+30)",
  "에띠어리 크리스마스세트",
  "옵티팜립세럼 세트",
  "컨디션스틱젤리그린애플맛10입",
  "컨디션스틱형 (그린애플맛)",
  "컨디션스틱형 제로 (망고맛)",
  "컨디션스틱형 제로 (샤인머스캣맛)",
  "코자아 오리지널 드링크",
  "테이핑발목밴드L DR-A090",
  "텐더가든 스킨 리뉴얼 듀얼 부스팅 세트 02 레드",
  "텐더가든 스킨 리뉴얼 듀얼 부스팅 세트 03 블루",
  "텐더가든 스킨 리뉴얼 듀얼 부스팅 세트 옐로우",
  "텐더가든 스킨 리뉴얼 선 세럼",
  "텐더가든 스킨 리뉴얼 크림 시트 마스크 30g 5매",
  "판피린큐액 5병",
  "스트레스세트",
  "에바치온180cap(병)",
  "치간칫솔-10P SSS",
  "치간칫솔-7P SS",
  "치간칫솔-7P SSS",
];

const byName = new Map(all.map(p => [p.name, p]));

test("전체 제품 수는 노션 제품 DB 1,479행에서 중복·빈 행 17건을 뺀 1,462건이다", () => {
  assert.equal(all.length, 1462);
});

test("팜포털 신규 상품 35건이 모두 카테고리와 함께 들어와 있다", () => {
  const missing = NEW_FROM_PORTAL.filter(n => !byName.has(n));
  assert.deepEqual(missing, [], `빠진 신규 상품: ${missing.join(", ")}`);
  NEW_FROM_PORTAL.forEach(n => {
    const p = byName.get(n);
    assert.ok(p.category && p.category !== "미분류", `${n}: 카테고리 없음`);
  });
});

test("성분 목록은 비어 있지 않고, 자동 분류 제품은 근거 문구를 갖고 있다", () => {
  const empty = all.filter(p => Array.isArray(p.ingredients) && p.ingredients.length === 0);
  assert.deepEqual(empty.map(p => p.name), [], "빈 성분 배열");
  const inferredNoEvidence = all.filter(p => p.ing_source === "inferred" && !p.ing_evidence);
  assert.deepEqual(inferredNoEvidence.map(p => p.name), [], "근거 없는 자동 분류");
  // 노션 '핵심 성분'에서 온 제품은 자동분류 표시가 없고, 자동분류 제품은 표시가 있다
  const inferred = all.filter(p => p.ing_source === "inferred");
  assert.ok(inferred.every(p => p.ingredients.length > 0));
});

test("자동 분류 근거는 '제품명 키워드' 또는 '제조사 전성분' 문구다", () => {
  const inferred = all.filter(p => p.ing_source === "inferred");
  assert.ok(inferred.length > 0, "자동 분류된 제품이 없다");
  inferred.forEach(p => {
    assert.match(p.ing_evidence, /제품명 키워드|제조사 전성분|공식|전성분/, `${p.name}: 근거 문구 없음`);
  });
});

test("성분 섹션의 모든 제품은 해당 성분을 갖고 있다", () => {
  Object.entries(appData.ingredients).forEach(([ing, meta]) => {
    meta.products.forEach(p => {
      assert.ok(Array.isArray(p.ingredients), `${ing} / ${p.name}: 성분 목록 없음`);
      assert.ok(p.ingredients.includes(ing), `${ing} 섹션에 성분이 없는 제품: ${p.name}`);
    });
    assert.equal(meta.total_prods, meta.products.length, `${ing}: total_prods 불일치`);
  });
});

test("공식 전성분으로 확인한 제품은 근거 파일과 같은 성분·카테고리를 갖고 그 성분 섹션에 들어간다", () => {
  const byId = new Map(all.map(p => [p.id, p]));
  const missing = [];
  EVIDENCE.items.forEach(it => {
    const p = byId.get(it.id);
    assert.ok(p, `제품 없음: ${it.name}`);
    it.actives.forEach(ing => {
      assert.ok(p.ingredients.includes(ing), `${it.name}: ${ing} 성분 없음`);
      const meta = appData.ingredients[ing];
      assert.ok(meta, `${ing} 성분 섹션 없음`);
      if (!meta.products.some(x => x.id === it.id)) missing.push(`${it.name} → ${ing}`);
    });
    if (it.category) assert.equal(p.category, it.category, `${it.name}: 카테고리 불일치`);
    assert.ok(it.evidence && it.source, `${it.name}: 근거·출처 비어 있음`);
  });
  assert.deepEqual(missing, [], "성분 섹션 누락");
});

test("공식 전성분 근거가 있는 제품은 '성분 미확인'이나 의약품 묶음에 남아 있지 않다", () => {
  const byId = new Map(all.map(p => [p.id, p]));
  const stuck = EVIDENCE.items.filter(it => {
    const p = byId.get(it.id);
    return p && p.gsub;
  }).map(it => it.name);
  assert.deepEqual(stuck, [], "분류가 반영되지 않은 제품");
});

test("'기타' 묶음 제품은 성분 섹션에 중복으로 들어가지 않는다", () => {
  const grouped = all.filter(p => p.gsub);
  const inSections = new Set();
  Object.values(appData.ingredients).forEach(meta => meta.products.forEach(p => inSections.add(p.id)));
  const dup = grouped.filter(p => inSections.has(p.id));
  assert.deepEqual(dup.map(p => p.name), []);
});

test("세바식·석시닉이 각각 독립 성분 섹션으로 있고 카테고리 6에 속한다", () => {
  assert.equal(Object.keys(appData.ingredients).length, 30);
  const cat6 = appData.categories.find(c => c.id === "cat6");
  ["세바식", "석시닉"].forEach(name => {
    const meta = appData.ingredients[name];
    assert.ok(meta, `${name} 섹션 없음`);
    assert.equal(meta.cat, cat6.name);
    assert.ok(cat6.ingredients.includes(name));
    assert.ok(meta.en && meta.en.toLowerCase().includes(name === "세바식" ? "sebacic" : "succinic"));
    assert.ok(meta.infographic && meta.infographic.title_ko, `${name}: 인포그래픽 없음`);
    assert.ok(Array.isArray(meta.bullets) && meta.bullets.length >= 4, `${name}: 상담 불릿 없음`);
    assert.ok(meta.easy && meta.easy.effect, `${name}: easy 설명 없음`);
  });
});

test("세바식·석시닉 섹션에 실제 제품이 연결되고 제품도 해당 성분을 갖는다", () => {
  const expects = {
    세바식: "[루미잘] 세바식+PDRN 크림",
    석시닉: "[루미잘] PDRN+석시닉애씨드 세럼",
  };
  Object.entries(expects).forEach(([ing, name]) => {
    const meta = appData.ingredients[ing];
    assert.ok(meta.total_prods >= 1, `${ing}: 연결 제품 없음`);
    const p = meta.products.find(x => x.name === name);
    assert.ok(p, `${ing}: ${name} 미연결`);
    assert.ok(p.ingredients.includes(ing), `${name}: ${ing} 성분 없음`);
    const inAll = all.find(x => x.id === p.id);
    assert.ok(inAll.ingredients.includes(ing));
  });
});
